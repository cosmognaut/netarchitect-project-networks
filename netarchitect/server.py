"""Zero-dependency HTTP Web Dashboard & REST API server for NetArchitect."""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Tuple

from .engine import NetArchitectEngine
from .exceptions import NetArchitectError
from .models import NetworkSpec
from .presets import PRESET_REGISTRY

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
ENGINE = NetArchitectEngine()


def handle_api_plan(payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Pure request handler for POST /api/plan (also unit-testable without sockets)."""
    try:
        spec = NetworkSpec.from_dict(payload)
        plan = ENGINE.plan(spec)
        return HTTPStatus.OK, plan.to_dict()
    except NetArchitectError as exc:
        return HTTPStatus.UNPROCESSABLE_ENTITY, {
            "error_type": exc.__class__.__name__,
            "message": str(exc),
        }
    except (KeyError, TypeError, ValueError) as exc:
        return HTTPStatus.BAD_REQUEST, {
            "error_type": "InvalidRequestPayload",
            "message": str(exc),
        }


def handle_api_presets() -> Tuple[int, Dict[str, Any]]:
    """Return all built-in presets serialized as JSON."""
    return HTTPStatus.OK, {
        pid: asdict(spec) for pid, spec in PRESET_REGISTRY.items()
    }


class NetArchitectHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving static Web UI and JSON REST endpoints."""

    def _send_json(self, status: int, body: Dict[str, Any]) -> None:
        raw = json.dumps(body, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html_path: Path) -> None:
        if not html_path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "Web dashboard not found")
            return
        raw = html_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            self._send_html(WEB_DIR / "index.html")
        elif self.path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "service": "NetArchitect"})
        elif self.path == "/api/presets":
            status, body = handle_api_presets()
            self._send_json(status, body)
        else:
            self.send_error(HTTPStatus.NOT_FOUND, f"Unknown route: {self.path}")

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/api/plan":
            self.send_error(HTTPStatus.NOT_FOUND, f"Unknown route: {self.path}")
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"error_type": "JSONDecodeError", "message": f"Invalid JSON: {exc}"},
            )
            return
        status, body = handle_api_plan(payload)
        self._send_json(status, body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        print(f"[NetArchitect Web] {self.address_string()} - {format % args}")


def run_server(host: str = "0.0.0.0", port: int | None = None) -> None:
    """Start the NetArchitect HTTP server (supports Render/Railway PORT env var)."""
    bind_port = port or int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, bind_port), NetArchitectHandler)
    print(f"NetArchitect Web Dashboard running at http://{host}:{bind_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down NetArchitect server.")
    finally:
        server.server_close()
