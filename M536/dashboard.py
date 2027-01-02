"""Loopback-only read-only dashboard, also works on extracted review archives."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, threading, re

HERE = Path(__file__).resolve().parent


def start(root, port):
    if not port:
        return

    class View(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            name = self.path.split("?")[0][1:]
            mime = "application/json"
            if name in ("", "three.js"):
                mime = "text/javascript" if name else "text/html; charset=utf-8"
                body = (HERE / (name or "gallery.html")).read_bytes()
            elif name == "index.json":

                def get(f):
                    return json.loads(f.read_bytes()) if f.exists() else {}

                body = json.dumps(
                    dict(
                        progress=get(root / "progress.json"),
                        complete=sorted(f.parent.name for f in root.glob("gen-*/summary.json")),
                        board=get(root / "leaderboard.json") or [],
                        clock=get(root / "clock.json"),
                    )
                ).encode()
            elif (
                re.fullmatch(
                    r"gen-[0-9]+/(?:summary.json|ranking.txt|c-[a-zA-Z0-9]+/(?:flow.json|wall.bin|parameters.json|results.json|ancestry.json))",
                    name,
                )
                and (root / name).is_file()
                and (root / name).resolve().is_relative_to(root)
            ):
                body = (root / name).read_bytes()
                if name.endswith("bin"):
                    mime = "application/octet-stream"
                if name.endswith("txt"):
                    mime = "text/plain; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except BrokenPipeError:
                pass

    server = ThreadingHTTPServer(("127.0.0.1", port), View)
    print(f"Gallery · http://127.0.0.1:{port}", flush=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    import sys

    start(Path(sys.argv[1]).expanduser().resolve(), int(sys.argv[2]) if len(sys.argv) > 2 else 8536)
    threading.Event().wait()
