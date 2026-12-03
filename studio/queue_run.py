"""Production queue: render what's missing, upload what's ready, within YouTube's quota.

    .venv/bin/python queue_run.py [--render-only] [--max-uploads 5]

Runs daily via launchd (see studio/com.jesusworldwide.studio.plist). Safe to re-run:
specs that already have a youtube_id are skipped, and quota errors stop uploading
cleanly until the next day.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import traceback
from pathlib import Path

from googleapiclient.errors import HttpError
import google.auth.exceptions
import httplib2

import make_long
import make_short
import yt_publish

RENDERERS = {"daily-bread": make_short.main, "music-video": make_long.main, "compilation": make_long.main}

ROOT = Path(__file__).resolve().parent.parent
PROD = ROOT / "production"
LOG = PROD / "queue.log"


def log(msg: str) -> None:
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M} {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


def specs() -> list[Path]:
    """Upload order (the channel's daily upload cap is the bottleneck): anything going public
    within 3 days first, then music releases (so they're scheduled on YouTube early), then by date."""
    soon = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = []
    for p in sorted(PROD.glob("*/*/spec.json")):
        s = json.loads(p.read_text())
        pub = s["youtube"].get("publish_at", "")
        rank = 0 if pub <= soon else 1 if s.get("kind") in ("music-video", "compilation") else 2
        items.append((rank, pub, p))
    return [p for *_, p in sorted(items)]


def tidy(folder: Path) -> None:
    """After upload, drop the render intermediates (~10 MB a Short); keep spec, voice and video."""
    import shutil
    if not (folder / "spec.json").exists() or '"daily-bread"' not in (folder / "spec.json").read_text():
        return
    for f in folder.glob("slide*"):
        f.unlink(missing_ok=True)
    shutil.rmtree(folder / ".chrome", ignore_errors=True)


def main() -> None:
    import fcntl
    PROD.mkdir(parents=True, exist_ok=True)
    lock = open(PROD / ".queue.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("another queue run is in progress; exiting")
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--render-only", action="store_true")
    ap.add_argument("--max-uploads", type=int, default=5)
    # A year of specs at ~3 min per render would hold the lock for most of a day, so each
    # run renders only the next few (earliest publish dates first).
    ap.add_argument("--max-renders", type=int, default=12)
    a = ap.parse_args()
    # The Mac may wake for the 09:15 run before Wi-Fi reconnects (14 Nov 2026: every upload
    # failed on DNS). Wait up to 10 minutes for the network before doing anything.
    import socket
    import time
    for _ in range(20):
        try:
            socket.getaddrinfo("www.googleapis.com", 443)
            break
        except OSError:
            time.sleep(30)
    else:
        log("no internet connection after 10 minutes; exiting")
        return
    now = dt.datetime.now(dt.timezone.utc)
    uploads = renders = 0
    for p in specs():
        s = json.loads(p.read_text())
        video = p.parent / s.get("output", "video.mp4")
        if s.get("youtube_id"):
            continue
        if not video.exists():
            if renders >= a.max_renders:
                continue
            renders += 1
            try:
                RENDERERS[s.get("kind", "daily-bread")](str(p))
                log(f"rendered {p.parent.name}")
            except BaseException as e:  # keep the queue going
                log(f"RENDER FAILED {p.parent.name}: {e!r}")
                continue
        if a.render_only or uploads >= a.max_uploads:
            continue
        pub = s["youtube"].get("publish_at")
        if pub and dt.datetime.fromisoformat(pub.replace("Z", "+00:00")) < now + dt.timedelta(minutes=30):
            log(f"SKIP {p.parent.name}: publish time {pub} has passed; needs a new date")
            continue
        try:
            yt_publish.main(str(p))
            uploads += 1
            log(f"uploaded {p.parent.name} -> {json.loads(p.read_text()).get('youtube_id')}")
            tidy(p.parent)
        except HttpError as e:
            msg = str(e).lower()
            if "quota" in msg or "uploadlimitexceeded" in msg or "exceeded the number of videos" in msg:
                log("daily quota / channel upload limit reached; stopping uploads until tomorrow")
                a.render_only = True
                continue
            log(f"UPLOAD FAILED {p.parent.name}: {e}")
        except (OSError, TimeoutError, httplib2.HttpLib2Error, google.auth.exceptions.TransportError) as e:
            # network is down: don't burn through the whole queue; the next run retries
            log(f"UPLOAD FAILED {p.parent.name}: network error {e!r}; stopping uploads for this run")
            a.render_only = True
        except Exception:
            log(f"UPLOAD FAILED {p.parent.name}: {traceback.format_exc(limit=2)}")
    log(f"run finished: {uploads} uploaded")


if __name__ == "__main__":
    sys.exit(main())
