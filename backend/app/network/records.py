"""Public accession metadata downloaded beside the catalog.

These rows are bibliographic and study-level fields. They do not change
edge credit. A missing file means the download has not been run.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ACCESSIONS = ROOT / "data" / "real" / "accessions.json"
REPORT = ROOT / "data" / "validation" / "trl5_report.json"


def public_record_index() -> dict[str, dict]:
    if not ACCESSIONS.exists():
        return {}
    rows = json.loads(ACCESSIONS.read_text(encoding="utf-8"))
    return {row["accession"]: row for row in rows if row.get("accession")}


def validation_report() -> dict:
    if not REPORT.exists():
        return {
            "status": "not_generated",
            "passed": False,
            "claim": "Run python scripts/validate_trl5.py to write the TRL 5 record.",
            "not_claimed": "Not a differential-expression analysis and not prospective accuracy.",
        }
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    report["status"] = "ready"
    return report
