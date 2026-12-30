"""Typed state and public response contracts for the field analysis graph."""

from typing import Any, Literal, NotRequired, Required, TypedDict


GeoJSON = dict[str, Any]
DateRange = tuple[str, str]


class FieldState(TypedDict, total=False):
    """Shared state accumulated as the deterministic graph executes."""

    # Layer 1: input and grounding
    raw_input: Required[str]
    symptom_tags: list[str]
    field_id: Required[str]
    polygon_geom: GeoJSON
    grounded_region: str
    h3_cells: list[str]
    date_range: DateRange

    # Layer 2: acquired fixture evidence
    ndvi_grid: dict[str, float]
    ndmi_grid: dict[str, float]
    ndvi_delta: dict[str, float]
    initial_cloud_fraction: float
    cloud_fraction: float
    cloud_retry_count: int
    date_window_expanded: bool
    imagery_date_range: DateRange
    observation_date: str
    rainfall_mm: float
    soil_moisture: float
    acquisition_mode: Literal["parallel"]

    # Layer 3: diagnosis and output
    anomaly_cells: list[str]
    confidence: dict[str, float]
    diagnosis_code: str
    diagnosis_title: str
    diagnosis_confidence: float
    diagnosis_text: str
    recommended_actions: list[str]
    deck_payload: dict[str, Any]
    trace: list["TraceEntry"]


class AnalyzeRequest(TypedDict, total=False):
    raw_input: Required[str]
    field_id: NotRequired[str]
    date_range: NotRequired[list[str]]


class TraceEntry(TypedDict):
    node: str
    status: Literal["complete"]
    detail: str


class FieldResult(TypedDict):
    field_id: str
    grounded_region: str
    polygon_geom: GeoJSON
    h3_cells: list[str]
    date_range: list[str]


class ImageryEvidence(TypedDict):
    source: Literal["deterministic_sentinel2_fixture"]
    bands: list[str]
    observation_date: str
    search_date_range: list[str]
    initial_cloud_fraction: float
    cloud_fraction: float
    cloud_retry_count: int
    date_window_expanded: bool
    ndvi_grid: dict[str, float]
    ndmi_grid: dict[str, float]
    ndvi_delta: dict[str, float]


class TelemetryEvidence(TypedDict):
    source: Literal["deterministic_weather_soil_fixture"]
    rainfall_mm: float
    soil_moisture: float


class EvidenceResult(TypedDict):
    acquisition_mode: Literal["parallel"]
    imagery: ImageryEvidence
    telemetry: TelemetryEvidence


class DiagnosisResult(TypedDict):
    code: str
    title: str
    text: str
    overall_confidence: float
    anomaly_cells: list[str]
    confidence: dict[str, float]
    recommended_actions: list[str]


class AnalyzeResponse(TypedDict):
    contract_version: Literal["phase2.fixture.v1"]
    request_id: str
    status: Literal["complete"]
    input: dict[str, Any]
    field: FieldResult
    evidence: EvidenceResult
    diagnosis: DiagnosisResult
    deck_payload: dict[str, Any]
    trace: list[TraceEntry]
