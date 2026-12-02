"""Download study-level public metadata. No expression matrices are stored.

A failed call is recorded and skipped. The script does not invent a title
when the repository does not return one.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data" / "real"
UA = "ImmunoMetaboNet/1.0 (research prototype; study metadata only)"

GEO = ["GSE59034", "GSE25401", "GSE48452", "GSE20966"]
BIOSTUDIES = ["E-MTAB-3616", "E-GEOD-20966"]
METABOLIGHTS = ["MTBLS1051", "MTBLS653"]
PRIDE = ["PXD024734", "PXD051911"]
PAPERS = [
    {"pmid": "23535595", "tokens": ["succinate", "IL-1"]},
    {"pmid": "29590092", "tokens": ["itaconate"]},
    {"pmid": "12235117", "tokens": ["glucose", "IL-1"]},
    {"pmid": "28368291", "tokens": ["glucotoxicity"]},
    {"pmid": "20835230", "tokens": ["amyloid"]},
    {"pmid": "7678183", "tokens": ["tumor necrosis"]},
    {"pmid": "30332637", "tokens": ["adipose"]},
    {"pmid": "34669916", "tokens": ["adip"]},
]


def fetch(url: str, timeout: int = 45):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
            time.sleep(0.2)
            text = raw.decode("utf-8", errors="replace")
            if text[:1] in "{[":
                return json.loads(text)
            return text
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"{url} failed: {last_error}")


def clip(value: str, limit: int = 280) -> str:
    text = " ".join((value or "").split())
    return text[:limit]


def geo_rows() -> list[dict]:
    rows = []
    for accession in GEO:
        term = urllib.parse.quote(f"{accession}[Accession]")
        search = fetch(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
            f"?db=gds&term={term}&retmode=json&retmax=5"
        )
        ids = search.get("esearchresult", {}).get("idlist", []) if isinstance(search, dict) else []
        if not ids:
            print(f"unresolved {accession}")
            continue
        summary = fetch(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
            f"?db=gds&id={ids[0]}&retmode=json"
        )
        result = summary.get("result", {}) if isinstance(summary, dict) else {}
        item = result.get(str(ids[0]), {})
        title = item.get("title") or item.get("summary") or ""
        if accession not in json.dumps(item) and accession not in title:
            print(f"unmatched {accession}")
            continue
        rows.append(
            {
                "accession": accession,
                "repository": "GEO",
                "title": clip(title, 240),
                "organism": item.get("taxon") or "",
                "sample_count": item.get("n_samples"),
                "entry_type": item.get("entrytype") or "",
                "uid": str(ids[0]),
                "source": "NCBI E-utilities gds",
            }
        )
        print(f"geo {accession}")
    return rows


def biostudy_rows() -> list[dict]:
    rows = []
    for accession in BIOSTUDIES:
        body = fetch(f"https://www.ebi.ac.uk/biostudies/api/v1/studies/{accession}")
        if not isinstance(body, dict):
            print(f"unresolved {accession}")
            continue
        title = ""
        attributes = body.get("section", {}).get("attributes") or body.get("attributes") or []
        for attr in attributes:
            if attr.get("name") == "Title":
                title = attr.get("value") or ""
                break
        if not title:
            title = body.get("title") or ""
        acc = body.get("accno") or accession
        if acc != accession and accession not in json.dumps(body)[:2000]:
            print(f"unmatched {accession}")
            continue
        rows.append(
            {
                "accession": accession,
                "repository": "BioStudies",
                "title": clip(title, 240),
                "source": "BioStudies API v1",
            }
        )
        print(f"biostudies {accession}")
    return rows


def metabolights_rows() -> list[dict]:
    rows = []
    for accession in METABOLIGHTS:
        body = None
        error = ""
        for url in (
            f"https://www.ebi.ac.uk/metabolights/ws/studies/{accession}",
            f"https://www.ebi.ac.uk/metabolights/ws/studies/{accession}/title",
        ):
            try:
                body = fetch(url)
                break
            except Exception as exc:  # noqa: BLE001
                error = str(exc)
        if not isinstance(body, dict):
            print(f"unresolved {accession}: {error}")
            continue
        title = body.get("title") or body.get("studyTitle") or ""
        if isinstance(body.get("content"), str):
            title = title or body["content"]
        isa = body.get("isaInvestigation") or {}
        if isinstance(isa, dict):
            title = title or ((isa.get("studies") or [{}])[0].get("title") if isa.get("studies") else "")
        if not title:
            title = body.get("description") or ""
        if accession not in json.dumps(body)[:4000] and accession not in str(title):
            print(f"unmatched {accession}")
            continue
        rows.append(
            {
                "accession": accession,
                "repository": "MetaboLights",
                "title": clip(str(title), 240),
                "source": "MetaboLights WS",
            }
        )
        print(f"metabolights {accession}")
    return rows


def pride_rows() -> list[dict]:
    rows = []
    for accession in PRIDE:
        body = fetch(f"https://www.ebi.ac.uk/pride/ws/archive/v2/projects/{accession}")
        if not isinstance(body, dict):
            print(f"unresolved {accession}")
            continue
        title = body.get("title") or ""
        got = body.get("accession") or body.get("projectAccession") or ""
        if got and got != accession:
            print(f"unmatched {accession}")
            continue
        organisms = []
        for org in body.get("organisms") or []:
            if isinstance(org, dict):
                organisms.append(org.get("name") or "")
        rows.append(
            {
                "accession": accession,
                "repository": "PRIDE",
                "title": clip(title, 240),
                "organism": ", ".join(item for item in organisms if item),
                "source": "PRIDE archive v2",
            }
        )
        print(f"pride {accession}")
    return rows


def europe_rows() -> list[dict]:
    rows = []
    for paper in PAPERS:
        pmid = paper["pmid"]
        query = urllib.parse.quote(f"EXT_ID:{pmid} AND SRC:MED")
        body = fetch(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
            f"?query={query}&format=json&pageSize=3&resultType=lite"
        )
        hits = body.get("resultList", {}).get("result", []) if isinstance(body, dict) else []
        match = None
        for hit in hits:
            title = (hit.get("title") or "").lower()
            if str(hit.get("pmid") or "") == pmid and all(token.lower() in title for token in paper["tokens"]):
                match = hit
                break
        if match is None:
            print(f"unresolved PMID {pmid}")
            continue
        rows.append(
            {
                "pmid": pmid,
                "title": clip(match.get("title") or "", 240),
                "year": str(match.get("pubYear") or ""),
                "journal": clip(match.get("journalTitle") or "", 120),
                "source": "Europe PMC",
            }
        )
        print(f"pmid {pmid}")
    return rows


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    REAL.mkdir(parents=True, exist_ok=True)
    bundles = {
        "geo.json": geo_rows(),
        "biostudies.json": biostudy_rows(),
        "metabolights.json": metabolights_rows(),
        "pride.json": pride_rows(),
        "europepmc.json": europe_rows(),
    }
    for name, rows in bundles.items():
        (REAL / name).write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    accessions = []
    for name in ("geo.json", "biostudies.json", "metabolights.json", "pride.json"):
        for row in bundles[name]:
            accessions.append(
                {
                    "accession": row["accession"],
                    "repository": row["repository"],
                    "title": row.get("title") or "",
                    "organism": row.get("organism") or "",
                    "source": row["source"],
                }
            )
    (REAL / "accessions.json").write_text(json.dumps(accessions, indent=2, ensure_ascii=False), encoding="utf-8")
    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "counts": {
            "geo": len(bundles["geo.json"]),
            "biostudies": len(bundles["biostudies.json"]),
            "metabolights": len(bundles["metabolights.json"]),
            "pride": len(bundles["pride.json"]),
            "europepmc": len(bundles["europepmc.json"]),
            "accessions": len(accessions),
        },
        "files": {name: {"sha256": sha256(REAL / name), "bytes": (REAL / name).stat().st_size} for name in list(bundles) + ["accessions.json"]},
        "note": "Study-level metadata only. These files do not change edge credit and are not differential calls.",
    }
    (REAL / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest["counts"]))


if __name__ == "__main__":
    main()
