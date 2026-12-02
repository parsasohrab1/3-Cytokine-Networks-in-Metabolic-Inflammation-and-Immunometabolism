"""ImmunoMetaboNet HTTP API."""

from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import load_settings
from app.db import init_db, normalize_database_url
from app.models import ApiKey, Hypothesis, Job
from app.network.benchmark import CASES, run_benchmark
from app.network.catalog import (
    ENGINE,
    ENGINE_VERSION,
    NODES,
    PARAMETER_HASH,
    PARAMS,
    PRIOR,
    SNAPSHOT_ID,
    public_datasets,
)
from app.network.records import public_record_index, validation_report
from app.network.validator import HypothesisError
from app.schemas import EraseIn, HypothesisBody, HypothesisCreate
from app.services.infra import Cache, GraphStore, VectorStore
from app.services.registry import (
    RegistryError,
    bootstrap_examples,
    citation,
    create_hypothesis,
    ensure_dev_key,
    erase_account,
    erase_hypothesis,
    hash_key,
    hypothesis_dict,
    list_visible,
    lock_version,
    prepare,
    prospective_kpi,
    publisher_dashboard,
    record_job,
    reproduce,
    run_screen,
    similar,
    amend,
    update_draft,
)

log = logging.getLogger("immunomet")


def get_session(request: Request):
    session = request.app.state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def require_key(
    session: Session = Depends(get_session),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> ApiKey:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="X-API-Key header is required")
    row = session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(x_api_key)))
    if row is None:
        raise HTTPException(status_code=401, detail="unknown API key")
    return row


def optional_key(
    session: Session = Depends(get_session),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> ApiKey | None:
    if not x_api_key:
        return None
    return session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(x_api_key)))


def _fail(error: RegistryError) -> None:
    raise HTTPException(status_code=error.status, detail=error.detail)


def _load(session: Session, hypothesis_id: str) -> Hypothesis:
    row = session.get(Hypothesis, hypothesis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="hypothesis not found")
    return row


