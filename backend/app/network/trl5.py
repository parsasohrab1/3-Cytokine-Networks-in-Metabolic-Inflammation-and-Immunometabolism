"""Score the held-fixed hypotheses and check the on-disk public records.

The scorer never reads expected_band. This module reports whether the
published policy places those hypotheses in the pre-specified band.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from app.network.catalog import public_datasets  # noqa: E402
from app.network.validator import validate  # noqa: E402

GATES = {
    "landmark_band_accuracy_min": 0.80,
    "novel_band_accuracy_min": 0.75,
    "landmark_n_min": 8,
    "novel_n_min": 12,
    "accession_min": 8,
    "resolved_pmid_min": 6,
    "real_source_min": 4,
    "synthetic_hypothesis_min": 100,
}

REAL_FILES = ("geo.json", "biostudies.json", "metabolights.json", "pride.json", "europepmc.json")


def _accuracy(rows: list[dict]) -> float:
    if not rows:
        return 0.0
    return sum(1 for row in rows if row["pass"]) / len(rows)


def _read(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate() -> dict:
    cases = _read(ROOT / "data" / "evaluation" / "hypotheses.json", {"cases": []})["cases"]
    evaluated = []
    loo = []
    for case in cases:
        scored = validate(case["hypothesis"])
        row = {
            "id": case["id"],
            "split": case["split"],
            "expected_band": case["expected_band"],
            "band": scored["band"],
            "concordance": scored["concordance"],
            "statuses": [edge["status"] for edge in scored["edges"]],
            "pass": scored["band"] == case["expected_band"],
            "rationale": case["rationale"],
        }
        evaluated.append(row)
        if case.get("expect_leave_one_out_change"):
            hidden = validate(case["hypothesis"], hide_edge_ids=case.get("hide_edge_ids") or [])
            loo.append(
                {
                    "id": case["id"],
                    "hidden": case.get("hide_edge_ids") or [],
                    "full_band": scored["band"],
                    "full_score": scored["concordance"],
                    "loo_band": hidden["band"],
                    "loo_score": hidden["concordance"],
                    "dropped": hidden["band"] != scored["band"] or hidden["concordance"] != scored["concordance"],
                    "band_changed": hidden["band"] != scored["band"],
                }
            )
    splits = {}
    for name in ("landmark", "novel"):
        subset = [row for row in evaluated if row["split"] == name]
        splits[name] = {
            "n": len(subset),
            "accuracy": round(_accuracy(subset), 3),
            "misses": [row["id"] for row in subset if not row["pass"]],
        }

    accessions = _read(ROOT / "data" / "real" / "accessions.json", [])
    europe = _read(ROOT / "data" / "real" / "europepmc.json", [])
    synthetic_rows = _read(ROOT / "data" / "synthetic" / "hypotheses.json", [])
    manifest = _read(ROOT / "data" / "real" / "manifest.json", {})
    source_files = [
        name
        for name in REAL_FILES
        if (ROOT / "data" / "real" / name).exists() and (ROOT / "data" / "real" / name).stat().st_size > 20
    ]
    accession_ids = {row.get("accession") for row in accessions}
    resolved = [row for row in europe if str(row.get("pmid") or "").isdigit() and row.get("title")]
    required = {"title", "tissue", "species", "contrast", "hypothesis", "primary_endpoint", "declared_layers", "nodes", "edges"}
    schema_failures = [
        row.get("hypothesis_id")
        for row in synthetic_rows
        if any(not row.get("hypothesis", {}).get(key) and row.get("hypothesis", {}).get(key) != 0 for key in required)
    ]
    bands = Counter(validate(row["hypothesis"])["band"] for row in synthetic_rows)
    catalog = {row["accession"]: row for row in public_datasets()}
    mirror_ok = (
        "GSE20966" in accession_ids
        and "E-GEOD-20966" in accession_ids
        and catalog.get("E-GEOD-20966", {}).get("mirror_of") == "GSE20966"
        and catalog.get("E-GEOD-20966", {}).get("counts_as_evidence") is False
    )
    plasma_ok = (
        "MTBLS653" in accession_ids
        and catalog.get("MTBLS653", {}).get("counts_as_evidence") is False
    )
    checks = {
        "landmark_accuracy": splits["landmark"]["accuracy"] >= GATES["landmark_band_accuracy_min"] and splits["landmark"]["n"] >= GATES["landmark_n_min"],
        "novel_accuracy": splits["novel"]["accuracy"] >= GATES["novel_band_accuracy_min"] and splits["novel"]["n"] >= GATES["novel_n_min"],
        "leave_one_out": bool(loo) and all(row["dropped"] for row in loo) and any(row["band_changed"] for row in loo),
        "accessions": len(accession_ids) >= GATES["accession_min"],
        "resolved_pmids": len(resolved) >= GATES["resolved_pmid_min"],
        "real_sources": len(source_files) >= GATES["real_source_min"],
        "synthetic_hypotheses": len(synthetic_rows) >= GATES["synthetic_hypothesis_min"],
        "synthetic_schema": len(synthetic_rows) > 0 and len(schema_failures) == 0,
        "synthetic_score_not_constant": len(bands) >= 2,
        "mirror_not_double_counted": mirror_ok,
        "plasma_not_tissue_evidence": plasma_ok,
    }
    return {
        "product": "ImmunoMetaboNet",
        "claim": "TRL 5 software subsystem: the concordance policy, public omics adapters, and hypothesis registration run together on downloaded study records and a held-fixed hypothesis set.",
        "claim_fa": "بلوغ ۵ برای زیرسیستم نرم‌افزار: سیاست هم‌خوانی، آداپتور داده عمومی، و ثبت فرضیه روی رکوردهای دانلودشده و مجموعه ثابت فرضیه با هم اجرا می‌شوند.",
        "not_claimed": "Not a differential-expression analysis, not a medical device, and not prospective accuracy. Synthetic rubric agreement is a consistency check only.",
        "not_claimed_fa": "تحلیل افتراقی نیست، دستگاه پزشکی نیست، و دقت آینده‌نگر نیست. توافق برچسب مصنوعی فقط بررسی سازگاری است.",
        "gates": GATES,
        "checks": checks,
        "passed": all(checks.values()),
        "splits": splits,
        "leave_one_out": loo,
        "cases": evaluated,
        "synthetic_engine_bands": dict(bands),
        "real_counts": manifest.get("counts", {}),
        "resolved_pmids": len(resolved),
        "real_files": source_files,
        "accessions": sorted(accession_ids),
        "schema_failures": schema_failures,
    }
