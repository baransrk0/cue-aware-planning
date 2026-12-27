"""Local website for the live demo:  python demo/server.py  then open http://localhost:8000

It listens on this computer only. API keys arrive from the settings panel, stay in this process and go nowhere except to the provider they belong to.
"""
from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import threading
import traceback
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import certifi

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

import live  # noqa: E402

ROBOT = live.Robot()
PROVIDERS = {"openai": "OpenAI", "nvidia": "NVIDIA", "custom": "The provider"}


def info() -> dict:
    return {
        "models": [{"id": m.id, "label": m.label, "provider": m.provider, "note": m.note, "calibrated": bool(m.answers), "state": ROBOT.ready(m),
                    "name": m.name if m.id == "custom" else "", "url": m.url if m.id == "custom" and m.name else ""} for m in live.MODELS.values()],
        "names": sorted([*live.vocabulary(), *live.DRAWERS, *(f"{b} bin" for b in live.BINS)], key=str.lower), "target": live.TARGET,
        "vision": (HERE / "static/vendor/hand_landmarker.task").exists()}


def check_key(m: live.Model, key: str) -> str:
    """Lists the provider's models, which costs nothing. A refused key is not kept."""
    try:
        urllib.request.urlopen(urllib.request.Request(m.url.rstrip("/") + "/models", headers={"Authorization": f"Bearer {key}"}), timeout=15).close()
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise live.Problem(f"{PROVIDERS[m.provider]} refused this key. Check that you copied all of it.") from None
        return "Key saved. It could not be checked, so the first request will show whether it works."
    except OSError:
        return "Key saved. The provider could not be reached to check it."
    # NVIDIA shows its list to everybody, so an answer proves nothing there.
    return "Key saved and accepted." if m.provider == "openai" else "Key saved. The first request will show whether it works."


def settings(req: dict) -> dict:
    m, message = live.MODELS.get(req.get("model", "")), ""
    if m is None or m.provider == "local":
        raise live.Problem("This model needs no key.")
    with ROBOT.lock:
        if m.provider == "custom":
            ROBOT.set_custom(req.get("name", "").strip(), req.get("url", "").strip())
            message = "Model saved."
        if req.get("forget"):
            ROBOT.set_key(m.provider, "")
            message = "Key removed."
        elif key := req.get("key", "").strip():
            if not key.isascii() or any(c.isspace() for c in key):
                raise live.Problem("This doesn't look like an API key: it has spaces or special characters in it.")
            message = check_key(m, key)
            ROBOT.set_key(m.provider, key)
    return {"message": message, **info()}


class PageClosed(ConnectionError):
    """The page was closed while an answer was on its way. A type of its own, because a provider that hangs up raises a ConnectionError too."""


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        """A closed page is no fault. A Mac reports it as a BrokenPipeError, Windows as a ConnectionResetError or a ConnectionAbortedError."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


class Handler(SimpleHTTPRequestHandler):
    extensions_map = SimpleHTTPRequestHandler.extensions_map | {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm", ".task": "application/octet-stream"}

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(HERE / "static"), **k)

    def log_message(self, *_):  # requests hold what was said and, once, a key
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        # The page may talk to this server only. The hand tracking library would otherwise send usage logs to Google.
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; img-src 'self' data:; media-src 'self' blob:")
        super().end_headers()

    def ours(self) -> bool:
        """Only this page may talk to the server: another website open in the same browser must not use the key."""
        port = self.server.server_address[1]
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (origin is None or origin.removeprefix("http://") in hosts)

    def send(self, code: int, data: dict):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.ours():
            return self.send(403, {"error": "Open the page at http://localhost."})
        return self.send(200, info()) if self.path == "/api/info" else super().do_GET()

    def do_POST(self):
        if not self.ours() or self.headers.get("Content-Type") != "application/json":
            return self.send(403, {"error": "Open the page at http://localhost."})
        try:
            req = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 5_000_000)))
            if self.path == "/api/plan":
                return self.stream(req)
            if self.path == "/api/objects":
                with ROBOT.lock:
                    found = ROBOT.find(req.get("model", ""), req.get("picture", ""))
                return self.send(200, found)
            if self.path not in ("/api/reply", "/api/settings"):
                return self.send(404, {"error": "Not found"})
            self.send(200, live.reply(req) if self.path == "/api/reply" else settings(req))
        except live.Problem as e:
            self.send(400, {"error": str(e)})

    def stream(self, req: dict):
        """One JSON object per line, sent as soon as each step is done."""
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        write = threading.Lock()

        def emit(event: dict):
            with write:
                try:
                    self.wfile.write(json.dumps(event).encode() + b"\n")
                    self.wfile.flush()
                except ConnectionError:
                    raise PageClosed from None
        try:
            with ROBOT.lock:
                ROBOT.plan(req, emit)
        except live.Problem as e:
            emit({"type": "error", "text": str(e)})
        except PageClosed:
            pass
        except Exception:
            traceback.print_exc()
            emit({"type": "error", "text": "Something went wrong in the server. The terminal window shows the details."})


def trust_certificates():
    """Python from python.org on a Mac has no root certificates until a script of its installer is run. Every https call fails without them."""
    if not ssl.create_default_context().get_ca_certs():
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=8000)
    port = p.parse_args().port
    trust_certificates()
    print("Loading the planner ...", flush=True)
    live.prepare_cache()
    live.parts()
    for m in live.MODELS:
        live.thresholds(m)
    server = Server(("127.0.0.1", port), Handler)
    print(f"Open http://localhost:{port} in Chrome. Press Control-C here to stop; API keys are forgotten then.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
