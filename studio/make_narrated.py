"""Render narrated long-form videos (1920x1080): Bible Stories, teachings, specials and
soaking sets with scripture readings. Specs come from long_specs.py.

    .venv/bin/python make_narrated.py ../production/long/<slug>/spec.json

A spec has "segments", played in order. Each segment is one of:
  {"title", "text", "cards": [{"text", "ref"}]}      narration (AI voice) under a section card;
                                                      scripture cards appear while they are read
  {"title", "music": "intro" | "outro", "seconds"}   a song excerpt under the title / end card
  {"title", "song": {"file", "title", "verse", "ref"}} a whole song under its artwork (soaking sets)
Story specs ("bed": "song") get a soft, vocal-reduced music bed under the narration; soaking
sets ("bed": "pad") get a quiet chord pad under the readings; teachings have no bed.

Writes video.mp4, thumbnail.png and fills {CHAPTERS} in the YouTube description.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import json
import re
import sys
import time
import wave
from pathlib import Path

from make_short import CHORDS, FFMPEG, LOGO, THEMES, _tts, ass_time, chrome_shot, find_span, run, song_pool

W, H, FPS = 1920, 1080, 25
GAP_BEFORE, GAP_AFTER = 0.7, 0.9   # silence around each narrated segment (seconds)
RATE = "-6%"
VOICE = "en-US-AndrewNeural"       # the ministry's chosen voice for all videos
THEME = {t["name"]: t for t in THEMES}
SR = 48000


# ---------------------------------------------------------------- audio pieces

def wav_len(p: Path) -> float:
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def _voice(text: str, mp3: Path, tries: int) -> list[dict]:
    base = int(RATE.rstrip("%"))
    rates = [base, base + 1, base - 1, base, base + 1, base - 1]
    for attempt in range(tries):
        try:
            words = asyncio.run(asyncio.wait_for(_tts(text, VOICE, f"{rates[attempt % 6]:+d}%", mp3), 120))
            if words and mp3.stat().st_size > 2_000:
                return words
        except Exception as e:  # NoAudioReceived, network hiccups (the service is flaky in bursts)
            if attempt == tries - 1:
                raise
            print(f"  voice attempt {attempt + 1} failed ({e.__class__.__name__}); retrying")
        time.sleep(min(60, 6 * 2 ** attempt))
    raise RuntimeError("no audio from the voice service")


def tts(text: str, mp3: Path) -> tuple[Path, list[dict]]:
    """Narrate one segment (cached by text). Returns the audio file and word timings in it.
    If the whole segment keeps failing, it is voiced sentence by sentence and stitched."""
    meta = mp3.with_suffix(".json")
    key = hashlib.sha1(f"{VOICE}|{RATE}|{text}".encode()).hexdigest()
    if meta.exists():
        m = json.loads(meta.read_text())
        if m.get("key") == key and (mp3.parent / m.get("audio", mp3.name)).exists():
            return mp3.parent / m.get("audio", mp3.name), m["words"]
    try:
        words, audio = _voice(text, mp3, 3), mp3
    except Exception:
        print("  voicing this segment sentence by sentence")
        parts, cur = [], ""
        for sent in re.split(r"(?<=[.!?])\s+", text):
            cur = f"{cur} {sent}".strip()
            if len(cur.split()) >= 25:
                parts.append(cur)
                cur = ""
        if cur:
            parts.append(cur)
        wavs, words, t = [], [], 0.0
        for k, part in enumerate(parts):
            pm = mp3.with_name(f"{mp3.stem}_{k}.mp3")
            ws = _voice(part, pm, 6)
            pw = to_wav(["-i", str(pm)], pm.with_suffix(".wav"), f"aresample={SR}")
            words += [{**w, "t": w["t"] + t} for w in ws]
            t += wav_len(pw)
            wavs.append(pw)
        audio = mp3.with_name(f"{mp3.stem}_joined.wav")
        lst = mp3.with_name(f"{mp3.stem}_parts.txt")
        lst.write_text("".join(f"file '{w.name}'\n" for w in wavs))
        run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst.name, "-c", "copy", audio.name], cwd=mp3.parent)
        for w in wavs:
            w.unlink()
    meta.write_text(json.dumps({"key": key, "audio": audio.name, "words": words}))
    return audio, words


def to_wav(args: list[str], out: Path, filt: str) -> Path:
    run([FFMPEG, "-y", "-loglevel", "error", *args, "-af", f"{filt},aresample={SR},aformat=sample_fmts=s16:channel_layouts=stereo",
         "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out)])
    return out


def speech_wav(mp3: Path, out: Path) -> Path:
    return to_wav(["-i", str(mp3)], out,
                  f"aresample={SR},loudnorm=I=-16:TP=-1.5:LRA=11,aresample={SR},"
                  f"adelay={int(GAP_BEFORE * 1000)}:all=1,apad=pad_dur={GAP_AFTER}")


def excerpt_wav(song: str, start: float, secs: float, out: Path) -> Path:
    return to_wav(["-ss", f"{start:.2f}", "-t", f"{secs:.2f}", "-i", song], out,
                  f"aresample={SR},loudnorm=I=-16:TP=-1.5:LRA=9,aresample={SR},"
                  f"afade=t=in:d=1.2,afade=t=out:st={secs - 2.5:.2f}:d=2.5")


def song_wav(song: str, out: Path) -> Path:
    return to_wav(["-i", song], out, f"aresample={SR},loudnorm=I=-15:TP=-1.0:LRA=11,aresample={SR},afade=t=in:d=1.5")


# ---------------------------------------------------------------- cards

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Dancing+Script:wght@700&family=Inter:wght@500;700;800;900&display=block');
*{box-sizing:border-box;margin:0} body{background:#000;width:%dpx}
.c{position:relative;overflow:hidden;font-family:Inter,sans-serif}
.ring{position:absolute;border-radius:50%%;border:34px solid}
.in{position:absolute;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center}
.kick{font-weight:800;letter-spacing:.22em;text-transform:uppercase}
.big{font-weight:900;letter-spacing:-.02em;line-height:1.04}
.q{font-weight:700;line-height:1.3}
.ref{font-family:'Dancing Script',cursive}
.brand{position:absolute;left:0;right:0;display:flex;justify-content:center;align-items:center;gap:16px}
.brand svg{width:100%%;height:100%%}
.brand span{font-family:'Dancing Script',cursive}
.logo svg{width:100%%;height:100%%}
"""


