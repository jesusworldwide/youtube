"""Render every spec that has no video yet, earliest publish date first, without uploading.

    caffeinate -i .venv/bin/python render_all.py [--min-free-gb 6]

Unlike queue_run.py it doesn't take the queue lock, so the daily upload runs keep working
while this renders far ahead. It skips specs already uploaded or rendered, specs whose song
audio isn't here yet, and stops if free disk space drops below --min-free-gb. A failed
render is retried once (the voice service sometimes returns no audio). Safe to re-run.
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

from queue_run import PROD, RENDERERS, audio_missing, log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-free-gb", type=float, default=6)
    a = ap.parse_args()
    todo = []
    for p in PROD.glob("*/*/spec.json"):
        s = json.loads(p.read_text())
        todo.append((s["youtube"].get("publish_at", ""), p))
    done = failed = 0
    for _, p in sorted(todo):
        s = json.loads(p.read_text())
        if s.get("youtube_id") or (p.parent / s.get("output", "video.mp4")).exists() or audio_missing(s):
            continue
        if shutil.disk_usage(PROD).free / 1e9 < a.min_free_gb:
            log(f"render_all: stopping, less than {a.min_free_gb} GB free")
            break
        for attempt in (1, 2):
            try:
                RENDERERS[s.get("kind", "daily-bread")](str(p))
                log(f"rendered {p.parent.name}")
                done += 1
                break
            except BaseException as e:  # keep going
                if isinstance(e, KeyboardInterrupt):
                    raise
                log(f"RENDER FAILED {p.parent.name} (try {attempt}): {e!r}")
                if attempt == 2:
                    failed += 1
                else:
                    time.sleep(30)
    log(f"render_all finished: {done} rendered, {failed} failed")


if __name__ == "__main__":
    main()
