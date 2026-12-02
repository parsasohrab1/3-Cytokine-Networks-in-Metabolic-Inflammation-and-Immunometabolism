"""Independent labeling function for synthetic hypotheses.

This module reimplements the published credit rules. It does not import
the scorer. Agreement with the engine, when reported, is a consistency
check only.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.network.catalog import DATASETS, LAYERS, PARAMS, PRIOR  # noqa: E402

BY_PAIR = {(edge["source"], edge["target"]): edge for edge in PRIOR}


def _hits(source: str, target: str, tissue: str, species: str, declared: list[str]) -> set[str]:
    wanted = set(declared or LAYERS)
    symbols = {source, target}
    layers = set()
    for item in DATASETS:
        if item["mirror_of"] or item["layer"] not in wanted:
            continue
        if tissue not in item["tissues"] or item["species"] != species:
            continue
        pool = set(item["metabolites"] if item["layer"] == "metabolome" else item["symbols"])
        if symbols & pool:
            layers.add(item["layer"])
    return layers


def _indirect_credit(source: str, target: str, sign: int, tissue: str, species: str) -> float | None:
    best = None
    for first in PRIOR:
        if first["source"] != source:
            continue
        for second in PRIOR:
            if second["source"] != first["target"] or second["target"] != target:
                continue
            if tissue not in first["tissues"] or tissue not in second["tissues"]:
                continue
            if species not in first["species"] or species not in second["species"]:
                continue
            if first["sign"] * second["sign"] != sign:
                continue
            credit = round(PARAMS["indirect_factor"] * min(first["weight"], second["weight"]), 4)
            if best is None or credit > best:
                best = credit
    return best


def label(hypothesis: dict) -> dict:
    tissue = hypothesis["tissue"]
    species = hypothesis["species"]
    declared = hypothesis.get("declared_layers") or list(LAYERS)
    credits = []
    statuses = []
    supported_layers: set[str] = set()
    contradictions = 0
    mismatches = 0
    relation = {"induces": 1, "inhibits": -1}
    for edge in hypothesis["edges"]:
        sign = relation[edge["relation"]]
        direct = BY_PAIR.get((edge["source"], edge["target"]))
        if direct is not None:
            if direct["sign"] != sign:
                credits.append(0.0)
                statuses.append("contradicted")
                contradictions += 1
                continue
            if tissue not in direct["tissues"]:
                credits.append(round(direct["weight"] * PARAMS["tissue_factor"], 4))
                statuses.append("tissue_mismatch")
                continue
            if species not in direct["species"]:
                credits.append(round(direct["weight"] * PARAMS["species_factor"], 4))
                statuses.append("species_mismatch")
                continue
            credits.append(direct["weight"])
            statuses.append("supported")
            supported_layers |= _hits(edge["source"], edge["target"], tissue, species, declared)
            continue
        reverse = BY_PAIR.get((edge["target"], edge["source"]))
        if reverse is not None and tissue in reverse["tissues"]:
            credits.append(PARAMS["direction_credit"])
            statuses.append("direction_mismatch")
            mismatches += 1
            continue
        via = _indirect_credit(edge["source"], edge["target"], sign, tissue, species)
        if via is not None:
            credits.append(via)
            statuses.append("indirect")
            continue
        credits.append(0.0)
        statuses.append("unsupported")
    score = (sum(credits) / len(credits)) * 100.0
    score -= contradictions * PARAMS["contradiction_penalty"]
    score -= mismatches * PARAMS["direction_penalty"]
    if "supported" in statuses and contradictions == 0:
        if "transcriptome" in supported_layers and "metabolome" in supported_layers:
            score += PARAMS["omics_bonus_full"]
        elif len(supported_layers) >= 2:
            score += PARAMS["omics_bonus_partial"]
    score = round(max(0.0, min(100.0, score)), 1)
    if score >= PARAMS["aligned_min"]:
        band = "aligned"
    elif score >= PARAMS["partial_min"]:
        band = "partial"
    else:
        band = "divergent"
    return {"concordance": score, "band": band, "statuses": statuses}
