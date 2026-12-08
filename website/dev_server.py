"""Local preview of the site with the same URL rewrites as the root vercel.json.

    python3 website/dev_server.py [port]      (default 4174)

Serves only what the live site routes: each request is matched against the
rewrites in vercel.json (first match wins), and files under /website/ are
served as they are. Nothing else in the repo is reachable. Binds to
127.0.0.1 only. No dependencies.
"""
from __future__ import annotations

import json
import mimetypes
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
RULES = []
for r in json.loads((ROOT / "vercel.json").read_text())["rewrites"]:
    parts = re.split(r"(:\w+)", r["source"])
    pat = "".join(f"(?P<{p[1:]}>[^/]+)" if p.startswith(":") else re.escape(p) for p in parts)
    RULES.append((re.compile("^" + pat + "/?$"), r["destination"]))


def resolve(path: str) -> Path | None:
    for pat, dest in RULES:
        m = pat.match(path)
        if m:
            for k, v in m.groupdict().items():
                dest = dest.replace(":" + k, v)
            return ROOT / dest.lstrip("/")
    if path.startswith("/website/"):
        return ROOT / path.lstrip("/")
    return None


class Handler(SimpleHTTPRequestHandler):
    def send_head(self):
        f = resolve(unquote(urlsplit(self.path).path))
        if f is not None:
            f = f.resolve()
        if (f is None or ROOT not in f.parents or not f.is_file()
                or any(p.startswith(".") for p in f.relative_to(ROOT).parts)):  # no .env, .vercel, .git
            self.send_error(404)
            return None
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/json", "application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(f.stat().st_size))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        return f.open("rb")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4174
    print(f"Jesus Worldwide site: http://localhost:{port}/", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