def card_html(kind: str, d: dict, th: dict, w: int = W, h: int = H) -> str:
    """kind: title | section | scripture | song | end | thumb"""
    e = html.escape
    s = w / 1920
    rings = "".join(
        f'<div class="ring" style="border-color:{th["swirl"]};left:{x*s}px;top:{y*s}px;width:{r*s}px;height:{r*s}px;opacity:{o}"></div>'
        for x, y, r, o in [(-260, -220, 760, .30), (1460, -160, 640, .22), (-200, 700, 560, .18), (1500, 640, 600, .25)])
    brand = (f'<div class="brand" style="bottom:{44*s}px"><div style="width:{64*s}px;height:{64*s}px">{LOGO}</div>'
             f'<span style="font-size:{50*s}px">Jesus Worldwide</span></div>')
    box = f'left:{150*s}px;right:{150*s}px;top:{90*s}px;bottom:{230*s}px;gap:{30*s}px'
    kick = lambda t, size=34: f'<div class="kick" style="font-size:{size*s}px;color:{th["accent"]}">{e(t)}</div>'
    if kind in ("title", "thumb"):
        t = d["title"]
        size = (170 if len(t) < 18 else 140 if len(t) < 30 else 112) * (1.12 if kind == "thumb" else 1)
        body = (f'<div class="logo" style="width:{150*s}px;height:{150*s}px">{LOGO}</div>{kick(d["kicker"], 40)}'
                f'<div class="big" style="font-size:{size*s}px">{e(t)}</div>'
                + (f'<div class="kick" style="font-size:{30*s}px;opacity:.85">{e(d["sub"])}</div>' if d.get("sub") else ""))
        brand = "" if kind == "title" else brand
    elif kind == "section":
        t = d["title"]
        size = 128 if len(t) < 22 else 104 if len(t) < 40 else 84
        body = (kick(d["kicker"]) + f'<div class="big" style="font-size:{size*s}px">{e(t)}</div>'
                + (f'<div class="kick" style="font-size:{28*s}px;opacity:.8">{e(d["sub"])}</div>' if d.get("sub") else ""))
    elif kind in ("scripture", "song"):
        q = d["text"]
        size = 72 if len(q) < 110 else 60 if len(q) < 200 else 50 if len(q) < 320 else 42
        body = ((kick(d["kicker"]) if d.get("kicker") else "")
                + (f'<div class="big" style="font-size:{110*s}px">{e(d["title"])}</div>' if kind == "song" else "")
                + f'<div class="q" style="font-size:{(44 if kind == "song" else size)*s}px">“{e(q)}”</div>'
                f'<div class="ref" style="font-size:{(54 if kind == "song" else 70)*s}px;color:{th["accent"]}">{e(d["ref"])}</div>')
    else:  # end
        body = (f'<div class="logo" style="width:{170*s}px;height:{170*s}px">{LOGO}</div>'
                f'<div class="big" style="font-size:{96*s}px">Subscribe</div>'
                f'<div class="q" style="font-size:{46*s}px">{e(d.get("next", "New videos every week"))}</div>'
                f'<div class="kick" style="font-size:{34*s}px;color:{th["accent"]}">@JesusIsWorldwide</div>')
        brand = ""
    return (f'<section class="c" style="width:{w}px;height:{h}px;background:{th["bg"]};color:{th["ink"]}">{rings}'
            f'<div class="in" style="{box}">{body}</div>{brand}</section>')