def create_app() -> FastAPI:
    settings = load_settings()
    engine, session_factory = init_db(normalize_database_url(settings.database_url))
    cache = Cache(settings.redis_url)
    vectors = VectorStore(settings.weaviate_url)
    graph = GraphStore(settings)

    app = FastAPI(
        title="ImmunoMetaboNet",
        version="1.0.0",
        summary="Pre-register a cytokine–metabolite hypothesis and screen it against a versioned multi-omics prior.",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.cache = cache
    app.state.vectors = vectors
    app.state.graph = graph
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[item.strip() for item in settings.cors_origins.split(",") if item.strip()],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    with session_factory() as session:
        key = ensure_dev_key(session, settings.dev_api_key)
        if settings.bootstrap_examples:
            bootstrap_examples(session, key, settings)
        session.commit()

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "model": f"{ENGINE}-{ENGINE_VERSION}",
            "prior_snapshot": SNAPSHOT_ID,
            "services": {
                "database": "up",
                "redis": cache.backend,
                "neo4j": graph.backend,
                "weaviate": vectors.backend,
                "queue": settings.imn_queue,
                "llm": "configured" if settings.llm_api_key else "template",
            },
        }

    @app.get("/catalog")
    def catalog():
        return {
            "engine": ENGINE,
            "engine_version": ENGINE_VERSION,
            "prior_snapshot": SNAPSHOT_ID,
            "parameter_hash": PARAMETER_HASH,
            "params": PARAMS,
            "nodes": [
                {"symbol": symbol, **meta}
                for symbol, meta in NODES.items()
            ],
            "relations": ["induces", "inhibits"],
            "tissues": ["adipose", "liver", "pancreas"],
            "species": ["human", "mouse"],
            "layers": ["transcriptome", "proteome", "metabolome"],
            "templates": [
                {"id": case["id"], "tissue": case["body"]["tissue"], "species": case["body"]["species"], "nodes": case["body"]["nodes"], "edges": case["body"]["edges"]}
                for case in CASES
                if case["band"] == "aligned"
            ],
        }

    @app.get("/datasets")
    def datasets(tissue: str | None = None, layer: str | None = None):
        rows = public_datasets()
        downloaded = public_record_index()
        for row in rows:
            row["public_record"] = downloaded.get(row["accession"])
        if tissue:
            rows = [row for row in rows if tissue in row["tissues"]]
        if layer:
            rows = [row for row in rows if row["layer"] == layer]
        return {"datasets": rows, "prior_snapshot": SNAPSHOT_ID, "downloaded_accessions": len(downloaded)}

    @app.get("/prior")
    def prior():
        return {
            "engine": ENGINE,
            "engine_version": ENGINE_VERSION,
            "prior_snapshot": SNAPSHOT_ID,
            "edges": [
                {
                    "id": edge["id"],
                    "source": edge["source"],
                    "target": edge["target"],
                    "relation": edge["relation"],
                    "sign": edge["sign"],
                    "weight": edge["weight"],
                    "tissues": edge["tissues"],
                    "species": edge["species"],
                    "claim_en": edge["claim_en"],
                    "claim_fa": edge["claim_fa"],
                    "citation": edge["citation"],
                }
                for edge in PRIOR
            ],
        }

    @app.get("/network/{symbol}")
    def network(symbol: str, request: Request):
        try:
            local = request.app.state.graph.neighborhood(symbol)
        except HypothesisError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return local

    @app.post("/validate")
    def validate_endpoint(
        body: HypothesisBody,
        request: Request,
        key: ApiKey = Depends(require_key),
        session: Session = Depends(get_session),
    ):
        try:
            payload = prepare(body.model_dump())
        except RegistryError as error:
            _fail(error)
        digest = payload and __import__("app.network.validator", fromlist=["content_hash"]).content_hash(payload)
        cached = request.app.state.cache.get_json(digest)
        if cached:
            cached["cached"] = True
            return cached
        validation, fit = run_screen(payload, request.app.state.settings)
        result = {"hypothesis": payload, "validation": validation, "fit": fit, "cached": False}
        job = record_job(session, key, "validate", payload, {"concordance": validation["concordance"], "band": validation["band"]}, request.app.state.settings.imn_queue)
        result["job_id"] = job.id
        request.app.state.cache.set_json(digest, {k: v for k, v in result.items() if k != "job_id"})
        return result

    @app.get("/jobs/{job_id}")
    def job(job_id: str, key: ApiKey = Depends(require_key), session: Session = Depends(get_session)):
        row = session.get(Job, job_id)
        if row is None or row.owner_key_id != key.id:
            raise HTTPException(status_code=404, detail="job not found")
        return {
            "id": row.id,
            "kind": row.kind,
            "status": row.status,
            "backend": row.backend,
            "result": row.result,
            "error": row.error,
        }

    @app.get("/benchmark")
    def benchmark():
        return run_benchmark()

    @app.get("/validation")
    def validation():
        return validation_report()

    @app.get("/kpi")
    def kpi(session: Session = Depends(get_session)):
        acceptance = run_benchmark()
        return {
            "acceptance": {
                "accuracy": acceptance["accuracy"],
                "passes": acceptance["passes_acceptance"],
                "threshold": acceptance["acceptance_threshold"],
                "what_this_measures_en": acceptance["what_this_measures_en"],
                "what_this_measures_fa": acceptance["what_this_measures_fa"],
            },
            "prospective": prospective_kpi(session),
        }

    @app.get("/publisher")
    def publisher(session: Session = Depends(get_session)):
        return publisher_dashboard(session)

    @app.post("/hypotheses", status_code=201)
    def create(
        body: HypothesisCreate,
        key: ApiKey = Depends(require_key),
        session: Session = Depends(get_session),
    ):
        try:
            hypothesis = create_hypothesis(session, key, body.model_dump())
        except RegistryError as error:
            _fail(error)
        return hypothesis_dict(session, hypothesis, owner=True)

    @app.get("/hypotheses")
    def hypotheses(key: ApiKey | None = Depends(optional_key), session: Session = Depends(get_session)):
        return {"hypotheses": list_visible(session, key)}

    @app.get("/hypotheses/{hypothesis_id}")
    def one(
        hypothesis_id: str,
        key: ApiKey | None = Depends(optional_key),
        session: Session = Depends(get_session),
    ):
        hypothesis = _load(session, hypothesis_id)
        owner = key is not None and hypothesis.owner_key_id == key.id
        payload = hypothesis_dict(session, hypothesis, owner)
        if payload is None:
            raise HTTPException(status_code=404, detail="hypothesis not found")
        return payload

    @app.put("/hypotheses/{hypothesis_id}")
    def update(
        hypothesis_id: str,
        body: HypothesisBody,
        key: ApiKey = Depends(require_key),
        session: Session = Depends(get_session),
    ):
        hypothesis = _load(session, hypothesis_id)
        try:
            update_draft(session, hypothesis, key, body.model_dump())
        except RegistryError as error:
            _fail(error)
        return hypothesis_dict(session, hypothesis, owner=True)

    @app.post("/hypotheses/{hypothesis_id}/lock")
    def lock(
        hypothesis_id: str,
        request: Request,
        key: ApiKey = Depends(require_key),
        session: Session = Depends(get_session),
    ):
        hypothesis = _load(session, hypothesis_id)
        try:
            version = lock_version(session, hypothesis, key, request.app.state.settings)
        except RegistryError as error:
            _fail(error)
        vector = __import__("app.network.validator", fromlist=["embed"]).embed(version.payload, version.validation)
        request.app.state.vectors.upsert(hypothesis.id, version.version, version.payload["title"], vector)
        return hypothesis_dict(session, hypothesis, owner=True)

    @app.post("/hypotheses/{hypothesis_id}/amend")
    def amend_route(
        hypothesis_id: str,
        key: ApiKey = Depends(require_key),
        session: Session = Depends(get_session),
    ):
        hypothesis = _load(session, hypothesis_id)
        try:
            amend(session, hypothesis, key)
        except RegistryError as error:
            _fail(error)
        return hypothesis_dict(session, hypothesis, owner=True)

    @app.post("/hypotheses/{hypothesis_id}/reproduce")
    def reproduce_route(
        hypothesis_id: str,
        request: Request,
        session: Session = Depends(get_session),
    ):
        hypothesis = _load(session, hypothesis_id)
        from app.services.registry import _latest_locked, _versions

        version = _latest_locked(_versions(session, hypothesis.id))
        if version is None:
            raise HTTPException(status_code=404, detail="hypothesis not found")
        try:
            report = reproduce(version, request.app.state.settings)
        except RegistryError as error:
            _fail(error)
        return report

    @app.get("/hypotheses/{hypothesis_id}/export")
    def export(hypothesis_id: str, session: Session = Depends(get_session)):
        hypothesis = _load(session, hypothesis_id)
        from app.services.registry import _latest_locked, _versions

        version = _latest_locked(_versions(session, hypothesis.id))
        if version is None:
            raise HTTPException(status_code=404, detail="hypothesis not found")
        return citation(hypothesis, version)

    @app.get("/hypotheses/{hypothesis_id}/similar")
    def similar_route(hypothesis_id: str, session: Session = Depends(get_session)):
        hypothesis = _load(session, hypothesis_id)
        from app.services.registry import _latest_locked, _versions

        version = _latest_locked(_versions(session, hypothesis.id))
        if version is None:
            raise HTTPException(status_code=404, detail="hypothesis not found")
        return {"similar": similar(session, hypothesis.id, version.version)}

    @app.delete("/hypotheses/{hypothesis_id}")
    def delete(
        hypothesis_id: str,
        key: ApiKey = Depends(require_key),
        session: Session = Depends(get_session),
    ):
        hypothesis = _load(session, hypothesis_id)
        try:
            erase_hypothesis(session, hypothesis, key)
        except RegistryError as error:
            _fail(error)
        return {"erased": hypothesis_id}

    @app.get("/account/export")
    def account_export(key: ApiKey = Depends(require_key), session: Session = Depends(get_session)):
        rows = list(session.scalars(select(Hypothesis).where(Hypothesis.owner_key_id == key.id)))
        exported = []
        for hypothesis in rows:
            view = hypothesis_dict(session, hypothesis, owner=True)
            if view is not None:
                view["email"] = hypothesis.email
                exported.append(view)
        return {"alias_name": key.name, "hypotheses": exported}

    @app.delete("/account")
    def account_delete(
        body: EraseIn,
        key: ApiKey = Depends(require_key),
        session: Session = Depends(get_session),
    ):
        try:
            removed = erase_account(session, key, body.confirm)
        except RegistryError as error:
            _fail(error)
        return {"removed": removed}

    return app


app = create_app()
