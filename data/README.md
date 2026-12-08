# Data

Provenance, license, hash and publication permission for every source are in `data/source_manifest.json`.

## Open datasets (CC-BY-4.0, attribution required)

| Dataset | Content | Use in PortLens | Do not |
|---|---|---|---|
| `raw/eurogate_straddle/` — EUROGATE Limassol straddle carrier telemetry ([DOI 10.5281/zenodo.17491864](https://doi.org/10.5281/zenodo.17491864)) | 25,475 rows, 6 real inverter over-temperature incidents: inverter/motor/engine temperatures, hoist speed/torque references, engine error slots (hex), ambient temperature, failure label | Realistic value ranges and trend charts for the overheating (T01) scenario's monitoring-screen fixtures; sanity check that ambient temperature alone does not explain the incidents (max ambient 28.4 °C) | Present as crane or YASKAWA data; claim real-world diagnostic accuracy |
| `raw/pmsm_inverter_fault/` — Inverter-driven PMSM fault dataset v3.0 ([DOI 10.5281/zenodo.14482932](https://doi.org/10.5281/zenodo.14482932)) | Lab bench: phase currents, DC bus voltage, half-bridge temperatures; classes F0 normal, F1–F2 open-circuit, F3–F5 short-circuit, F6–F8 overheating | Realistic signatures that separate overcurrent (C01) from overheating (T01) causes in synthetic scenarios | Present as port equipment data |

## Private reference (not committed, not ingested)

`storage/reference/yaskawa/` holds three YASKAWA A1000 manuals downloaded from the manufacturer's public sites. Their license is unverified, so they are read for orientation only. Their text, tables and figures are not copied into the graph, fixtures or docs. `storage/` is git-ignored.

## Synthetic seed

`synthetic/seed.json` holds the self-authored PL-CR01 / PL-ST01 knowledge and scenarios. Every record carries `synthetic=true`.

## Synthetic crane manual (PL-STS40)

`synthetic/manuals/SYN-STS40-v2.md` is a self-authored maintenance and troubleshooting manual for a fictional
ship-to-shore container crane: 31 fault codes, 105 causes, 16 periodic inspections, 76 pages, with parts, tools, typical times and the faults one cause can lead to. It was written from general crane engineering
knowledge. Fault codes, limits and procedures are invented; nothing is copied from a manufacturer's manual, and it
has not been reviewed by a crane maintenance engineer. Do not use it on real equipment.

The manual text and the graph are kept apart. `scripts/build_sts_manual.py` writes both from one source, so every
fault code in the graph carries the page of the manual it came from, and the manual version in the graph records
the file path, page count and SHA-256 of the text it was built from. Edit the script, then run it; do not edit the
manual or the PL-STS40 part of `seed.json` by hand.

## Fictional company

Reports are issued in the name of **Homil Inc.**, a fictional terminal operator created for this demonstration.
Its logo (`docs/homil-logo.svg`) was made for this project. Equipment, people and events in the demo are not real.

## Second synthetic manual (PL-RTG16)

`synthetic/manuals/SYN-RTG16-v1.md` is a self-authored manual for a fictional rubber-tyred gantry yard crane:
10 fault codes, 32 causes, 25 pages, built by `scripts/build_rtg_manual.py` with the same generator. Like the
first manual it is invented and must not be used on real equipment.

## Technician scripts for evaluation

`synthetic/eval/technician-*.json` hold hand-written first reports and answers in a technician's own words, one
per cause, for `scripts/eval_agent.py --script`. They replace reports that the tested model would otherwise make
up from the manual's wording. They are written for this project, not collected from real technicians.
