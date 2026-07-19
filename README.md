# Live Yield Field Whisperer

An agentic geospatial dashboard that helps farmers investigate field symptoms
using plain language, satellite imagery, and weather and soil context.

A farmer can report:

> My north-east corner looks yellowed after Tuesday's rain.

Live Yield Field Whisperer grounds that description onto a real field polygon,
retrieves Sentinel-2 observations for the relevant area and time window, and
returns a spatially grounded diagnosis with confidence scores for the affected
cells.

## Product Goal

Turn a farmer's fuzzy observation into an evidence-backed field diagnosis that
answers three practical questions:

1. Where is the problem?
2. What changed?
3. What should the farmer inspect or do next?

The system is designed to support decisions, not replace agronomic judgment.
Every diagnosis should expose the spatial evidence and confidence behind it.

## Agent Pipeline

### Layer 1: Input and Grounding

The `GeoGrounding` agent parses the farmer's description, identifies symptoms
and the relevant date range, and maps phrases such as "north-east corner" onto
the matching portion of a known field polygon. The grounded polygon is divided
into H3 resolution 9 cells for cell-level analysis.

### Layer 2: Parallel Data Acquisition

Once the spatial context is established, the orchestrator fans out two tasks in
parallel:

- `Sentinel2Agent` queries a STAC API for Sentinel-2 imagery, retrieves the
  required bands, applies cloud screening, computes vegetation and moisture
  indices, and aggregates results by H3 cell.
- `TelemetryAgent` retrieves rainfall and soil moisture context for the same
  location and time window.

LangGraph's `Send` API is a natural fit for this fan-out and merge pattern.

### Layer 3: Diagnosis and Output

The merged evidence flows through:

- `DiagnosisAgent`, which detects anomalous cells, scores confidence per cell,
  and produces a grounded explanation from structured evidence.
- `CartographyNode`, which packages the field boundary, highlighted H3 cells,
  index values, confidence scores, and explanation into a deck.gl-ready
  response.

## LangGraph State

```python
from typing import TypedDict


class FieldState(TypedDict):
    # Layer 1: input and grounding
    raw_input: str
    symptom_tags: list[str]
    field_id: str
    polygon_geom: dict
    h3_cells: list[str]
    date_range: tuple[str, str]

    # Layer 2: acquired evidence
    ndvi_grid: dict[str, float]
    ndmi_grid: dict[str, float]
    ndvi_delta: dict[str, float]
    rainfall_mm: float
    soil_moisture: float

    # Layer 3: diagnosis and output
    anomaly_cells: list[str]
    confidence: dict[str, float]
    diagnosis_text: str
    deck_payload: dict
```

## Satellite Data Strategy

