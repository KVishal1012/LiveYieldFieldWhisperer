"""Orchestration for the deterministic Phase 2 field-analysis graph."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
from typing import cast

from .contracts import AnalyzeResponse, DateRange, FieldState, TraceEntry
from .fixtures import FIELD_FIXTURES
from .nodes import (
    cartography_node,
    diagnosis_node,
    geo_grounding_node,
    imagery_fixture_node,
    telemetry_fixture_node,
)


class AnalysisInputError(ValueError):
    """Raised when an analysis request cannot satisfy the graph contract."""


def _validate_date_range(value: DateRange) -> DateRange:
    try:
        start = date.fromisoformat(value[0])
        end = date.fromisoformat(value[1])
    except (TypeError, ValueError) as exc:
        raise AnalysisInputError("date_range must contain two ISO dates") from exc
    if start > end:
        raise AnalysisInputError("date_range start must not be after end")
    return start.isoformat(), end.isoformat()


def _trace(node: str, detail: str) -> TraceEntry:
    return {"node": node, "status": "complete", "detail": detail}


class FieldGraph:
    """Small graph runner whose acquisition layer executes in parallel."""

    def analyze(
        self,
        raw_input: str,
        field_id: str = "F-4421",
        date_range: DateRange | None = None,
    ) -> AnalyzeResponse:
        if not isinstance(raw_input, str) or not raw_input.strip():
            raise AnalysisInputError("raw_input must be a non-empty string")
        if len(raw_input.strip()) > 500:
            raise AnalysisInputError("raw_input must be 500 characters or fewer")

        fixture = FIELD_FIXTURES.get(field_id)
        if fixture is None:
            raise AnalysisInputError(f"unknown field_id: {field_id}")

        requested_range = _validate_date_range(
            date_range or fixture.default_date_range
        )
        state: FieldState = {
            "raw_input": raw_input.strip(),
            "field_id": field_id,
            "date_range": requested_range,
            "trace": [],
        }

        state.update(geo_grounding_node(state, fixture))
        state["trace"].append(
            _trace(
                "GeoGrounding",
                f"{len(state['h3_cells'])} cells grounded to {state['grounded_region']}",
            )
        )

        state["acquisition_mode"] = "parallel"
        with ThreadPoolExecutor(
            max_workers=2,
            thread_name_prefix="field-acquisition",
        ) as executor:
            imagery_future = executor.submit(imagery_fixture_node, state.copy())
            telemetry_future = executor.submit(telemetry_fixture_node, state.copy())
            imagery_result = imagery_future.result()
            telemetry_result = telemetry_future.result()

        state.update(imagery_result)
        state.update(telemetry_result)
        state["trace"].extend(
            [
                _trace(
                    "Sentinel2Fixture",
                    f"{len(state['ndvi_grid'])} cells; cloud retry "
                    f"{state['cloud_retry_count']}",
                ),
                _trace(
                    "TelemetryFixture",
                    f"{state['rainfall_mm']:.0f} mm rainfall; soil moisture "
                    f"{state['soil_moisture']:.2f}",
                ),
            ]
        )

        state.update(diagnosis_node(state))
        state["trace"].append(
            _trace(
                "DiagnosisAgent",
                f"{len(state['anomaly_cells'])} anomaly cells scored",
            )
        )

        state.update(cartography_node(state))
        state["trace"].append(
            _trace("CartographyNode", "deck.gl fixture payload assembled")
        )
        return self._build_response(state)

    @staticmethod
    def _build_response(state: FieldState) -> AnalyzeResponse:
        request_key = "|".join(
            [
                state["field_id"],
                state["raw_input"],
                state["date_range"][0],
                state["date_range"][1],
            ]
        )
        request_id = hashlib.sha256(request_key.encode("utf-8")).hexdigest()[:12]

        response = {
            "contract_version": "phase2.fixture.v1",
            "request_id": request_id,
            "status": "complete",
            "input": {
                "raw_input": state["raw_input"],
                "symptom_tags": state["symptom_tags"],
            },
            "field": {
                "field_id": state["field_id"],
                "grounded_region": state["grounded_region"],
                "polygon_geom": state["polygon_geom"],
                "h3_cells": state["h3_cells"],
                "date_range": list(state["date_range"]),
            },
            "evidence": {
                "acquisition_mode": state["acquisition_mode"],
                "imagery": {
                    "source": "deterministic_sentinel2_fixture",
                    "bands": ["B04", "B08", "B11", "SCL"],
                    "observation_date": state["observation_date"],
                    "search_date_range": list(state["imagery_date_range"]),
                    "initial_cloud_fraction": state["initial_cloud_fraction"],
                    "cloud_fraction": state["cloud_fraction"],
                    "cloud_retry_count": state["cloud_retry_count"],
                    "date_window_expanded": state["date_window_expanded"],
                    "ndvi_grid": state["ndvi_grid"],
                    "ndmi_grid": state["ndmi_grid"],
                    "ndvi_delta": state["ndvi_delta"],
                },
                "telemetry": {
                    "source": "deterministic_weather_soil_fixture",
                    "rainfall_mm": state["rainfall_mm"],
                    "soil_moisture": state["soil_moisture"],
                },
            },
            "diagnosis": {
                "code": state["diagnosis_code"],
                "title": state["diagnosis_title"],
                "text": state["diagnosis_text"],
                "overall_confidence": state["diagnosis_confidence"],
                "anomaly_cells": state["anomaly_cells"],
                "confidence": state["confidence"],
                "recommended_actions": state["recommended_actions"],
            },
            "deck_payload": state["deck_payload"],
            "trace": state["trace"],
        }
        return cast(AnalyzeResponse, response)


def run_analysis(
    raw_input: str,
    field_id: str = "F-4421",
    date_range: DateRange | None = None,
) -> AnalyzeResponse:
    return FieldGraph().analyze(raw_input, field_id, date_range)
