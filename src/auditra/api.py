"""Concurrent standard-library HTTP adapter for continuous transcript auditing."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from auditra.engine import audit_batch
from auditra.rules import RULESET_VERSION


MAX_REQUEST_BYTES = 8 * 1024 * 1024


class AuditHandler(BaseHTTPRequestHandler):
    server_version = "Auditra/0.1"

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path != "/health":
            self._send_json(404, {"error": "not_found"})
            return
        self._send_json(200, {"status": "ok", "ruleset_version": RULESET_VERSION})

    def do_POST(self) -> None:
        if self.path != "/v1/audit":
            self._send_json(404, {"error": "not_found"})
            return

        length_header = self.headers.get("Content-Length")
        try:
            length = int(length_header) if length_header is not None else -1
        except ValueError:
            length = -1

        if length < 0:
            self._send_json(411, {"error": "content_length_required"})
            return
        if length > MAX_REQUEST_BYTES:
            self._send_json(413, {"error": "request_too_large", "max_bytes": MAX_REQUEST_BYTES})
            return

        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if isinstance(payload, dict):
                payload = [payload]
            if not isinstance(payload, list):
                raise ValueError("request must be an interaction object or array")
            report = audit_batch(payload)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            self._send_json(400, {"error": "invalid_request", "message": str(exc)})
            return

        self._send_json(200, report)

    def log_message(self, format: str, *args: Any) -> None:
        # The assignment demo stays quiet; production should emit structured access logs.
        return


def build_server(host: str = "127.0.0.1", port: int = 8080) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), AuditHandler)
    server.daemon_threads = True
    return server


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Auditra HTTP audit service.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")

    server = build_server(args.host, args.port)
    print(f"Auditra API listening on {args.host}:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