def render_cards(cards: list[str], out: Path, name: str, w: int = W, h: int = H) -> list[Path]:
    """Screenshot cards in batches (one tall page per batch, then cropped)."""
    paths = []
    for b in range(0, len(cards), 8):
        batch = cards[b:b + 8]
        page = out / f"_{name}{b}.html"
        page.write_text(f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS % w}</style></head><body>"
                        + "".join(batch) + "</body></html>")
        sheet = out / f"_{name}{b}.png"
        chrome_shot(["--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={out / '.chrome'}",
                     "--force-device-scale-factor=1", f"--window-size={w},{h * len(batch)}", "--virtual-time-budget=8000",
                     page.as_uri()], sheet)
        for i in range(len(batch)):
            p = out / f"{name}{b + i:03d}.png"
            run([FFMPEG, "-y", "-loglevel", "error", "-i", str(sheet), "-vf", f"crop={w}:{h}:0:{i * h}", str(p)])
            paths.append(p)
        sheet.unlink(missing_ok=True)
        page.unlink(missing_ok=True)
    return paths


# ---------------------------------------------------------------- captions

def punctuate(words: list[dict], text: str) -> list[dict]:
    """The voice service returns bare words; put the script's punctuation back for captions."""
    norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    toks = text.split()
    j, out = 0, []
    for wd in words:
        w = dict(wd)
        for k in range(j, min(j + 4, len(toks))):
            if norm(toks[k]) and norm(toks[k]).startswith(norm(wd["w"])[:4]):
                w["w"] = toks[k].strip("*_")
                j = k + 1
                break
        out.append(w)
    return out


def caption_lines(words: list[dict], offset: float, hide: list[tuple[float, float]]) -> list[str]:
    chunks, cur = [], []
    for wd in words:
        cur.append(wd)
        n = sum(len(x["w"]) + 1 for x in cur)
        if n > 38 or re.search(r"[.,;:!?]$", wd["w"]) and n > 12:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    lines = []
    for c in chunks:
        a = c[0]["t"] + offset
        b = c[-1]["t"] + c[-1]["d"] + offset + 0.1
        if any(a < he and b > hs for hs, he in hide):
            continue
        text = " ".join(x["w"] for x in c).replace("{", "(").replace("}", ")")
        lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Cap,,0,0,0,,{text}")
    return lines


def write_ass(lines: list[str], out: Path) -> Path:
    ass = out / "captions.ass"
    ass.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Arial,50,&H00FFFFFF,&H00FFFFFF,&H64000000,&H64000000,1,0,0,0,100,100,0,0,3,14,0,2,200,200,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(lines) + "\n")
    return ass


