# TRL 5 record — ImmunoMetaboNet

## Claim

The integrated software subsystem is exercised in a relevant research-data environment: downloaded study records from GEO, BioStudies, MetaboLights, and PRIDE, bibliographic hits from Europe PMC, and a held-fixed set of cytokine–metabolite hypotheses. A user can build a graph, lock it, and read an explained concordance. An editor can open the readiness page.

## What was held fixed before scoring

`data/evaluation/hypotheses.json` states the expected band and the scientific reason for each case. The scorer does not read `expected_band`.

- **aligned** when the mean prior credit, after the published penalties and the coverage bonus, is at least 70.
- **partial** when that score is at least 40 and below 70.
- **divergent** otherwise, including a contradiction, a tissue or species mismatch that stays under 40, or an edge the prior does not contain.

Leave-one-out hides the named prior edge and rescores. A change is a successful sensitivity result. Hiding P06 removes the only support for the itaconate brake.

## Gates

| Gate | Threshold |
| --- | --- |
| Landmark band accuracy | ≥ 0.80, at least 8 cases |
| Novel band accuracy | ≥ 0.75, at least 12 cases |
| Leave-one-out | every flagged case changes, and at least one band changes |
| Downloaded accessions | ≥ 8 |
| Europe PMC PMIDs with a title token match | ≥ 6 |
| Real source files | ≥ 4 |
| Synthetic hypotheses | ≥ 100, valid schema, more than one engine band |
| Mirror and plasma | E-GEOD-20966 stays a mirror; MTBLS653 is not tissue-edge evidence |
| Registration | one hypothesis locks and reproduces in the script |

The numbers on the committed snapshot are in `data/validation/trl5_report.json`, written by:

```bash
python scripts/download_real_data.py
python scripts/generate_synthetic_data.py
python scripts/validate_trl5.py
```

Downloaded titles are shown beside the catalog. They do not change edge credit. The synthetic `rubric_band` is a separate labeling function. Agreement with the engine is reported as a consistency check and is not itself a gate.

## Not claimed

This is not a differential-expression analysis, not a medical device, and not evidence that a future experiment will confirm the graph. The landmark and novel accuracies measure recovery of this prior under a pre-specified policy.
