"""Generate a seeded hypothesis corpus and label it with the independent rubric.

The rubric is not the API scorer. Seed 20261202 keeps the file reproducible.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.policy_rubric import label  # noqa: E402

OUT = ROOT / "data" / "synthetic"
SEED = 20261202
TARGET = 120

EDGES = [
    ("PALMITATE", "TNF", "induces", "adipose", "human"),
    ("PALMITATE", "CERAMIDE", "induces", "adipose", "human"),
    ("PALMITATE", "CERAMIDE", "induces", "liver", "human"),
    ("TNF", "IL6", "induces", "adipose", "human"),
    ("IL1B", "IL6", "induces", "adipose", "human"),
    ("IL1B", "IL6", "induces", "liver", "human"),
    ("SUCCINATE", "IL1B", "induces", "adipose", "human"),
    ("SUCCINATE", "IL1B", "induces", "liver", "mouse"),
    ("ITACONATE", "IL1B", "inhibits", "adipose", "human"),
    ("ITACONATE", "IL1B", "inhibits", "liver", "mouse"),
    ("GLUCOSE", "IL1B", "induces", "pancreas", "human"),
    ("IAPP", "IL1B", "induces", "pancreas", "human"),
    ("IAPP", "IL1B", "induces", "pancreas", "mouse"),
    ("ADIPOQ", "TNF", "inhibits", "adipose", "human"),
    ("IL10", "TNF", "inhibits", "adipose", "mouse"),
]


def _body(title: str, tissue: str, species: str, edges: list[tuple[str, str, str]], layers: list[str]) -> dict:
    symbols = []
    for source, target, _relation in edges:
        for symbol in (source, target):
            if symbol not in symbols:
                symbols.append(symbol)
    return {
        "title": title,
        "tissue": tissue,
        "species": species,
        "contrast": f"synthetic contrast {tissue} {species}",
        "hypothesis": title,
        "analysis_plan": "Synthetic corpus. The rubric label is not an experimental result.",
        "primary_endpoint": "Direction of each edge against the published prior.",
        "declared_layers": layers,
        "nodes": [{"symbol": symbol, "x": index * 20, "y": 10} for index, symbol in enumerate(symbols)],
        "edges": [{"source": source, "target": target, "relation": relation} for source, target, relation in edges],
    }


def _patterns(rng: random.Random) -> list[dict]:
    rows = []
    index = 1
    while len(rows) < TARGET:
        kind = index % 7
        layers = ["transcriptome", "metabolome"] if index % 2 == 0 else ["transcriptome"]
        if kind == 0:
            source, target, relation, tissue, species = EDGES[index % len(EDGES)]
            edges = [(source, target, relation)]
            title = f"Synthetic exact {source} {relation} {target} in {tissue}"
        elif kind == 1:
            source, target, relation, tissue, species = EDGES[index % len(EDGES)]
            flipped = "inhibits" if relation == "induces" else "induces"
            edges = [(source, target, flipped)]
            title = f"Synthetic reversed {source} {flipped} {target}"
        elif kind == 2:
            source, target, relation, tissue, species = ("PALMITATE", "TNF", "induces", "liver", "human")
            edges = [(source, target, relation)]
            title = "Synthetic liver transfer of the adipose palmitate edge"
        elif kind == 3:
            tissue, species = "adipose", "human"
            edges = [("LEUCINE", "TNF", "induces")]
            title = "Synthetic leucine to TNF"
        elif kind == 4:
            tissue, species = "pancreas", "mouse"
            edges = [("GLUCOSE", "IL1B", "induces")]
            title = "Synthetic mouse transfer of the human glucose edge"
        elif kind == 5:
            tissue, species = "adipose", "human"
            edges = [("PALMITATE", "IL6", "induces")]
            title = "Synthetic indirect palmitate to IL-6"
        else:
            tissue, species = "adipose", "human"
            edges = [("PALMITATE", "TNF", "induces"), ("IL10", "TNF", "inhibits")]
            layers = ["transcriptome", "metabolome"]
            title = "Synthetic palmitate and IL-10 together"
        hypothesis = _body(title, tissue, species, edges, layers)
        marked = label(hypothesis)
        rows.append(
            {
                "hypothesis_id": f"SYN-{index:04d}",
                "seed": SEED,
                "rubric_band": marked["band"],
                "rubric_concordance": marked["concordance"],
                "hypothesis": hypothesis,
            }
        )
        index += 1
    rng.shuffle(rows)
    return rows


def _studies() -> list[dict]:
    """Synthetic study shells. They never use a public accession."""
    tissues = ["adipose", "liver", "pancreas"]
    layers = ["transcriptome", "proteome", "metabolome"]
    species = ["human", "mouse"]
    rows = []
    serial = 1
    for tissue in tissues:
        for layer in layers:
            for organism in species:
                rows.append(
                    {
                        "study_id": f"SYN-STUDY-{serial:04d}",
                        "synthetic": True,
                        "repository": "synthetic",
                        "accession": None,
                        "tissue": tissue,
                        "layer": layer,
                        "species": organism,
                        "n": 12 + serial,
                        "title": f"Synthetic {layer} shell for {tissue} ({organism})",
                        "note": "Generated locally. Not downloaded from GEO, ArrayExpress, MetaboLights, or PRIDE.",
                    }
                )
                serial += 1
    return rows


def main() -> None:
    rng = random.Random(SEED)
    rows = _patterns(rng)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "hypotheses.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    bands = Counter(row["rubric_band"] for row in rows)
    studies = _studies()
    (OUT / "studies.json").write_text(json.dumps(studies, indent=2), encoding="utf-8")
    manifest = {
        "seed": SEED,
        "hypotheses": len(rows),
        "studies": len(studies),
        "rubric_bands": dict(bands),
        "note": "rubric_band is the independent labeling function, not the API scorer and not an experimental outcome. studies.json is synthetic and is not a repository download.",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
