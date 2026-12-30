"""Dependency-free static server and `/api/analyze` JSON endpoint."""

import argparse
from collections.abc import Mapping
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .contracts import AnalyzeResponse, DateRange
from .graph import AnalysisInputError, run_analysis


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAX_REQUEST_BYTES = 64 * 1024


class RequestValidationError(ValueError):
    """Raised when an HTTP request does not match AnalyzeRequest."""


def analyze_payload(payload: object) -> AnalyzeResponse:
    if not isinstance(payload, Mapping):
        raise RequestValidationError("request body must be a JSON object")

    raw_input = payload.get("raw_input")
    if not isinstance(raw_input, str) or not raw_input.strip():
        raise RequestValidationError("raw_input must be a non-empty string")

    field_id = payload.get("field_id", "F-4421")
    if not isinstance(field_id, str) or not field_id.strip():
        raise RequestValidationError("field_id must be a non-empty string")

    raw_date_range = payload.get("date_range")
    date_range: DateRange | None = None
    if raw_date_range is not None:
        if (
            not isinstance(raw_date_range, (list, tuple))
            or len(raw_date_range) != 2
            or not all(isinstance(value, str) for value in raw_date_range)
        ):
            raise RequestValidationError("date_range must contain two ISO date strings")
        date_range = raw_date_range[0], raw_date_range[1]

    try:
        return run_analysis(raw_input, field_id.strip(), date_range)
    except AnalysisInputError as exc:
        raise RequestValidationError(str(exc)) from exc


class LiveYieldRequestHandler(SimpleHTTPRequestHandler):
    server_version = "LiveYieldFixture/0.2"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(PROJECT_ROOT), **kwargs)

    def do_POST(self) -> None:  # noqa: N802 - inherited HTTP method name
        if urlsplit(self.path).path != "/api/analyze":
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"error": "not_found", "message": "endpoint not found"},
            )
            return

        content_type = self.headers.get_content_type()
        if content_type != "application/json":
            self._send_json(
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                {
                    "error": "unsupported_media_type",
                    "message": "Content-Type must be application/json",
                },
            )
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {
                    "error": "invalid_request_size",
                    "message": f"request body must be 1-{MAX_REQUEST_BYTES} bytes",
                },
            )
            return

        try:
            payload = json.loads(self.rfile.read(content_length))
            response = analyze_payload(payload)
        except json.JSONDecodeError:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "invalid_json", "message": "request body is not valid JSON"},
            )
            return
        except RequestValidationError as exc:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "invalid_request", "message": str(exc)},
            )
            return

        self._send_json(HTTPStatus.OK, response)

    def do_GET(self) -> None:  # noqa: N802 - inherited HTTP method name
        if urlsplit(self.path).path == "/api/analyze":
            self._send_json(
                HTTPStatus.METHOD_NOT_ALLOWED,
                {"error": "method_not_allowed", "message": "use POST /api/analyze"},
                extra_headers={"Allow": "POST"},
            )
            return
        super().do_GET()

    def _send_json(
        self,
        status: HTTPStatus,
        payload: Mapping[str, Any],
        extra_headers: Mapping[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status.value)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)


def create_server(host: str, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), LiveYieldRequestHandler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Live Yield fixture API")
    parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "5173")))
    args = parser.parse_args()

    server = create_server(args.host, args.port)
    print(f"Live Yield fixture API serving on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
