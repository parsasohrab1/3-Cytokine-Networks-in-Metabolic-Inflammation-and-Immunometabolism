"""Hypothesis registry, lock, and the inline stand-in for the Celery queue."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ApiKey, AuditLog, Hypothesis, HypothesisVector, HypothesisVersion, Job, YearCounter, utcnow
from app.network.fit import score_fit
from app.network.validator import HypothesisError, content_hash, embed, normalize, validate
from app.services.infra import cosine


class RegistryError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def audit(session: Session, actor: str, action: str, entity: str, detail: dict) -> None:
    session.add(AuditLog(actor=actor, action=action, entity=entity, detail=detail))


def ensure_dev_key(session: Session, raw: str) -> ApiKey:
    digest = hash_key(raw)
    row = session.scalar(select(ApiKey).where(ApiKey.key_hash == digest))
    if row is None:
        row = ApiKey(name="dev", key_hash=digest)
        session.add(row)
        session.flush()
    return row


def _next_id(session: Session) -> str:
    year = datetime.now(timezone.utc).year
    row = session.get(YearCounter, year)
    if row is None:
        row = YearCounter(year=year, n=0)
        session.add(row)
        session.flush()
    row.n += 1
    return f"IMN-{year}-{row.n:04d}"


def _versions(session: Session, hypothesis_id: str) -> list[HypothesisVersion]:
    return list(
        session.scalars(
            select(HypothesisVersion)
            .where(HypothesisVersion.hypothesis_id == hypothesis_id)
            .order_by(HypothesisVersion.version)
        )
    )


def _latest(versions: list[HypothesisVersion]) -> HypothesisVersion:
    return versions[-1]


def _latest_locked(versions: list[HypothesisVersion]) -> HypothesisVersion | None:
    locked = [item for item in versions if item.state == "locked"]
    return locked[-1] if locked else None


def prepare(body: dict) -> dict:
    try:
        return normalize(body)
    except HypothesisError as exc:
        raise RegistryError(422, str(exc)) from exc


def run_screen(payload: dict, settings) -> tuple[dict, dict]:
    validation = validate(payload)
    fit = score_fit(payload)
    from app.services.infra import narrate_with_llm

    prose = narrate_with_llm(
        settings,
        {"en": validation["narrative_en"], "fa": validation["narrative_fa"], "source": "template"},
    )
    validation["narrative_en"] = prose["en"]
    validation["narrative_fa"] = prose["fa"]
    validation["narrative_source"] = prose.get("source", "template")
    return validation, fit


def _owned(hypothesis: Hypothesis, key: ApiKey) -> None:
    if hypothesis.owner_key_id != key.id:
        raise RegistryError(403, "only the registering key can change this hypothesis")


def _lock_checks(payload: dict) -> None:
    if not payload["title"]:
        raise RegistryError(422, "a title is required before lock")
    if len(payload["hypothesis"]) < 40:
        raise RegistryError(422, "the hypothesis must be at least 40 characters before lock")
    if not payload["primary_endpoint"]:
        raise RegistryError(422, "a primary endpoint is required before lock")
    if not payload["contrast"]:
        raise RegistryError(422, "a contrast is required before lock")
    if not payload["declared_layers"]:
        raise RegistryError(422, "at least one omics layer must be declared before lock")


def create_hypothesis(session: Session, key: ApiKey, body: dict, *, example: bool = False) -> Hypothesis:
    if not body.get("consent"):
        raise RegistryError(422, "consent is required before a hypothesis can be stored")
    alias = str(body.get("investigator_alias") or "").strip()
    if len(alias) < 2:
        raise RegistryError(422, "an investigator alias is required")
    email = (body.get("email") or "").strip() or None
    if email and "@" not in email:
        raise RegistryError(422, "email must contain @")
    payload = prepare(body)
    hypothesis = Hypothesis(
        id=_next_id(session),
        owner_key_id=key.id,
        investigator_alias=alias,
        institution=str(body.get("institution") or "").strip(),
        email=email,
        example=example,
        status="draft",
    )
    session.add(hypothesis)
    session.flush()
    session.add(HypothesisVersion(hypothesis_id=hypothesis.id, version=1, state="draft", payload=payload))
    session.flush()
    audit(session, alias, "create", hypothesis.id, {"example": example})
    return hypothesis


def update_draft(session: Session, hypothesis: Hypothesis, key: ApiKey, body: dict) -> HypothesisVersion:
    _owned(hypothesis, key)
    versions = _versions(session, hypothesis.id)
    latest = _latest(versions)
    if latest.state != "draft":
        raise RegistryError(409, "the latest version is locked; amend it to open a new draft")
    payload = prepare(body)
    latest.payload = payload
    latest.validation = None
    latest.fit = None
    latest.content_hash = None
    hypothesis.updated_at = utcnow()
    audit(session, key.name, "update", hypothesis.id, {"version": latest.version})
    return latest


def lock_version(session: Session, hypothesis: Hypothesis, key: ApiKey, settings) -> HypothesisVersion:
    _owned(hypothesis, key)
    versions = _versions(session, hypothesis.id)
    latest = _latest(versions)
    if latest.state == "locked":
        raise RegistryError(409, "this version is already locked")
    payload = latest.payload
    _lock_checks(payload)
    validation, fit = run_screen(payload, settings)
    latest.state = "locked"
    latest.validation = validation
    latest.fit = fit
    latest.content_hash = content_hash(payload)
    latest.prior_snapshot = validation["prior_snapshot"]
    latest.engine_version = validation["engine_version"]
    latest.parameter_hash = validation["parameter_hash"]
    latest.result_hash = validation["result_hash"]
    latest.narrative_source = validation["narrative_source"]
    latest.locked_at = utcnow()
    hypothesis.status = "preregistered"
    hypothesis.updated_at = utcnow()
    vector = embed(payload, validation)
    existing = session.scalar(
        select(HypothesisVector).where(
            HypothesisVector.hypothesis_id == hypothesis.id,
            HypothesisVector.version == latest.version,
        )
    )
    if existing is None:
        session.add(
            HypothesisVector(
                hypothesis_id=hypothesis.id,
                version=latest.version,
                vector=vector,
                title=payload["title"],
            )
        )
    else:
        existing.vector = vector
        existing.title = payload["title"]
    audit(
        session,
        key.name,
        "lock",
        hypothesis.id,
        {"version": latest.version, "content_hash": latest.content_hash, "band": validation["band"]},
    )
    return latest


def amend(session: Session, hypothesis: Hypothesis, key: ApiKey) -> HypothesisVersion:
    _owned(hypothesis, key)
    versions = _versions(session, hypothesis.id)
    latest = _latest(versions)
    if latest.state != "locked":
        raise RegistryError(409, "an open draft already exists")
    locked = _latest_locked(versions)
    if locked is None:
        raise RegistryError(409, "nothing is locked")
    draft = HypothesisVersion(
        hypothesis_id=hypothesis.id,
        version=latest.version + 1,
        state="draft",
        payload=locked.payload,
    )
    session.add(draft)
    session.flush()
    hypothesis.updated_at = utcnow()
    audit(session, key.name, "amend", hypothesis.id, {"version": draft.version})
    return draft


def erase_hypothesis(session: Session, hypothesis: Hypothesis, key: ApiKey) -> None:
    _owned(hypothesis, key)
    ident = hypothesis.id
    for version in _versions(session, ident):
        session.delete(version)
    for vector in session.scalars(select(HypothesisVector).where(HypothesisVector.hypothesis_id == ident)):
        session.delete(vector)
    for job in session.scalars(select(Job).where(Job.hypothesis_id == ident)):
        session.delete(job)
    session.delete(hypothesis)
    audit(session, key.name, "erase", ident, {})


def erase_account(session: Session, key: ApiKey, confirm: str) -> int:
    rows = list(session.scalars(select(Hypothesis).where(Hypothesis.owner_key_id == key.id)))
    if confirm != key.name and confirm not in {row.investigator_alias for row in rows}:
        raise RegistryError(422, "confirm must match the alias on the account")
    count = 0
    for row in rows:
        erase_hypothesis(session, row, key)
        count += 1
    audit(session, key.name, "erase-account", key.name, {"removed": count})
    return count


def version_dict(version: HypothesisVersion) -> dict:
    return {
        "version": version.version,
        "state": version.state,
        "payload": version.payload,
        "validation": version.validation,
        "fit": version.fit,
        "content_hash": version.content_hash,
        "prior_snapshot": version.prior_snapshot,
        "engine_version": version.engine_version,
        "parameter_hash": version.parameter_hash,
        "result_hash": version.result_hash,
        "narrative_source": version.narrative_source,
        "locked_at": version.locked_at.isoformat() if version.locked_at else None,
    }


def hypothesis_dict(session: Session, hypothesis: Hypothesis, owner: bool) -> dict | None:
    versions = _versions(session, hypothesis.id)
    if not versions:
        return None
    latest = _latest(versions)
    locked = _latest_locked(versions)
    shown = latest if owner else locked
    if shown is None:
        return None
    return {
        "id": hypothesis.id,
        "status": hypothesis.status,
        "example": hypothesis.example,
        "owned": owner,
        "investigator_alias": hypothesis.investigator_alias,
        "institution": hypothesis.institution,
        "created_at": hypothesis.created_at.isoformat(),
        "updated_at": hypothesis.updated_at.isoformat(),
        "version": version_dict(shown),
        "versions": [version_dict(item) for item in versions] if owner else [version_dict(item) for item in versions if item.state == "locked"],
    }


def public_card(hypothesis: Hypothesis, version: HypothesisVersion) -> dict:
    validation = version.validation or {}
    fit = version.fit or {}
    payload = version.payload
    return {
        "id": hypothesis.id,
        "title": payload.get("title"),
        "tissue": payload.get("tissue"),
        "species": payload.get("species"),
        "status": hypothesis.status,
        "example": hypothesis.example,
        "version": version.version,
        "concordance": validation.get("concordance"),
        "band": validation.get("band"),
        "fit": fit.get("total"),
        "ready": fit.get("ready"),
        "locked_at": version.locked_at.isoformat() if version.locked_at else None,
        "investigator_alias": hypothesis.investigator_alias,
    }


def list_visible(session: Session, key: ApiKey | None) -> list[dict]:
    rows = list(session.scalars(select(Hypothesis).order_by(Hypothesis.created_at)))
    cards = []
    for hypothesis in rows:
        versions = _versions(session, hypothesis.id)
        if not versions:
            continue
        owner = key is not None and hypothesis.owner_key_id == key.id
        if owner and _latest(versions).state == "draft" and hypothesis.status == "draft":
            payload = _latest(versions).payload
            cards.append(
                {
                    "id": hypothesis.id,
                    "title": payload.get("title"),
                    "tissue": payload.get("tissue"),
                    "species": payload.get("species"),
                    "status": "draft",
                    "example": hypothesis.example,
                    "version": _latest(versions).version,
                    "concordance": None,
                    "band": None,
                    "fit": None,
                    "ready": None,
                    "locked_at": None,
                    "investigator_alias": hypothesis.investigator_alias,
                }
            )
            continue
        locked = _latest_locked(versions)
        if locked is None:
            continue
        cards.append(public_card(hypothesis, locked))
    return cards


def citation(hypothesis: Hypothesis, version: HypothesisVersion) -> dict:
    payload = version.payload
    validation = version.validation or {}
    fit = version.fit or {}
    locked = version.locked_at.isoformat() if version.locked_at else None
    text = (
        f"ImmunoMetaboNet {hypothesis.id}.v{version.version}, locked {locked}, "
        f"sha256 {version.content_hash}, prior {version.prior_snapshot}."
    )
    return {
        "id": hypothesis.id,
        "version": version.version,
        "title": payload.get("title"),
        "tissue": payload.get("tissue"),
        "species": payload.get("species"),
        "locked_at": locked,
        "content_hash": version.content_hash,
        "prior_snapshot": version.prior_snapshot,
        "engine_version": version.engine_version,
        "concordance": validation.get("concordance"),
        "band": validation.get("band"),
        "fit": fit.get("total"),
        "fit_ready": fit.get("ready"),
        "citation": text,
        "example": hypothesis.example,
    }


def reproduce(version: HypothesisVersion, settings) -> dict:
    if version.state != "locked" or version.validation is None:
        raise RegistryError(409, "only a locked version can be reproduced")
    fresh, fit = run_screen(version.payload, settings)
    checks = {
        "body_hash_matches": content_hash(version.payload) == version.content_hash,
        "snapshot_matches": fresh["prior_snapshot"] == version.prior_snapshot,
        "engine_matches": fresh["engine_version"] == version.engine_version,
        "parameters_match": fresh["parameter_hash"] == version.parameter_hash,
        "result_matches": fresh["result_hash"] == version.result_hash,
    }
    reasons = [name for name, ok in checks.items() if not ok]
    return {
        "reproducible": not reasons,
        "reasons": reasons,
        "checks": checks,
        "locked_concordance": version.validation.get("concordance"),
        "fresh_concordance": fresh["concordance"],
        "locked_result_hash": version.result_hash,
        "fresh_result_hash": fresh["result_hash"],
        "fit_total": fit["total"],
    }


def similar(session: Session, hypothesis_id: str, version: int, limit: int = 5) -> list[dict]:
    origin = session.scalar(
        select(HypothesisVector).where(
            HypothesisVector.hypothesis_id == hypothesis_id,
            HypothesisVector.version == version,
        )
    )
    if origin is None:
        return []
    rows = []
    for item in session.scalars(select(HypothesisVector)):
        if item.hypothesis_id == hypothesis_id and item.version == version:
            continue
        score = cosine(origin.vector, item.vector)
        rows.append(
            {
                "hypothesis_id": item.hypothesis_id,
                "version": item.version,
                "title": item.title,
                "score": round(score, 4),
            }
        )
    rows.sort(key=lambda row: row["score"], reverse=True)
    return rows[:limit]


def record_job(session: Session, key: ApiKey | None, kind: str, payload: dict, result: dict, backend: str) -> Job:
    job = Job(
        id=str(uuid.uuid4()),
        kind=kind,
        status="done",
        owner_key_id=key.id if key else None,
        payload=payload,
        result=result,
        backend=backend,
        finished_at=utcnow(),
    )
    session.add(job)
    return job


def prospective_kpi(session: Session) -> dict:
    rows = list(session.scalars(select(Hypothesis).where(Hypothesis.status == "preregistered")))
    real = [row for row in rows if not row.example]
    return {
        "target_preregistrations_6_months": 50,
        "target_pharma_contracts": 1,
        "note_en": "The targets are commercial goals. This repository does not measure them.",
        "note_fa": "هدف‌ها تجاری‌اند. این مخزن آن‌ها را اندازه نمی‌گیرد.",
        "locked_non_example": len(real),
        "locked_examples": sum(1 for row in rows if row.example),
    }


def publisher_dashboard(session: Session) -> dict:
    cards = []
    for hypothesis in session.scalars(select(Hypothesis).where(Hypothesis.status == "preregistered")):
        locked = _latest_locked(_versions(session, hypothesis.id))
        if locked is None or locked.validation is None:
            continue
        cards.append(public_card(hypothesis, locked))
    by_tissue: dict[str, int] = {}
    by_band: dict[str, int] = {}
    concordance = []
    fit_scores = []
    low = 0
    for card in cards:
        by_tissue[card["tissue"]] = by_tissue.get(card["tissue"], 0) + 1
        by_band[card["band"]] = by_band.get(card["band"], 0) + 1
        if card["concordance"] is not None:
            concordance.append(card["concordance"])
            if card["concordance"] < 40:
                low += 1
        if card["fit"] is not None:
            fit_scores.append(card["fit"])

    def _mean(values: list[float]) -> float | None:
        if not values:
            return None
        return round(sum(values) / len(values), 1)

    return {
        "locked": len(cards),
        "by_tissue": by_tissue,
        "by_band": by_band,
        "mean_concordance": _mean(concordance),
        "mean_fit": _mean(fit_scores),
        "low_concordance": low,
        "records": cards,
    }


def bootstrap_examples(session: Session, key: ApiKey, settings) -> None:
    existing = session.scalar(select(Hypothesis).limit(1))
    if existing is not None:
        return
    shared = {
        "investigator_alias": "demo.lab",
        "institution": "ImmunoMetaboNet examples",
        "consent": True,
        "declared_layers": ["transcriptome", "metabolome"],
        "analysis_plan": "Re-run immunomet-prior 1.0.0 on the locked edge list and publish the edge table beside the score.",
        "primary_endpoint": "Edge-level agreement with the locked prior snapshot.",
    }
    examples = [
        {
            **shared,
            "title": "پالمیتات، TNF و سرامید در چربی زیرجلدی",
            "tissue": "adipose",
            "species": "human",
            "contrast": "obese versus never-obese subcutaneous adipose",
            "hypothesis": "در چربی زیرجلدی انسان چاق، پالمیتات هم TNF و هم سرامید را بالا می‌برد و TNF به برنامه IL-6 وصل می‌شود.",
            "nodes": [
                {"symbol": "PALMITATE", "x": 40, "y": 80},
                {"symbol": "TNF", "x": 240, "y": 40},
                {"symbol": "CERAMIDE", "x": 240, "y": 160},
                {"symbol": "IL6", "x": 440, "y": 40},
            ],
            "edges": [
                {"source": "PALMITATE", "target": "TNF", "relation": "induces"},
                {"source": "PALMITATE", "target": "CERAMIDE", "relation": "induces"},
                {"source": "TNF", "target": "IL6", "relation": "induces"},
            ],
        },
        {
            **shared,
            "title": "ترمز ایتاکونات روی IL-1β",
            "tissue": "adipose",
            "species": "human",
            "contrast": "activated macrophage program inside obese adipose",
            "hypothesis": "ایتاکونات در ماکروفاژ بافت چربی تولید IL-1β را مهار می‌کند و این مهار پیش از آزمایش تازه ثبت می‌شود.",
            "declared_layers": ["transcriptome"],
            "nodes": [
                {"symbol": "ITACONATE", "x": 60, "y": 90},
                {"symbol": "IL1B", "x": 280, "y": 90},
            ],
            "edges": [{"source": "ITACONATE", "target": "IL1B", "relation": "inhibits"}],
        },
        {
            **shared,
            "title": "گلوکز و IAPP در جزایر انسان",
            "tissue": "pancreas",
            "species": "human",
            "contrast": "type 2 diabetes islets versus non-diabetic donors",
            "hypothesis": "در جزایر انسان، گلوکز بالا و الیگومر IAPP هر دو به تولید IL-1β وصل می‌شوند و این فرضیه پیش از داده تازه قفل می‌شود.",
            "nodes": [
                {"symbol": "GLUCOSE", "x": 40, "y": 40},
                {"symbol": "IAPP", "x": 40, "y": 160},
                {"symbol": "IL1B", "x": 280, "y": 100},
            ],
            "edges": [
                {"source": "GLUCOSE", "target": "IL1B", "relation": "induces"},
                {"source": "IAPP", "target": "IL1B", "relation": "induces"},
            ],
        },
    ]
    for body in examples:
        hypothesis = create_hypothesis(session, key, body, example=True)
        lock_version(session, hypothesis, key, settings)