def mmss(t: float) -> str:
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def chapters(marks: list[tuple[float, str]], total: float) -> str:
    """YouTube rules: first at 0:00, each at least 10 s; merge short ones into the previous."""
    keep: list[tuple[float, str]] = []
    for t, name in marks:
        if not keep:
            keep.append((0.0, name))
        elif t - keep[-1][0] >= 10:
            keep.append((t, name))
    if keep and total - keep[-1][0] < 10:
        keep.pop()
    return "\n".join(f"{mmss(t)} {n}" for t, n in keep)


# ---------------------------------------------------------------- main

def main(spec_path: str) -> None:
    spec_file = Path(spec_path).resolve()
    spec, out = json.loads(spec_file.read_text()), spec_file.parent
    th = THEME[spec.get("theme", "night")]
    (out / "voice").mkdir(exist_ok=True)
    pool = [str(p) for p in song_pool()]
    music = [m for m in spec.get("music", []) if Path(m).exists()] or pool
    kicker = spec.get("kicker", "Jesus Worldwide")

    pieces: list[Path] = []          # audio wavs, in order
    cards: list[str] = []            # card html, in order
    slides: list[tuple[int, float, float]] = []   # (card index, start, end)
    marks: list[tuple[float, str]] = []
    cap_lines: list[str] = []
    speech_spans: list[tuple[float, float]] = []
    t = 0.0

    def add_card(html_: str) -> int:
        cards.append(html_)
        return len(cards) - 1

    for i, seg in enumerate(spec["segments"]):
        start = t
        marks.append((start, seg["title"]))
        if seg.get("music"):
            song = music[(spec.get("music_offset", 0) + (0 if seg["music"] == "intro" else 1)) % len(music)]
            secs = float(seg.get("seconds", 10 if seg["music"] == "intro" else 22))
            length = wav_len(Path(song)) if song.endswith(".wav") else 180
            at = length * (0.18 if seg["music"] == "intro" else 0.55)
            pieces.append(excerpt_wav(song, at, secs, out / "voice" / f"p{i:02d}.wav"))
            t += secs
            c = add_card(card_html("title", {"title": spec["title"], "kicker": kicker, "sub": spec.get("passage", "")}, th)
                         if seg["music"] == "intro" else card_html("end", {"next": spec.get("next", "")}, th))
            slides.append((c, start, t))
            continue
        if seg.get("song"):
            sg = seg["song"]
            pieces.append(song_wav(sg["file"], out / "voice" / f"p{i:02d}.wav"))
            t += wav_len(pieces[-1])
            c = add_card(card_html("song", {"title": sg["title"], "text": sg["verse"], "ref": sg["ref"],
                                            "kicker": kicker}, THEME[sg.get("theme", spec.get("theme", "night"))]))
            slides.append((c, start, t))
            continue
        audio, words = tts(seg["text"], out / "voice" / f"s{i:02d}.mp3")
        pieces.append(speech_wav(audio, out / "voice" / f"p{i:02d}.wav"))
        seg_len = wav_len(pieces[-1])
        t += seg_len
        off = start + GAP_BEFORE
        speech_spans.append((start, t))
        # scripture cards shown while they are read
        spans = []
        for cd in seg.get("cards", []):
            sp = find_span(words, cd["text"])
            if sp:
                a, b = sp[0] + off - 0.3, max(sp[1] + off + 1.2, sp[0] + off + 4.0)
                spans.append((a, min(b, t), cd))
        spans.sort(key=lambda x: x[0])
        sec = add_card(card_html("section", {"title": seg["title"], "kicker": kicker, "sub": seg.get("sub", "")}, th))
        cur = start
        for a, b, cd in spans:
            if a < cur + 0.5:
                a = cur
            if a > cur:
                slides.append((sec, cur, a))
            c = add_card(card_html("scripture", {"text": cd["text"], "ref": cd["ref"]}, th))
            slides.append((c, a, b))
            cur = b
        if cur < t:
            slides.append((sec, cur, t))
        cap_lines += caption_lines(punctuate(words, seg["text"]), off, [(a, b) for a, b, _ in spans])
    total = t

    # ---- visuals
    pngs = render_cards(cards, out, "cards")
    concat = out / "slides.txt"
    lines = []
    for idx, a, b in slides:
        if b - a < 0.05:
            continue
        lines += [f"file '{pngs[idx].name}'", f"duration {b - a:.3f}"]
    lines.append(f"file '{pngs[slides[-1][0]].name}'")
    concat.write_text("\n".join(lines) + "\n")
    ass = write_ass(cap_lines, out)
    thumb = render_cards([card_html("thumb", {"title": spec.get("thumb_title", spec["title"]),
                                             "kicker": spec.get("thumb_kicker", kicker)}, th, 1280, 720)],
                         out, "thumb", 1280, 720)[0]
    thumb.replace(out / "thumbnail.png")

    # ---- audio: program (narration + music) and an optional bed under the narration
    plist = out / "voice" / "program.txt"
    plist.write_text("".join(f"file '{p.name}'\n" for p in pieces))
    program = out / "voice" / "program.wav"
    run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", plist.name, "-c", "copy", program.name],
        cwd=out / "voice")
    inputs = ["-f", "concat", "-safe", "0", "-i", concat.name, "-i", str(program)]
    when = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in speech_spans) or "0"
    bed = spec.get("bed")
    if bed == "song" and pool:
        song = music[0]  # the same song as the intro and outro (named in the description)
        inputs += ["-stream_loop", "-1", "-i", song]
        afilt = (f"[2:a]aresample={SR},aformat=channel_layouts=stereo,pan=stereo|c0=0.5*c0-0.5*c1|c1=0.5*c0-0.5*c1,"
                 f"highpass=f=120,lowpass=f=3000,loudnorm=I=-36:TP=-9:LRA=7,aresample={SR},"
                 f"volume=0:enable='not({when})',atrim=duration={total:.3f}[bed0];"
                 f"[1:a]asplit=2[prog][key];[bed0][key]sidechaincompress=threshold=0.03:ratio=4:attack=60:release=700[bed];"
                 f"[prog][bed]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.0[aout]")
    elif bed == "pad":
        f1, f2, f3 = CHORDS[spec.get("music_offset", 0) % len(CHORDS)]
        inputs += ["-f", "lavfi", "-i", f"aevalsrc='0.04*sin(2*PI*{f1}*t)+0.03*sin(2*PI*{f2}*t)+0.03*sin(2*PI*{f3}*t)':s={SR}:d={total:.2f}"]
        afilt = (f"[2:a]tremolo=f=0.2:d=0.3,lowpass=f=1600,aecho=0.8:0.7:60|120:0.25|0.18,volume=0.35,"
                 f"aformat=channel_layouts=stereo,volume=0:enable='not({when})'[bed];"
                 f"[1:a][bed]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.0[aout]")
    else:
        afilt = "[1:a]loudnorm=I=-14:TP=-1.0[aout]"
    video = out / spec.get("output", "video.mp4")
    run([FFMPEG, "-y", "-loglevel", "error", *inputs, "-filter_complex",
         f"[0:v]fps={FPS},scale={W}:{H},format=yuv420p,subtitles={ass.name}[vout];{afilt}",
         "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
         "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", str(FPS * 4),
         "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", "-movflags", "+faststart",
         "-t", f"{total:.3f}", video.name], cwd=out)

    desc = spec["youtube"]["description"]
    if "{CHAPTERS}" in desc:
        spec["youtube"]["description"] = desc.replace("{CHAPTERS}", chapters(marks, total))
    spec["duration"] = round(total, 1)
    spec_file.write_text(json.dumps(spec, indent=2, ensure_ascii=False))
    for p in {*out.glob("card*.png"), *(out / "voice").glob("p*.wav"), *(out / "voice").glob("program.*")}:
        p.unlink(missing_ok=True)  # a 12-minute program.wav is ~140 MB; the narration mp3s stay as a cache
    print(f"{out.name}  {mmss(total)}  segments={len(spec['segments'])}  -> {video.name} + thumbnail.png")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        main(p)
