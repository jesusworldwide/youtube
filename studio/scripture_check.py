"""Check every on-screen scripture quote in the specs word for word against the KJV.

    .venv/bin/python scripture_check.py [production/long production/shorts ...]

Fetches whole chapters from bible-api.com (public-domain KJV; only the reference is sent),
caches them in production/.kjv-cache.json, and reports any card or Short verse whose
words are not found, in order, in the chapter(s) it cites.
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "production" / ".kjv-cache.json"
ALIAS = {"Psalm": "Psalms", "Song of Songs": "Song of Solomon"}


def words(s: str) -> list[str]:
    s = s.replace("’", "'").replace("‘", "'").replace("-", "").lower()
    return re.findall(r"[a-z]+(?:'[a-z]+)?", s)


def chapters(ref: str) -> list[tuple[str, int]]:
    ref = re.sub(r"\(KJV\)|,\s*KJV", "", ref).strip()
    m = re.match(r"^((?:[123] )?[A-Za-z][A-Za-z ]*?)\s+(\d+)", ref)
    if not m:
        return []
    book = ALIAS.get(m.group(1).strip(), m.group(1).strip())
    out = [(book, int(m.group(2)))]
    for c in re.findall(r";\s*(\d+):", ref):  # "Acts 4:36–37; 11:19–30"
        out.append((book, int(c)))
    return out


def fetch(cache: dict, book: str, ch: int) -> str:
    key = f"{book} {ch}"
    if key not in cache:
        url = f"https://bible-api.com/{urllib.parse.quote(key)}?translation=kjv"
        for attempt in range(5):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "scripture-check"}), timeout=30) as r:
                    cache[key] = " ".join(v["text"] for v in json.load(r)["verses"])
                break
            except Exception as e:
                if attempt == 4:
                    print(f"  could not fetch {key}: {e}")
                    return ""
                time.sleep(10 * (attempt + 1))
        CACHE.write_text(json.dumps(cache))
        time.sleep(2.2)  # the service allows about 15 requests per 30 seconds
    return cache[key]


def found(quote: str, text: str) -> bool:
    q, t = words(quote), words(text)
    if not q:
        return True
    qs, ts = " ".join(q), " ".join(t)
    return qs in ts


def quotes(spec: dict) -> list[tuple[str, str]]:
    out = []
    for s in spec.get("segments", []):
        out += [(c["text"], c["ref"]) for c in s.get("cards", [])]
    if spec.get("verse"):
        v = spec["verse"]
        if isinstance(v, dict):
            out.append((v["text"], v["ref"]))
        else:
            out.append((v, spec["ref"]))
    return out


def main(dirs: list[str]) -> None:
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    bad = total = 0
    for d in dirs or ["production/long", "production/shorts"]:
        for p in sorted((ROOT / d).glob("*/spec.json")):
            spec = json.loads(p.read_text())
            for q, ref in quotes(spec):
                total += 1
                chs = chapters(ref)
                text = " ".join(fetch(cache, b, c) for b, c in chs)
                if not text or not found(q, text):
                    bad += 1
                    print(f"{p.parent.name}: [{ref}] {q}")
    print(f"{total} quotes checked, {bad} not matched")


if __name__ == "__main__":
    main(sys.argv[1:])
