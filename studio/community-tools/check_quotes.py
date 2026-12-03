"""Check every quoted scripture in community post JSONs against the KJV.

    cd studio && .venv/bin/python community-tools/check_quotes.py ../content/community/2027-07-posts.json ...
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import scripture_check as sc

cache = json.loads(sc.CACHE.read_text()) if sc.CACHE.exists() else {}
bad = total = 0
for f in sys.argv[1:]:
    for p in json.load(open(f))["posts"]:
        pairs = []
        im = p.get("image") or {}
        if im.get("verse"):
            pairs.append((im["verse"], im["ref"]))
        blob = p.get("text", "") + " " + p.get("explanation", "")
        # "quote" (Book 1:2, KJV) or "quote" (Book 1:2)
        for q, ref in re.findall(r'"([^"]{12,}?)"[^"(]{0,40}?\(((?:[123] )?[A-Z][a-z]+(?: [a-z]+)? \d+:\d+(?:-\d+)?)(?:, KJV)?\)', blob):
            pairs.append((q, ref))
        for q, ref in pairs:
            total += 1
            text = " ".join(sc.fetch(cache, b, c) for b, c in sc.chapters(ref))
            parts = [s for s in re.split(r"\.\.\.|…", q) if sc.words(s)]
            if not text or not all(sc.found(s, text) for s in parts):
                bad += 1
                print(f"{p['date']}: [{ref}] {q}")
print(f"{total} quotes checked, {bad} not matched")
