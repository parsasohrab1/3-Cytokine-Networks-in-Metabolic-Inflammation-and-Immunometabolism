"""Write data/validation/trl5_report.json and exit 1 when a gate fails.

Pass means the software subsystem meets the held-fixed gates. It does not
mean prospective or clinical validation.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from app.network.trl5 import evaluate  # noqa: E402
from scripts.policy_rubric import label  # noqa: E402


def registration_roundtrip() -> dict:
    tmp = Path(tempfile.mkdtemp())
    os.environ["DATABASE_URL"] = "sqlite:///" + (tmp / "trl5.db").as_posix()
    os.environ["BOOTSTRAP_EXAMPLES"] = "0"
    os.environ["NEO4J_URI"] = ""
    os.environ["WEAVIATE_URL"] = ""
    os.environ["REDIS_URL"] = ""
    os.environ["LLM_API_KEY"] = ""
    os.environ["IMN_QUEUE"] = "inline"
    from fastapi.testclient import TestClient
    from app.main import create_app

    client = TestClient(create_app())
    body = {
        "alias": "trl5.lab",
        "investigator_alias": "trl5.lab",
        "consent": True,
        "title": "TRL5 palmitate TNF ceramide lock",
        "tissue": "adipose",
        "species": "human",
        "contrast": "obese versus never-obese subcutaneous adipose",
        "hypothesis": "Palmitate raises TNF and ceramide in obese human adipose, and TNF connects to the IL-6 program.",
        "analysis_plan": "Publish the prior edge table beside the lock. The score does not replace the lock.",
        "primary_endpoint": "Direction of each edge against the locked prior snapshot.",
        "declared_layers": ["transcriptome", "metabolome"],
        "nodes": [
            {"symbol": "PALMITATE", "x": 1, "y": 1},
            {"symbol": "TNF", "x": 2, "y": 1},
            {"symbol": "CERAMIDE", "x": 2, "y": 2},
            {"symbol": "IL6", "x": 3, "y": 1},
        ],
        "edges": [
            {"source": "PALMITATE", "target": "TNF", "relation": "induces"},
            {"source": "PALMITATE", "target": "CERAMIDE", "relation": "induces"},
            {"source": "TNF", "target": "IL6", "relation": "induces"},
        ],
    }
    headers = {"X-API-Key": "imn_demo_dev"}
    created = client.post("/hypotheses", json=body, headers=headers)
    if created.status_code != 201:
        return {"ok": False, "step": "create", "status": created.status_code, "detail": created.text[:400]}
    hypothesis_id = created.json()["id"]
    locked = client.post(f"/hypotheses/{hypothesis_id}/lock", headers=headers)
    if locked.status_code != 200:
        return {"ok": False, "step": "lock", "status": locked.status_code, "detail": locked.text[:240]}
    content_hash = locked.json()["versions"][-1]["content_hash"]
    reproduced = client.post(f"/hypotheses/{hypothesis_id}/reproduce", headers=headers)
    ok = reproduced.status_code == 200 and reproduced.json().get("reproducible") is True and len(content_hash) == 64
    return {"ok": ok, "id": hypothesis_id, "content_hash": content_hash}


def rubric_agreement() -> dict:
    rows = json.loads((ROOT / "data" / "synthetic" / "hypotheses.json").read_text(encoding="utf-8"))
    from app.network.validator import validate

    matches = 0
    for row in rows:
        engine_band = validate(row["hypothesis"])["band"]
        if engine_band == row["rubric_band"] == label(row["hypothesis"])["band"]:
            matches += 1
    return {
        "n": len(rows),
        "agreement": round(matches / len(rows), 3) if rows else 0,
        "role": "consistency check only; not a gate and not an experimental outcome",
    }


def main() -> None:
    report = evaluate()
    trip = registration_roundtrip()
    report["checks"]["registration_roundtrip"] = trip["ok"]
    report["registration"] = trip
    report["rubric_agreement"] = rubric_agreement()
    report["passed"] = all(report["checks"].values())
    out = ROOT / "data" / "validation"
    out.mkdir(parents=True, exist_ok=True)
    (out / "trl5_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "checks": report["checks"], "splits": report["splits"], "rubric_agreement": report["rubric_agreement"]}, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
