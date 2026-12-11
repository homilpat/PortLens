# Third-Party Notices

## Datasets

### Straddle Carrier Telemetry data for predictive maintenance from Eurogate Limassol
- Authors: Alessandro Cassera, Kyriacos Orphanides, Herodotos Herodotou, Michalis Michaelides, Eduardo Garro, Álvaro Martinez Romero
- Source: https://doi.org/10.5281/zenodo.17491864 (v1, 2025-10-31)
- License: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/
- Changes: unmodified file in `data/raw/eurogate_straddle/`; derived value ranges and charts are used in synthetic fixtures.

### Comprehensive Dataset for Fault Detection and Diagnosis in Inverter-Driven PMSM Systems
- Author: Abdelkabir Bacha
- Source: https://doi.org/10.5281/zenodo.14482932 (v3.0, 2024-10-22)
- License: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/
- Changes: unmodified archive in `data/raw/pmsm_inverter_fault/`; derived signal patterns are used in synthetic fixtures.

## Software and models

### Python libraries (direct dependencies, `pyproject.toml`)

| Package | Version | License (SPDX) |
|---|---|---|
| relate-db | 1.5.0 | Apache-2.0 |
| fastapi | 0.115.14 | MIT |
| uvicorn | 0.55.0 | BSD-3-Clause |
| pydantic | 2.14.4 | MIT |
| python-multipart | 0.0.34 | Apache-2.0 |
| langgraph | 1.2.25 | MIT |
| langchain-openai | 1.8.7 | MIT |
| langfuse | 5.3.0 | MIT |
| fastembed | 0.9.1 | Apache-2.0 |

### Development and test tools (`[dev]` extra)

| Package | Version | License (SPDX) |
|---|---|---|
| pytest | 9.2.0 | MIT |
| httpx | 0.29.0 | BSD-3-Clause |

### Optional graph-drawing script (`scripts/draw_graph.py`, not needed to run PortLens)

| Package | Version | License (SPDX) |
|---|---|---|
| playwright | 1.65.3 | Apache-2.0 |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |

### Models

| Model | Used for | License |
|---|---|---|
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | Default local text embeddings (`core/perception/embed.py`), downloaded by `fastembed` on first run | Apache-2.0 |
| Qwen3-VL-8B-Instruct, served with vLLM | Tested on-site model and serving stack (not bundled) | Apache-2.0 (model), Apache-2.0 (vLLM) |
| Meta Model API (OpenAI-compatible) | Hosted endpoint used for the demo in place of the on-site model (not bundled) | Provider terms of service |

Versions are those installed in the project's virtual environment. Full license texts are distributed with each upstream package and model. No model weights are bundled in this repository.
