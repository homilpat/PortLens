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
