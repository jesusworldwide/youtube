"""Render a vertical song-clip Short (1080x1920) from one of our released songs.

    .venv/bin/python make_song_short.py ../production/shorts/<slug>/spec.json

Spec: {"kind": "song-short", "song": {"file", "title", "theme"}, "start": seconds, "seconds": 40,
       "hook", "verse", "ref", "youtube": {...}}
Artwork with the hook, the verse and a live waveform in brand colours; ends on "Full song on our channel".
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

from make_short import FFMPEG, LOGO, THEMES, chrome_shot, run

W, H, FPS = 1080, 1920, 30
THEME = {t["name"]: t for t in THEMES}


def card(spec: dict, th: dict) -> str:
    e = html.escape
    v = spec["verse"]
    vs = 58 if len(v) < 90 else 50 if len(v) < 150 else 42
    hs = 108 if len(spec["hook"]) < 22 else 88 if len(spec["hook"]) < 40 else 72
    rings = "".join(f'<div class="ring" style="left:{x}px;top:{y}px;width:{r}px;height:{r}px;opacity:{o};border-color:{th["swirl"]}"></div>'
                    for x, y, r, o in [(-220, -160, 620, .35), (760, 120, 520, .25), (-180, 1480, 560, .22), (820, 1500, 480, .3)])
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>
@import url('https://fonts.googleapis.com/css2?family=Dancing+Script:wght@700&family=Inter:wght@600;800;900&display=block');
*{{box-sizing:border-box;margin:0}} body{{width:{W}px}}
.s{{width:{W}px;height:{H}px;position:relative;overflow:hidden;background:{th['bg']};color:{th['ink']};font-family:Inter,sans-serif}}
.ring{{position:absolute;border-radius:50%;border:34px solid}}
.in{{position:absolute;left:90px;right:90px;top:200px;height:1150px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;gap:40px}}
.logo{{width:230px;height:230px}} .logo svg{{width:100%;height:100%}}
.kick{{font-size:36px;font-weight:800;letter-spacing:.2em;text-transform:uppercase;color:{th['accent']}}}
.hook{{font-size:{hs}px;font-weight:900;line-height:1.03;letter-spacing:-.02em}}
.q{{font-size:{vs}px;font-weight:700;line-height:1.3}}
.ref{{font-family:'Dancing Script',cursive;font-size:64px;color:{th['accent']}}}
.foot{{position:absolute;left:0;right:0;bottom:120px;text-align:center}}
.foot b{{display:block;font-size:46px;font-weight:800}} .foot span{{font-family:'Dancing Script',cursive;font-size:84px}}
</style></head><body><section class="s">{rings}<div class="in">
<div class="logo">{LOGO}</div><div class="kick">{e(spec['song']['title'])} · Jesus Worldwide</div>
<div class="hook">{e(spec['hook'])}</div><div class="q">“{e(v)}”</div><div class="ref">{e(spec['ref'])}</div></div>
<div class="foot"><b>Full song on our channel 🎶</b><span>@JesusIsWorldwide</span></div></section></body></html>"""


def main(spec_path: str) -> None:
    spec_file = Path(spec_path).resolve()
    spec, out = json.loads(spec_file.read_text()), spec_file.parent
    th = THEME[spec["song"].get("theme", "night")]
    page = out / "card.html"
    page.write_text(card(spec, th))
    png = out / "card.png"
    chrome_shot(["--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={out / '.chrome'}",
                 "--force-device-scale-factor=1", f"--window-size={W},{H}", "--virtual-time-budget=7000", page.as_uri()], png)
    secs = float(spec.get("seconds", 40))
    video = out / spec.get("output", "video.mp4")
    filt = (f"[1:a]aresample=48000,afade=t=in:d=0.6,afade=t=out:st={secs - 2.5:.2f}:d=2.5,"
            f"loudnorm=I=-14:TP=-1.0:LRA=9,aresample=48000,asplit=2[aout][aw];"
            f"[aw]showwaves=s=900x170:mode=cline:rate={FPS}:colors=0xFFD60A|0xF7871F:scale=sqrt,format=rgba,"
            f"colorchannelmixer=aa=0.85[wave];"
            f"[0:v]scale={W}:{H},zoompan=z='min(1.0+0.0004*on,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(secs * FPS)}:s={W}x{H}:fps={FPS},"
            f"format=yuv420p[bg];[bg][wave]overlay=(W-w)/2:1390:shortest=1[vout]")
    run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", png.name,
         "-ss", f"{spec['start']:.2f}", "-t", f"{secs:.2f}", "-i", spec["song"]["file"],
         "-filter_complex", filt, "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "medium", "-crf", "22",
         "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", "-t", f"{secs:.2f}", video.name], cwd=out)
    print(f"{out.name}  {secs:.0f}s  {spec['song']['title']}  -> {video.name}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        main(p)
