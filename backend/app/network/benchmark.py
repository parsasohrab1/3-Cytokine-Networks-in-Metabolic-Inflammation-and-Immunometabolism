"""Recovery of the prior by fixed hypotheses. Not a prospective accuracy."""

from __future__ import annotations

from app.network.validator import validate


def _node(symbol: str, index: int) -> dict:
    return {"symbol": symbol, "x": 40 + index * 140, "y": 80}


def _case(case_id: str, tissue: str, species: str, symbols: list[str], edges: list[tuple[str, str, str]], band: str, status: str | None = None) -> dict:
    return {
        "id": case_id,
        "band": band,
        "status": status,
        "body": {
            "title": case_id,
            "tissue": tissue,
            "species": species,
            "contrast": "benchmark contrast",
            "hypothesis": case_id,
            "analysis_plan": "",
            "primary_endpoint": "edge-level agreement with the prior",
            "declared_layers": ["transcriptome", "proteome", "metabolome"],
            "nodes": [_node(symbol, index) for index, symbol in enumerate(symbols)],
            "edges": [{"source": source, "target": target, "relation": relation} for source, target, relation in edges],
        },
    }


CASES = [
    _case(
        "adipose-palmitate-tnf-ceramide",
        "adipose",
        "human",
        ["PALMITATE", "TNF", "CERAMIDE", "IL6"],
        [
            ("PALMITATE", "TNF", "induces"),
            ("PALMITATE", "CERAMIDE", "induces"),
            ("TNF", "IL6", "induces"),
        ],
        "aligned",
    ),
    _case(
        "liver-succinate-ceramide",
        "liver",
        "human",
        ["SUCCINATE", "IL1B", "IL6", "PALMITATE", "CERAMIDE"],
        [
            ("SUCCINATE", "IL1B", "induces"),
            ("IL1B", "IL6", "induces"),
            ("PALMITATE", "CERAMIDE", "induces"),
        ],
        "aligned",
    ),
    _case(
        "itaconate-brake",
        "adipose",
        "human",
        ["ITACONATE", "IL1B"],
        [("ITACONATE", "IL1B", "inhibits")],
        "aligned",
    ),
    _case(
        "islet-glucose-iapp",
        "pancreas",
        "human",
        ["GLUCOSE", "IL1B", "IAPP"],
        [("GLUCOSE", "IL1B", "induces"), ("IAPP", "IL1B", "induces")],
        "aligned",
    ),
    _case(
        "il10-opposes-tnf",
        "adipose",
        "human",
        ["IL10", "TNF"],
        [("IL10", "TNF", "inhibits")],
        "aligned",
    ),
    _case(
        "itaconate-reversed",
        "adipose",
        "human",
        ["ITACONATE", "IL1B"],
        [("ITACONATE", "IL1B", "induces")],
        "divergent",
        "contradicted",
    ),
    _case(
        "adiponectin-reversed",
        "adipose",
        "human",
        ["ADIPOQ", "TNF"],
        [("ADIPOQ", "TNF", "induces")],
        "divergent",
        "contradicted",
    ),
    _case(
        "leucine-to-tnf",
        "adipose",
        "human",
        ["LEUCINE", "TNF"],
        [("LEUCINE", "TNF", "induces")],
        "divergent",
        "unsupported",
    ),
    _case(
        "palmitate-to-il6-indirect",
        "adipose",
        "human",
        ["PALMITATE", "IL6"],
        [("PALMITATE", "IL6", "induces")],
        "partial",
        "indirect",
    ),
]


def run_benchmark() -> dict:
    rows = []
    passed = 0
    for case in CASES:
        result = validate(case["body"])
        band_ok = result["band"] == case["band"]
        status_ok = True
        if case["status"]:
            status_ok = all(item["status"] == case["status"] for item in result["edges"])
        ok = band_ok and status_ok
        passed += int(ok)
        rows.append(
            {
                "id": case["id"],
                "expected_band": case["band"],
                "band": result["band"],
                "concordance": result["concordance"],
                "expected_status": case["status"],
                "statuses": [item["status"] for item in result["edges"]],
                "pass": ok,
            }
        )
    total = len(rows)
    accuracy = 1.0 if total == 0 else passed / total
    return {
        "engine": "immunomet-prior",
        "what_this_measures_en": "Fraction of fixed hypotheses whose band matches the prior. Not prospective accuracy.",
        "what_this_measures_fa": "سهم فرضیه‌های ثابت که باندشان با پیشین می‌خواند. دقت آینده‌نگر نیست.",
        "cases": rows,
        "passed": passed,
        "total": total,
        "accuracy": accuracy,
        "acceptance_threshold": 1.0,
        "passes_acceptance": accuracy >= 1.0,
    }
