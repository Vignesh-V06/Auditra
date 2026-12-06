"""Bounded-concurrency standard-library HTTP adapter for transcript auditing."""

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from auditra.engine import audit_batch
from auditra.rules import RULESET_VERSION


MAX_REQUEST_BYTES = 8 * 1024 * 1024
DEFAULT_MAX_WORKERS = 32


class AuditHandler(BaseHTTPRequestHandler):
    server_version = "Auditra/0.1"

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(10)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _method_not_allowed(self) -> None:
        self.close_connection = True
        self.send_response(405)
        self.send_header("Allow", "GET, POST")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self) -> None:
        self._method_not_allowed()

    def do_PUT(self) -> None:
        self._method_not_allowed()

    def do_PATCH(self) -> None:
        self._method_not_allowed()

    def do_DELETE(self) -> None:
        self._method_not_allowed()

    def do_OPTIONS(self) -> None:
        self._method_not_allowed()

    def do_GET(self) -> None:
        if self.path != "/health":
            self._send_json(404, {"error": "not_found"})
            return
        self._send_json(200, {"status": "ok", "ruleset_version": RULESET_VERSION})

    def do_POST(self) -> None:
        if self.path != "/v1/audit":
            self.close_connection = True
            self._send_json(404, {"error": "not_found"})
            return

        content_type = self.headers.get_content_type()
        if content_type != "application/json":
            self.close_connection = True
            self._send_json(415, {"error": "unsupported_media_type", "expected": "application/json"})
            return
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            self._send_json(501, {"error": "transfer_encoding_not_supported"})
            return

        length_headers = self.headers.get_all("Content-Length", [])
        if not length_headers:
            self.close_connection = True
            self._send_json(411, {"error": "content_length_required"})
            return
        if len(length_headers) != 1:
            self.close_connection = True
            self._send_json(400, {"error": "invalid_content_length"})
            return
        if not length_headers[0].isascii() or not length_headers[0].isdigit():
            self.close_connection = True
            self._send_json(400, {"error": "invalid_content_length"})
            return
        try:
            length = int(length_headers[0])
        except ValueError:
            self.close_connection = True
            self._send_json(400, {"error": "invalid_content_length"})
            return
        if length < 0:
            self.close_connection = True
            self._send_json(400, {"error": "invalid_content_length"})
            return
        if length > MAX_REQUEST_BYTES:
            self.close_connection = True
            self._send_json(413, {"error": "request_too_large", "max_bytes": MAX_REQUEST_BYTES})
            return

        try:
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("request body ended before Content-Length bytes were received")
            payload = json.loads(body.decode("utf-8"))
            if isinstance(payload, dict):
                payload = [payload]
            if not isinstance(payload, list):
                raise ValueError("request must be an interaction object or array")
            report = audit_batch(payload)
        except TimeoutError:
            self.close_connection = True
            self._send_json(408, {"error": "request_timeout"})
            return
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            self._send_json(400, {"error": "invalid_request", "message": str(exc)})
            return

        self._send_json(200, report)

    def log_message(self, format: str, *args: Any) -> None:
        # The assignment demo stays quiet; production should emit structured access logs.
        return


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Thread-per-request HTTP server with a fixed concurrency ceiling and listen backlog."""

    request_queue_size = 64

    def __init__(self, server_address: tuple[str, int], handler_class: type[BaseHTTPRequestHandler],
                 max_workers: int = DEFAULT_MAX_WORKERS):
        if max_workers < 1:
            raise ValueError("max_workers must be positive")
        self.max_workers = max_workers
        self._worker_slots = threading.BoundedSemaphore(max_workers)
        super().__init__(server_address, handler_class)
        self.daemon_threads = True

    def process_request(self, request: Any, client_address: Any) -> None:
        self._worker_slots.acquire()
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._worker_slots.release()
            raise

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._worker_slots.release()


def build_server(host: str = "127.0.0.1", port: int = 8080,
                 max_workers: int = DEFAULT_MAX_WORKERS) -> BoundedThreadingHTTPServer:
    return BoundedThreadingHTTPServer((host, port), AuditHandler, max_workers=max_workers)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Auditra HTTP audit service.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--max-workers", type=int, default=DEFAULT_MAX_WORKERS)
    args = parser.parse_args()

    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    if args.max_workers < 1:
        parser.error("--max-workers must be positive")

    server = build_server(args.host, args.port, args.max_workers)
    print(f"Auditra API listening on {args.host}:{server.server_port} (workers={server.max_workers})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
