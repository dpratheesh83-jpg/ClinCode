"""Coder API — the human-review entry point.

Endpoints (stdlib HTTP, zero dependencies so it runs anywhere; the
FastAPI/uvicorn shape from the M1 sources is a drop-in swap because all
logic lives in ``handle``):

    GET  /health
    POST /code-note     {"text": "...", "encounter_id": "..."} -> coded encounter JSON
    POST /decisions     {"encounter_id", "coder_id", "action", "final_code"?} -> validated decision

No endpoint submits a claim. Accept/reject/amend is always a human.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))

_snapshot = None


def _snapshot_obj():
    global _snapshot
    if _snapshot is None:
        from clincode_ml.pipeline import load_default_snapshot

        _snapshot = load_default_snapshot(str(ROOT / "config" / "terminology_icd10.json"))
    return _snapshot


def handle(method: str, path: str, body: dict | None) -> tuple[int, dict]:
    body = body or {}
    if method == "GET" and path == "/health":
        return 200, {"status": "ok", "service": "coder-api"}
    if method == "GET" and path in ("/", "/docs"):
        return 200, {
            "service": "ClinCode coder-api",
            "endpoints": {
                "GET /health": "liveness",
                "POST /code-note": '{"text": "<note>", "encounter_id": "optional"} -> evidence-backed code suggestions',
                "POST /decisions": '{"encounter_id", "coder_id", "action": accept|reject|amend|add_manual, "final_code"?}',
            },
            "try": "POST /code-note with a synthetic note, e.g. DISCHARGE DIAGNOSIS + '1. Pneumonia, unspecified organism'",
            "note": "Synthetic demo data only — a human coder reviews every suggestion.",
        }
    if method == "POST" and path == "/code-note":
        text = body.get("text") or ""
        if not text.strip():
            return 400, {"error": "text is required"}
        from clincode_ml.pipeline import code_note

        result = code_note(
            text,
            _snapshot_obj(),
            encounter_id=body.get("encounter_id") or "api-encounter",
            note_id=body.get("note_id") or "api-note",
        )
        return 200, result.to_dict()
    if method == "POST" and path == "/decisions":
        from libs.clincode_domain.models import CoderDecision

        try:
            decision = CoderDecision(
                encounter_id=body["encounter_id"],
                coder_id=body["coder_id"],
                action=body["action"],
                suggestion_id=body.get("suggestion_id"),
                final_code=body.get("final_code"),
                rationale=body.get("rationale", ""),
            )
        except (KeyError, ValueError) as exc:
            return 400, {"error": str(exc)}
        return 201, {
            "encounter_id": decision.encounter_id,
            "coder_id": decision.coder_id,
            "action": decision.action,
            "final_code": decision.final_code,
        }
    return 404, {"error": "not found"}


class _Handler(BaseHTTPRequestHandler):
    def _reply(self, method: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            body = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            body = {}
        status, payload = handle(method, self.path.split("?")[0], body)
        data = json.dumps(payload, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        self._reply("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._reply("POST")

    def log_message(self, *args) -> None:  # keep container logs quiet
        pass


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8001
    server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
    print(f"coder-api listening on 0.0.0.0:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
