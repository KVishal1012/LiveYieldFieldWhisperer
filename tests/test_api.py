import unittest

from liveyield.api import RequestValidationError, analyze_payload


class AnalyzePayloadTests(unittest.TestCase):
    def test_request_contract_accepts_optional_field_and_date_range(self) -> None:
        response = analyze_payload(
            {
                "raw_input": "The north-east corner is yellow after rain.",
                "field_id": "F-4421",
                "date_range": ["2026-05-24", "2026-05-31"],
            }
        )

        self.assertEqual(response["status"], "complete")
        self.assertEqual(response["field"]["field_id"], "F-4421")

    def test_request_body_must_be_an_object(self) -> None:
        with self.assertRaisesRegex(RequestValidationError, "JSON object"):
            analyze_payload(["not", "an", "object"])

    def test_raw_input_is_required(self) -> None:
        with self.assertRaisesRegex(RequestValidationError, "raw_input"):
            analyze_payload({"field_id": "F-4421"})

    def test_date_range_requires_two_strings(self) -> None:
        with self.assertRaisesRegex(RequestValidationError, "two ISO date strings"):
            analyze_payload({"raw_input": "yellow", "date_range": ["2026-05-24"]})


if __name__ == "__main__":
    unittest.main()