The Sentinel-2 acquisition agent queries a STAC API such as
[Element84 Earth Search](https://earth-search.aws.element84.com/v1) using the
grounded field bounding box and parsed date window. It requests only the assets
needed for analysis:

- `B04`: red reflectance
- `B08`: near-infrared reflectance
- `B11`: short-wave infrared reflectance
- `SCL`: scene classification for cloud screening

The processing node computes NDVI and NDMI in memory with `rasterio`, then
aggregates raster observations into H3 cells using a spatial join. Fetching only
the relevant assets and clipping to the grounded field keeps the workflow small
and fast. If water-body screening is later needed, the agent can also retrieve
`B03` and compute NDWI separately.

## Confidence and Retry Policy

Cloud contamination is the only retry loop in the initial graph:

1. Screen the selected Sentinel-2 observation using the `SCL` asset.
2. Apply a confidence penalty if cloud coverage exceeds 20% over the grounded
   field polygon.
3. Route back to `Sentinel2Agent` with a date window expanded by 7 days on each
   side.
4. Continue to diagnosis once a usable observation is found or the retry budget
   is exhausted.

The final output preserves confidence per H3 cell so low-quality evidence stays
visible to the farmer.

## Grounded Diagnosis Prompt

The diagnosis model receives a compact structured summary rather than raw
arrays:

```text
Field: north-east quadrant of field #F-4421
Cells: [892a1072...]
Observed: NDVI dropped 0.18 below the 30-day baseline. NDMI increased by 0.24.
Weather: 42 mm rainfall in the 48 hours preceding Tuesday.
Symptoms reported: yellowing
Task: Diagnose with confidence and recommend the next field action.
```

This gives the language model real measurements to explain while keeping the
numeric anomaly detection in deterministic geospatial code.

## Architecture Map

The initial implementation aligns with a six-agent geospatial architecture:

| Responsibility | Component |
| --- | --- |
| Natural-language spatial grounding | `GeoGrounding` |
| STAC search and raster acquisition | `GeoIngest` / `Sentinel2Agent` |
| NDVI and NDMI baseline comparison | `SpatioTemporalAnalysis` |
| Weather and soil context | `TelemetryAgent` |
| Anomaly classification and explanation | `GeoAIInference` / `DiagnosisAgent` |
| Deck.gl response assembly | `CartographyNode` |
| Fan-out, merge, and cloud retry loop | `GeoOrchestrator` |

## Phase 0 Scope

Phase 0 establishes the product contract before production integrations are
added:

- Define the farmer-facing problem and grounded response format.
- Model the LangGraph state and node responsibilities.
- Specify STAC assets, spectral indices, H3 aggregation, and cloud retry rules.
- Keep the diagnosis model grounded in structured measurements.
- Define the deck.gl-ready output expected by the dashboard.

## Planned Stack

- Python, LangGraph, and Pydantic or `TypedDict` state models
- STAC API search with Element84 Earth Search
- `rasterio`, GeoPandas, Shapely, and H3 geospatial processing
- Sentinel-2 spectral indices and cloud screening
- deck.gl-compatible GeoJSON payloads for the dashboard

## Dashboard Prototype

Phase 1 includes a dependency-free browser prototype that demonstrates the
farmer-facing workflow with deterministic fixture data. It currently supports:

- Natural-language symptom input
- A visible `GeoGrounding -> Sentinel-2 + Weather/Soil -> Diagnosis` pipeline
- Cloud-mask retry simulation with a widened date window
- Interactive H3-style field cells with anomaly confidence
- Diagnosis evidence and a deck.gl-shaped payload inspector

The initial screen uses a fixture in `src/main.js`. Selecting **Analyze** sends
the farmer report to the Phase 2 Python graph and renders its returned evidence.

## Phase 2 Agent Graph

Phase 2 adds a dependency-free Python implementation of the analysis contract:

- `liveyield/contracts.py` defines `FieldState` and the public request/response
  types.
- `liveyield/nodes.py` implements deterministic grounding, imagery, telemetry,
  diagnosis, and cartography nodes.
- `liveyield/graph.py` fans imagery and telemetry out in parallel with
  `ThreadPoolExecutor`, merges their evidence, and returns a stable response.
- `liveyield/api.py` serves the dashboard and exposes `POST /api/analyze`.

The current H3-style identifiers, spectral values, cloud observations, weather,
and soil telemetry are explicitly deterministic fixtures. They are not live
agronomic evidence. The node boundaries are designed so STAC, real H3 polyfill,
telemetry providers, and a grounded explanation model can replace fixtures
without changing the API contract.

### Analyze API

```http
POST /api/analyze
Content-Type: application/json

{
  "raw_input": "My north-east corner looks yellowed after Tuesday's rain.",
  "field_id": "F-4421",
  "date_range": ["2026-05-24", "2026-05-31"]
}
```

Successful responses use contract version `phase2.fixture.v1` and contain the
grounded field cells, parallel imagery and telemetry evidence, per-cell anomaly
confidence, recommendations, execution trace, and deck.gl fixture payload.

### Run Locally

```bash
npm run dev
```

Then open <http://localhost:5173>.

Run all deterministic graph and API contract tests:

```bash
npm test
```

Validate the browser JavaScript without starting a server:

```bash
npm run build
```
