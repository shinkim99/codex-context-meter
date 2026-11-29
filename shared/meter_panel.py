"""Temporary loopback panel shared by the Codex and Claude Code skills."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import secrets
from socketserver import TCPServer
import subprocess
import sys
from tempfile import TemporaryFile
from threading import Thread
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


IDLE_SECONDS = 600
METER_ROUTE = re.compile(r"/meter/[A-Za-z0-9_-]{32}/")
WAITING = {"status": "waiting"}
MAX_EXACT_TOKEN_COUNT = (1 << 53) - 1  # Largest integer the browser can represent exactly.


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class LoopbackServer(HTTPServer):
    allow_reuse_address = False
    allow_reuse_port = False

    def server_bind(self):
        # The address is fixed to loopback. HTTPServer's reverse DNS lookup can delay startup.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def utf8_console():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def valid_counts(used, capacity):
    return (type(used) is int and type(capacity) is int
            and 0 <= used <= MAX_EXACT_TOKEN_COUNT and 0 < capacity <= MAX_EXACT_TOKEN_COUNT)


def measurement(used, capacity, timestamp):
    if not valid_counts(used, capacity):
        return WAITING
    return {
        "status": "measured",
        "input": used,
        "capacity": capacity,
        "threshold": (capacity * 4 + 4) // 5,
        "percent": f"{used / capacity:.1%}",
        "measuredAt": timestamp,
    }


def headroom(data):
    return max(0, data["capacity"] - data["input"]), data["threshold"] - data["input"]


def print_usage(data, as_json=False):
    if as_json:
        print(json.dumps(data))
    elif data["status"] == "waiting":
        print("Waiting for a recorded token count and model context limit.")
    else:
        used = data["input"]
        capacity = data["capacity"]
        remaining, to_reference = headroom(data)
        reference = (f"{to_reference:,} to 80%" if to_reference >= 0 else
                     f"{-to_reference:,} above 80%")
        print(f"{data['percent']} · {used:,} / {capacity:,} tokens · "
              f"{remaining:,} remaining · {reference} · 80% line {data['threshold']:,} · recorded {data['measuredAt']}")


def serve(measure, product, language="en"):
    template = Path(__file__).with_name("meter.html").read_bytes()
    page = template.replace(b"PRODUCT_NAME", product.encode()).replace(b"DEFAULT_LANGUAGE", language.encode())
    script = Path(__file__).with_name("meter.js").read_bytes()
    route = f"/meter/{secrets.token_urlsafe(24)}/"
    deadline = monotonic() + IDLE_SECONDS
    stopped = False

    class MeterHandler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(3)
            super().setup()

        def send_content(self, body, media):
            self.send_response(200)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            nonlocal deadline
            if self.headers.get("Host") != host:
                self.send_error(403)
            elif self.path == route:
                deadline = monotonic() + IDLE_SECONDS
                self.send_content(page, "text/html; charset=utf-8")
            elif self.path == f"{route}meter.js":
                self.send_content(script, "text/javascript; charset=utf-8")
            elif self.path == f"{route}usage":
                deadline = monotonic() + IDLE_SECONDS
                self.send_content(json.dumps(measure()).encode(), "application/json")
            else:
                self.send_error(404)

        def do_POST(self):
            nonlocal stopped
            if self.headers.get("Host") != host or self.headers.get("Origin") != origin:
                self.send_error(403)
            elif self.path != f"{route}close":
                self.send_error(404)
            else:
                stopped = True
                self.send_content(b'{"status":"stopped"}', "application/json")

        def log_message(self, *_args):
            return

    with LoopbackServer(("127.0.0.1", 0), MeterHandler) as server:
        host = f"127.0.0.1:{server.server_port}"
        origin = f"http://{host}"
        server.timeout = 1
        print(origin + route, flush=True)
        sys.stdout.close()
        while not stopped and monotonic() < deadline:
            server.handle_request()


def start_meter(command):
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    with TemporaryFile() as diagnostics:
        process = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=diagnostics,
            text=True, encoding="utf-8", **options,
        )
        announcement = Queue(maxsize=1)
        assert process.stdout is not None
        stream = process.stdout

        def read_announcement():
            with stream:
                announcement.put(stream.readline().strip())

        Thread(target=read_announcement, daemon=True).start()
        try:
            url = announcement.get(timeout=8)
            meter_origin(url)
            with build_opener(ProxyHandler({}), NoRedirects()).open(url + "usage", timeout=3) as response:
                if json.load(response).get("status") not in {"measured", "waiting"}:
                    raise ValueError("Unexpected meter response")
        except (Empty, OSError, ValueError) as error:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            diagnostics.seek(0)
            detail = diagnostics.read(2048).decode("utf-8", errors="replace").strip()
            reason = detail or str(error) or type(error).__name__
            raise RuntimeError(f"The local meter did not start. {reason}") from None
    return url


def meter_origin(url):
    parsed = urlsplit(url)
    port = parsed.port
    if (parsed.scheme != "http" or not port or parsed.netloc != f"127.0.0.1:{port}"
            or not METER_ROUTE.fullmatch(parsed.path) or parsed.query or parsed.fragment):
        raise ValueError("Expected the local URL printed by the open command.")
    return f"http://{parsed.netloc}"


def stop_meter(url):
    origin = meter_origin(url)
    request = Request(url + "close", method="POST", headers={"Origin": origin})
    try:
        with build_opener(ProxyHandler({}), NoRedirects()).open(request, timeout=3) as response:
            if json.load(response).get("status") != "stopped":
                raise RuntimeError("The local meter did not confirm that it stopped.")
    except HTTPError as error:
        raise RuntimeError("That local address did not accept the meter stop request.") from error
    except OSError as error:
        raise RuntimeError("The local meter did not respond. It may already have stopped.") from error
