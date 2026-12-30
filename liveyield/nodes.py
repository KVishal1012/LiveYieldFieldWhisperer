"""Deterministic graph nodes for grounding, evidence, and diagnosis."""

from datetime import date, timedelta
import re
from statistics import mean
from typing import Callable

from .contracts import FieldState
from .fixtures import ANOMALY_COORDS, CELL_LOOKUP, FieldFixture, FixtureCell


RegionPredicate = Callable[[FixtureCell], bool]


REGION_PREDICATES: dict[str, RegionPredicate] = {
    "north-east": lambda cell: cell.row <= 2 and cell.col >= 6,
    "north-west": lambda cell: cell.row <= 2 and cell.col <= 2,
    "south-east": lambda cell: cell.row >= 3 and cell.col >= 6,
    "south-west": lambda cell: cell.row >= 3 and cell.col <= 2,
    "north": lambda cell: cell.row <= 1,
    "south": lambda cell: cell.row >= 4,
    "east": lambda cell: cell.col >= 6,
    "west": lambda cell: cell.col <= 2,
    "center": lambda cell: 2 <= cell.row <= 3 and 3 <= cell.col <= 5,
    "whole-field": lambda cell: True,
}


def _normalized_words(raw_input: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", raw_input.lower()).strip()


def resolve_region(raw_input: str) -> str:
    words = _normalized_words(raw_input)
    phrase_patterns = (
        ("north-east", ("north east", "northeast", "ne corner")),
        ("north-west", ("north west", "northwest", "nw corner")),
        ("south-east", ("south east", "southeast", "se corner")),
        ("south-west", ("south west", "southwest", "sw corner")),
        ("center", ("center", "centre", "middle")),
    )
    for region, patterns in phrase_patterns:
        if any(pattern in words for pattern in patterns):
            return region

    for region in ("north", "south", "east", "west"):
        if re.search(rf"\b{region}\b", words):
            return region
    return "whole-field"


def extract_symptom_tags(raw_input: str) -> list[str]:
    words = _normalized_words(raw_input)
    rules = (
        ("yellowing", ("yellow", "yellowed", "chlorosis")),
        ("post-rain", ("rain", "storm", "downpour")),
        ("excess-water", ("waterlogged", "waterlogging", "ponding", "soggy")),
        ("wilting", ("wilt", "wilting", "droop")),
        ("dryness", ("dry", "drought", "parched")),
        ("leaf-damage", ("spots", "holes", "pest", "insect")),
    )
    tags = [tag for tag, terms in rules if any(term in words for term in terms)]
    return tags or ["general-stress"]


def geo_grounding_node(state: FieldState, fixture: FieldFixture) -> FieldState:
    region = resolve_region(state["raw_input"])
    predicate = REGION_PREDICATES[region]
    cells = [cell.cell_id for cell in fixture.cells if predicate(cell)]
    return {
        "symptom_tags": extract_symptom_tags(state["raw_input"]),
        "polygon_geom": fixture.polygon_geom,
        "grounded_region": region,
        "h3_cells": cells,
    }


def _expand_date_range(date_range: tuple[str, str], days: int) -> tuple[str, str]:
    start = date.fromisoformat(date_range[0]) - timedelta(days=days)
    end = date.fromisoformat(date_range[1]) + timedelta(days=days)
    return start.isoformat(), end.isoformat()


def imagery_fixture_node(state: FieldState) -> FieldState:
    ndvi_grid: dict[str, float] = {}
    ndmi_grid: dict[str, float] = {}
    ndvi_delta: dict[str, float] = {}

    for cell_id in state["h3_cells"]:
        cell = CELL_LOOKUP[cell_id]
        modulation = (cell.row + cell.col) % 3
        if (cell.row, cell.col) in ANOMALY_COORDS:
            ndvi = 0.42 + modulation * 0.015
            ndmi = 0.58 + modulation * 0.02
            delta = -0.18 + modulation * 0.01
        elif cell.row <= 2 and cell.col >= 6:
            ndvi = 0.58 + modulation * 0.02
            ndmi = 0.44 + modulation * 0.015
            delta = -0.08 + modulation * 0.01
        else:
            ndvi = 0.70 + modulation * 0.02
            ndmi = 0.32 + modulation * 0.015
            delta = -0.03 + modulation * 0.005

        ndvi_grid[cell_id] = round(ndvi, 3)
        ndmi_grid[cell_id] = round(ndmi, 3)
        ndvi_delta[cell_id] = round(delta, 3)

    initial_cloud_fraction = 0.31
    cloud_retry_count = 1 if initial_cloud_fraction > 0.20 else 0
    final_cloud_fraction = 0.12 if cloud_retry_count else initial_cloud_fraction
    imagery_date_range = (
        _expand_date_range(state["date_range"], 7)
        if cloud_retry_count
        else state["date_range"]
    )

    return {
        "ndvi_grid": ndvi_grid,
        "ndmi_grid": ndmi_grid,
        "ndvi_delta": ndvi_delta,
        "initial_cloud_fraction": initial_cloud_fraction,
        "cloud_fraction": final_cloud_fraction,
        "cloud_retry_count": cloud_retry_count,
        "date_window_expanded": bool(cloud_retry_count),
        "imagery_date_range": imagery_date_range,
        "observation_date": "2026-05-29",
    }


def telemetry_fixture_node(state: FieldState) -> FieldState:
    tags = set(state["symptom_tags"])
    if "post-rain" in tags or "excess-water" in tags:
        rainfall_mm, soil_moisture = 42.0, 0.42
    elif "dryness" in tags or "wilting" in tags:
        rainfall_mm, soil_moisture = 3.0, 0.18
    else:
        rainfall_mm, soil_moisture = 12.0, 0.29
    return {
        "rainfall_mm": rainfall_mm,
        "soil_moisture": soil_moisture,
    }


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def diagnosis_node(state: FieldState) -> FieldState:
    anomaly_cells = [
        cell_id
        for cell_id in state["h3_cells"]
        if state["ndvi_delta"][cell_id] <= -0.12
        and state["ndvi_grid"][cell_id] <= 0.52
    ]

    confidence: dict[str, float] = {}
    quality_factor = 1.0 - state["cloud_fraction"] * 0.35
    rain_signal = _clamp(state["rainfall_mm"] / 50.0)
    soil_signal = _clamp((state["soil_moisture"] - 0.20) / 0.30)

    for cell_id in state["h3_cells"]:
        delta = state["ndvi_delta"][cell_id]
        ndmi = state["ndmi_grid"][cell_id]
        severity = _clamp((-delta - 0.05) / 0.15)
        moisture_signal = _clamp((ndmi - 0.38) / 0.28)
        evidence_score = (
            0.50 * severity
            + 0.20 * moisture_signal
            + 0.20 * rain_signal
            + 0.10 * soil_signal
        )
        if cell_id in anomaly_cells:
            score = 0.20 + 0.80 * evidence_score * quality_factor
        else:
            score = 0.60 + 0.25 * quality_factor - 0.25 * severity
        confidence[cell_id] = round(_clamp(score), 2)

    if anomaly_cells:
        anomaly_delta = mean(state["ndvi_delta"][cell] for cell in anomaly_cells)
        anomaly_ndmi = mean(state["ndmi_grid"][cell] for cell in anomaly_cells)
        overall_confidence = round(mean(confidence[cell] for cell in anomaly_cells), 2)
        diagnosis_code = "waterlogging_risk"
        diagnosis_title = "Waterlogging / Poor Drainage Stress"
        diagnosis_text = (
            f"{len(anomaly_cells)} of {len(state['h3_cells'])} grounded cells show "
            f"a mean NDVI delta of {anomaly_delta:.2f} and mean NDMI of "
            f"{anomaly_ndmi:.2f} after {state['rainfall_mm']:.0f} mm of rainfall. "
            "The combined spatial and telemetry evidence is consistent with "
            "localized excess-water stress."
        )
        recommended_actions = [
            "Inspect the grounded cells for ponding and blocked drainage.",
            "Avoid field traffic until the affected soil can support equipment.",
            "Recheck crop color and NDVI after drainage conditions improve.",
        ]
    else:
        overall_confidence = round(mean(confidence.values()), 2)
        diagnosis_code = "no_strong_anomaly"
        diagnosis_title = "No Strong Spatial Anomaly"
        diagnosis_text = (
            "The grounded cells do not cross the deterministic NDVI anomaly "
            "threshold. Continue field inspection and collect another observation "
            "if symptoms persist."
        )
        recommended_actions = [
            "Inspect the reported area and record any visible symptom pattern.",
            "Repeat the analysis when a newer clear observation is available.",
        ]

    return {
        "anomaly_cells": anomaly_cells,
        "confidence": confidence,
        "diagnosis_code": diagnosis_code,
        "diagnosis_title": diagnosis_title,
        "diagnosis_confidence": overall_confidence,
        "diagnosis_text": diagnosis_text,
        "recommended_actions": recommended_actions,
    }


def cartography_node(state: FieldState) -> FieldState:
    cells = []
    anomaly_set = set(state["anomaly_cells"])
    for cell_id in state["h3_cells"]:
        if cell_id in anomaly_set:
            status = "anomaly"
        elif state["ndvi_delta"][cell_id] <= -0.06:
            status = "watch"
        else:
            status = "healthy"
        cells.append(
            {
                "h3_cell": cell_id,
                "status": status,
                "ndvi": state["ndvi_grid"][cell_id],
                "ndmi": state["ndmi_grid"][cell_id],
                "ndvi_delta": state["ndvi_delta"][cell_id],
                "confidence": state["confidence"][cell_id],
            }
        )

    return {
        "deck_payload": {
            "contract": "deck.gl.fixture.v1",
            "source": "deterministic_fixture",
            "layers": [
                {
                    "id": "grounded-field-cells",
                    "type": "H3HexagonLayer",
                    "resolution": 9,
                    "pickable": True,
                    "color_by": "status",
                    "data": cells,
                }
            ],
            "field_boundary": state["polygon_geom"],
        }
    }
