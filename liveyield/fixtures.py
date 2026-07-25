"""Small deterministic fixtures used until live geospatial sources are wired."""

from dataclasses import dataclass

from .contracts import DateRange, GeoJSON


@dataclass(frozen=True)
class FixtureCell:
    cell_id: str
    row: int
    col: int


@dataclass(frozen=True)
class FieldFixture:
    field_id: str
    name: str
    polygon_geom: GeoJSON
    default_date_range: DateRange
    cells: tuple[FixtureCell, ...]


def _build_cells() -> tuple[FixtureCell, ...]:
    # These identifiers intentionally match the Phase 1 UI fixture. A live H3
    # polyfill replaces them when field ingestion is connected.
    return tuple(
        FixtureCell(
            cell_id=f"892a1072{index:03d}",
            row=index // 9,
            col=index % 9,
        )
        for index in range(54)
    )


FIELD_F4421 = FieldFixture(
    field_id="F-4421",
    name="North Ridge - Field 27",
    polygon_geom={
        "type": "Polygon",
        "coordinates": [
            [
                [-93.42, 42.01],
                [-93.38, 42.02],
                [-93.37, 41.98],
                [-93.41, 41.97],
                [-93.42, 42.01],
            ]
        ],
    },
    default_date_range=("2026-05-24", "2026-05-31"),
    cells=_build_cells(),
)


FIELD_FIXTURES: dict[str, FieldFixture] = {
    FIELD_F4421.field_id: FIELD_F4421,
}


CELL_LOOKUP: dict[str, FixtureCell] = {
    cell.cell_id: cell
    for field in FIELD_FIXTURES.values()
    for cell in field.cells
}


ANOMALY_COORDS = {
    (0, 6),
    (0, 7),
    (0, 8),
    (1, 6),
    (1, 7),
    (1, 8),
    (2, 7),
}
