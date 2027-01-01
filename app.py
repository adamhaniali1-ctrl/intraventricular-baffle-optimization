"""Local desktop launcher and same-origin JSON API. Python 3.10+."""

import argparse
from backend import bridge, review, uncertainty, pipeline
from backend import candidates as tunnel, fit
from functools import lru_cache
import json
import mimetypes
import os
import re
import sqlite3
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from backend.imaging import Studies, ImageError, MAX_BYTES
from backend.store import Store, Conflict
from backend.workflow import DEFAULT, ROWS, GALLERY, handoff, run_stage

ROOT = Path(__file__).resolve().parent
UI = ROOT / "frontend"
FILES = {
    "/" + p.relative_to(UI).as_posix(): p
    for p in UI.rglob("*")
    if p.is_file()
    and p.suffix in {".html", ".css", ".js", ".png", ".svg", ".ttf", ".txt"}
}
FILES["/"] = UI / "studio.html"
FILES["/planning"] = UI / "index.html"


@lru_cache(maxsize=3)
def archive(studies, key):
    m, _, mask = studies.load(key)
    frame = tunnel.frame(m, mask)
    return frame, fit.read(key)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Cache-Control",
            (
                "private, max-age=3600"
                if mime in ("image/png", "font/ttf")
                else "no-store"
            ),
        )
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def data(self):
        n = int(self.headers.get("Content-Length", "0"))
        if self.headers.get_content_type() != "application/json" or not 0 < n <= 32768:
            raise ValueError("Expected a small JSON request.")
        obj = json.loads(self.rfile.read(n))
        if not isinstance(obj, dict):
            raise ValueError("Expected a JSON object.")
        return obj

    def route(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        if (
            host not in (f"127.0.0.1:{port}", f"localhost:{port}")
            or self.headers.get("Origin", f"http://{host}") != f"http://{host}"
        ):
            return self.reply(403, {"error": "Use the local application window."})
        method = self.command
        path = urlsplit(self.path).path
        store = self.server.store
        analysis = re.fullmatch(
            r"/api/pipeline/(034|000|025|035)(?:/([0-9a-f]{32})/(result|wall|rim|[BCU][0-9]{1,4}))?",
            path,
        )
        if analysis:
            k, run, item = analysis.groups()
            if method == "GET":
                return self.reply(
                    200, pipeline.artifact(k, run, item) if run else pipeline.state(k)
                )
            if method == "POST" and not run and self.headers.get("X-Planner") == "2":
                return self.reply(202, pipeline.start(k, self.data()))
            return self.reply(403, {"error": "Use the planner run control."})
        if method == "GET":
            bundle = re.fullmatch(
                r"/api/review/(034|000|025|035)/([1-9][0-9]{0,2})/([1-9][0-9]{0,2})/([0-9]{1,2})(?:/([0-9]{1,2}))?",
                path,
            )
            if bundle:
                key, a, b, q, i = bundle.groups()
                return self.reply(
                    200,
                    review.export(key, int(a), int(b), int(q), int(i or 0)),
                    "application/zip",
                )
            resource = re.fullmatch(
                r"/api/slicer/(034|000|025|035)/(study|volume|anatomy|catalog)(?:/([0-9]{1,2}))?",
                path,
            )
            if resource:
                key, name, ix = resource.groups()
                root = bridge.outputs(key)
                idx = int(ix or 0)
                folder = uncertainty.path(root, idx)
                if name == "study":
                    return self.reply(200, uncertainty.study(root, idx))
                if name == "volume":
                    payload = (root / "volume").read_bytes()
                elif name == "anatomy":
                    payload = (root / "reference").read_bytes() + (
                        folder / "anatomy"
                    ).read_bytes()
                else:
                    payload = (folder / name).read_bytes()
                return self.reply(
                    200,
                    payload,
                    (
                        "application/json"
                        if name == "study"
                        else "application/octet-stream"
                    ),
                )
            if path in (
                "/api/studies/pda/scan",
                "/api/studies/cta/scan",
                "/api/studies/hv34/scan",
                "/api/studies/hv0/scan",
                "/api/studies/hv25/scan",
                "/api/studies/hv35/scan",
            ):
                import gzip

                asset = ROOT / "anatomy" / (path.split("/")[3] + ".scan.gz")
                return self.reply(
                    200, gzip.decompress(asset.read_bytes()), "application/octet-stream"
                )
            if path in FILES:
                file = FILES[path]
                return self.reply(
                    200,
                    file.read_bytes(),
                    mimetypes.guess_type(file.name)[0] or "application/octet-stream",
                )
            if path == "/api/studies":
                return self.reply(200, self.server.studies.catalog())
            choice = re.fullmatch(
                r"/api/studies/(hv34|hv0|hv25|hv35)/patches(?:/([0-9]{1,3}))?", path
            )
            if choice:
                f, rows = archive(self.server.studies, choice[1])
                if choice[2] is None:
                    return self.reply(200, rows)
                idx = int(choice[2])
                if not 0 <= idx < len(rows["items"]):
                    raise LookupError()
                return self.reply(
                    200,
                    tunnel.encode(fit.parts(f, rows["items"][idx])),
                    "application/octet-stream",
                )
            m = re.fullmatch(
                r"/api/studies/(hv[0-9]+|[a-f0-9]{32})/(info|pixels|mesh|wall)", path
            )
            if m:
                result = self.server.studies.resource(*m.groups())
                return self.reply(
                    200,
                    result,
                    (
                        "application/octet-stream"
                        if isinstance(result, bytes)
                        else "application/json"
                    ),
                )
            if path == "/api/bootstrap":
                return self.reply(
                    200,
                    dict(
                        schema=1,
                        mode="demo",
                        defaults=DEFAULT,
                        gallery=GALLERY,
                        examples=ROWS,
                        cases=store.list(),
                    ),
                )
            if path == "/api/cases":
                return self.reply(200, store.list())
        elif self.headers.get("X-Planner") != "2":
            return self.reply(403, {"error": "Missing application header."})
        if path == "/api/studies" and method == "POST":
            size = int(self.headers.get("Content-Length", 0))
            if (
                self.headers.get_content_type() != "application/octet-stream"
                or not 0 < size <= MAX_BYTES
            ):
                return self.reply(
                    413, {"error": "Select up to 256 MiB of image files."}
                )
            return self.reply(201, self.server.studies.ingest(self.rfile.read(size)))
        if path == "/api/cases" and method == "POST":
            obj = self.data()
            return self.reply(
                201, store.create(obj.get("name"), obj.get("state", DEFAULT))
            )
        match = re.fullmatch(r"/api/cases/([a-f0-9]{32})(?:/(workflow|run/\w+))?", path)
        if match:
            key, op = match.groups()
            if method == "GET" and op in (None, "workflow"):
                case = store.get(key)
                return self.reply(200, handoff(case) if op else case)
            if method == "PUT" and op is None:
                obj = self.data()
                return self.reply(
                    200,
                    store.save(
                        key, obj.get("name"), obj.get("state"), obj.get("revision")
                    ),
                )
            if method == "POST" and op and op.startswith("run/"):
                return self.reply(200, run_stage(store.get(key), op[4:]))
        self.reply(404, {"error": "Unknown resource."})

    def handle_request(self):
        try:
            self.route()
        except ImageError as exc:
            self.reply(422, {"error": str(exc)})
        except (Conflict, RuntimeError) as exc:
            self.reply(409, {"error": str(exc)})
        except (ValueError, RecursionError):
            self.reply(400, {"error": "Invalid case data or settings."})
        except LookupError:
            self.reply(404, {"error": "Case not found."})
        except (sqlite3.Error, OSError):
            self.reply(
                503,
                {"error": "Local storage unavailable. Check permissions and retry."},
            )

    do_GET = do_POST = do_PUT = handle_request


def server(db, port=0):
    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.store = Store(db)
    http.studies = Studies(Path(db).parent)
    return http


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8796)
    parser.add_argument("--db", type=Path, default=ROOT / ".local" / "cases.sqlite3")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    args.db.parent.mkdir(parents=True, exist_ok=True)
    try:
        app = server(args.db, args.port)
    except OSError:
        if args.port != 8796:
            raise
        app = server(args.db, 0)
    with app:
        url = f"http://127.0.0.1:{app.server_port}/"
        print(
            "Baffle Planner  •  Slicer research workspace\n"
            + url
            + "\nKeep this window open. Press Control-C to stop.",
            flush=True,
        )
        if not args.no_browser:
            webbrowser.open(url + "search.html?study=025")
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            pass
