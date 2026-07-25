import json
from threading import Barrier, current_thread
import unittest
from unittest.mock import patch

from liveyield.graph import AnalysisInputError, FieldGraph
from liveyield.nodes import imagery_fixture_node, telemetry_fixture_node


DEFAULT_REPORT = "My north-east corner looks yellowed after Tuesday's rain."


class FieldGraphTests(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = FieldGraph()

    def test_north_east_report_returns_grounded_waterlogging_diagnosis(self) -> None:
        response = self.graph.analyze(DEFAULT_REPORT)

        self.assertEqual(response["contract_version"], "phase2.fixture.v1")
        self.assertEqual(response["status"], "complete")
        self.assertEqual(response["field"]["grounded_region"], "north-east")
        self.assertEqual(len(response["field"]["h3_cells"]), 9)
        self.assertEqual(response["evidence"]["acquisition_mode"], "parallel")
        self.assertEqual(response["diagnosis"]["code"], "waterlogging_risk")
        self.assertEqual(len(response["diagnosis"]["anomaly_cells"]), 7)
        self.assertGreaterEqual(response["diagnosis"]["overall_confidence"], 0.75)

    def test_cloud_fixture_exercises_single_retry(self) -> None:
        imagery = self.graph.analyze(DEFAULT_REPORT)["evidence"]["imagery"]

        self.assertEqual(imagery["cloud_retry_count"], 1)
        self.assertTrue(imagery["date_window_expanded"])
        self.assertGreater(imagery["initial_cloud_fraction"], 0.20)
        self.assertLess(imagery["cloud_fraction"], 0.20)
        self.assertEqual(imagery["search_date_range"], ["2026-05-17", "2026-06-07"])

    def test_non_anomalous_region_returns_no_strong_anomaly(self) -> None:
        response = self.graph.analyze("The south-west corner looks dry.")

        self.assertEqual(response["field"]["grounded_region"], "south-west")
        self.assertEqual(response["diagnosis"]["code"], "no_strong_anomaly")
        self.assertEqual(response["diagnosis"]["anomaly_cells"], [])
        self.assertEqual(response["evidence"]["telemetry"]["rainfall_mm"], 3.0)

    def test_response_is_deterministic_and_json_serializable(self) -> None:
        first = self.graph.analyze(DEFAULT_REPORT)
        second = self.graph.analyze(DEFAULT_REPORT)

        self.assertEqual(first, second)
        self.assertEqual(len(first["request_id"]), 12)
        json.dumps(first)

    def test_acquisition_nodes_execute_in_parallel_workers(self) -> None:
        barrier = Barrier(2)
        worker_names: set[str] = set()

        def imagery_with_barrier(state):
            worker_names.add(current_thread().name)
            barrier.wait(timeout=2)
            return imagery_fixture_node(state)

        def telemetry_with_barrier(state):
            worker_names.add(current_thread().name)
            barrier.wait(timeout=2)
            return telemetry_fixture_node(state)

        with (
            patch("liveyield.graph.imagery_fixture_node", imagery_with_barrier),
            patch("liveyield.graph.telemetry_fixture_node", telemetry_with_barrier),
        ):
            response = self.graph.analyze(DEFAULT_REPORT)

        self.assertEqual(response["evidence"]["acquisition_mode"], "parallel")
        self.assertEqual(len(worker_names), 2)

    def test_unknown_field_is_rejected(self) -> None:
        with self.assertRaisesRegex(AnalysisInputError, "unknown field_id"):
            self.graph.analyze(DEFAULT_REPORT, field_id="missing")

    def test_invalid_date_order_is_rejected(self) -> None:
        with self.assertRaisesRegex(AnalysisInputError, "start must not be after end"):
            self.graph.analyze(DEFAULT_REPORT, date_range=("2026-06-01", "2026-05-01"))


if __name__ == "__main__":
    unittest.main()
