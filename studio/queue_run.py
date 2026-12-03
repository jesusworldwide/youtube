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
import make_narrated
import make_short
import make_song_short
import yt_publish

RENDERERS = {"daily-bread": make_short.main, "music-video": make_long.main, "compilation": make_long.main,
             "narrated": make_narrated.main, "song-short": make_song_short.main}
LONG = ("music-video", "compilation", "narrated")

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
    within 3 days first, then long videos due within 6 weeks (so they're scheduled on YouTube
    early and their premiere pages exist), then everything by publish date."""
    now = dt.datetime.now(dt.timezone.utc)
    soon = (now + dt.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    weeks6 = (now + dt.timedelta(days=42)).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = []
    for p in sorted(PROD.glob("*/*/spec.json")):
        s = json.loads(p.read_text())
        pub = s["youtube"].get("publish_at", "")
        rank = 0 if pub <= soon else 1 if s.get("kind") in LONG and pub <= weeks6 else 2
        items.append((rank, pub, p))
    return [p for *_, p in sorted(items)]


def tidy(folder: Path) -> None:
    """After upload, drop the render intermediates (~10 MB a Short); keep spec, voice and video."""
    import shutil
    shutil.rmtree(folder / ".chrome", ignore_errors=True)
    for f in [*folder.glob("slide*"), *folder.glob("_*.html"), *folder.glob("card.*")]:
        f.unlink(missing_ok=True)


def audio_missing(s: dict) -> list[str]:
    """Song files a spec needs that aren't here yet (e.g. new songs waiting on the owner)."""
    files = [t["file"] for t in s.get("tracks", [])] + [seg["song"]["file"] for seg in s.get("segments", []) if seg.get("song")]
    if s.get("kind") == "song-short":
        files.append(s["song"]["file"])
    return [f for f in files if not Path(f).exists()]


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
    # Don't render far ahead of what can be uploaded (uploads are capped by quota): scripts edited
    # later still get picked up, and the disk doesn't fill with waiting videos.
    ap.add_argument("--render-ahead", type=int, default=15)
    ap.add_argument("--render-minutes", type=int, default=90)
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
    started = time.monotonic()
    uploads = renders = 0
    order = specs()
    waiting = sum(1 for p in order if not json.loads(p.read_text()).get("youtube_id")
                  and (p.parent / json.loads(p.read_text()).get("output", "video.mp4")).exists())
    for p in order:
        s = json.loads(p.read_text())
        video = p.parent / s.get("output", "video.mp4")
        if s.get("youtube_id"):
            continue
        missing = audio_missing(s)
        if missing:
            log(f"WAITING {p.parent.name}: audio not here yet ({', '.join(Path(m).name for m in missing)})")
            continue
        if not video.exists():
            if renders >= a.max_renders or waiting >= a.render_ahead or time.monotonic() - started > a.render_minutes * 60:
                continue
            renders += 1
            try:
                RENDERERS[s.get("kind", "daily-bread")](str(p))
                waiting += 1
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
            waiting -= 1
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
