"""Build the JavaScript pasted into youtube.com/@JesusIsWorldwide/posts to schedule community posts.

    cd studio && .venv/bin/python community-tools/build_page_scripts.py OUTDIR ../content/community/2027-07-posts.json ...

Writes, for posts not yet marked "scheduled":
  OUTDIR/setup.js  - run once per page load: embeds fonts, logo and CSS, defines window.__drawAll
  OUTDIR/cards.js  - draws every image / image-poll card into window.__files (File objects)
  OUTDIR/posts.js  - loads the post data into window.__Q
Then paste community-tools/helpers.js and call `await __post('2027-07-01')` once per post
(video posts: `await __vprep(d)`, pick the video in the picker by hand, then `await __vgo(d)`).
Navigating the tab wipes everything, so stay on the page.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import render_cards as rc  # noqa: E402
from make_short import LOGO  # noqa: E402

CSS = ("*{box-sizing:border-box;margin:0}"
       ".c{width:1080px;height:1080px;position:relative;overflow:hidden;font-family:Inter,sans-serif}"
       ".ring{position:absolute;border-radius:50%;border:30px solid rgba(255,255,255,.55)}"
       ".inner{position:absolute;left:90px;right:90px;top:90px;bottom:200px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;gap:28px}"
       ".label{font-size:30px;font-weight:800;letter-spacing:.2em;text-transform:uppercase;opacity:.85}"
       ".quote{font-weight:800;line-height:1.25}"
       ".ref{font-family:'Dancing Script',cursive;font-size:60px}"
       ".title{font-size:120px;font-weight:900;letter-spacing:-.02em;line-height:1}"
       ".sub{font-size:36px;font-weight:800;letter-spacing:.18em;text-transform:uppercase;opacity:.8}"
       ".brand{position:absolute;left:0;right:0;bottom:56px;display:flex;justify-content:center;align-items:center;gap:14px}"
       ".brand .logo{width:70px;height:70px} .brand svg{width:100%;height:100%}"
       ".brand span{font-family:'Dancing Script',cursive;font-size:52px}")

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
cards, Q = {}, {}
for f in sys.argv[2:]:
    for p in json.load(open(f))["posts"]:
        if p.get("status") == "scheduled":
            continue
        q = {k: v for k, v in p.items() if k not in ("status", "image", "date")}
        if p["type"] == "image":
            cards[p["date"]] = rc.card(p["image"])
        elif p["type"] == "image_poll":
            for i, o in enumerate(p["options"], 1):
                cards[f'{p["date"]}-opt{i}'] = rc.card(o["image"])
            q["options"] = [{"label": o["label"]} for o in p["options"]]
        Q[p["date"]] = q

compact = {}
rings = brand = ""
for k, h in cards.items():
    st = re.search(r'<section class="c" style="([^"]+)"', h).group(1)
    inner = re.search(r'(<div class="inner">.*?</div>)<div class="brand">', h, re.S).group(1)
    compact[k] = [st, inner]
    rings = re.search(r'style="[^"]+">((?:<div class="ring"[^>]*></div>)+)', h).group(1)
    brand = re.search(r'(<div class="brand">.*</div>)</section>', h, re.S).group(1).replace(LOGO, "@@LOGO@@")

setup = ("(async()=>{const LOGO=" + json.dumps(LOGO) + ";const CSS=" + json.dumps(CSS) + ";const RINGS=" + json.dumps(rings)
         + ";const BRAND=" + json.dumps(brand) + ";"
         "const fcss=await (await fetch('https://fonts.googleapis.com/css2?family=Dancing+Script:wght@700&family=Inter:wght@600;800;900&display=block')).text();"
         "const blocks=fcss.split('@font-face').filter(b=>b.includes('U+0000-00FF'));let ff='';"
         "for(const b of blocks){const u=b.match(/url\\((https:[^)]+)\\)/)[1];const buf=await (await fetch(u)).blob();"
         "const du=await new Promise(r=>{const fr=new FileReader();fr.onload=()=>r(fr.result);fr.readAsDataURL(buf)});ff+='@font-face'+b.replace(u,du);}"
         "window.__files=window.__files||{};"
         "window.__drawAll=async C=>{const out=[];for(const [n,[st,inner]] of Object.entries(C)){const h='<section class=\"c\" style=\"'+st+'\">'+RINGS+inner+BRAND.replace('@@LOGO@@',LOGO)+'</section>';"
         "const x='<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1080\" height=\"1080\"><foreignObject width=\"1080\" height=\"1080\"><div xmlns=\"http://www.w3.org/1999/xhtml\"><style>'+ff+CSS+'</style>'+h+'</div></foreignObject></svg>';"
         "const img=new Image();img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(x);await img.decode();await new Promise(r=>setTimeout(r,300));"
         "const c=document.createElement('canvas');c.width=c.height=1080;c.getContext('2d').drawImage(img,0,0);"
         "const bl=await new Promise(r=>c.toBlob(r,'image/png'));window.__files[n]=new File([bl],n+'.png',{type:'image/png'});out.push(n+':'+bl.size);}return out.join(' ')};"
         "return 'setup ok fonts:'+blocks.length})()")
(out / "setup.js").write_text(setup)
(out / "cards.js").write_text("__drawAll(" + json.dumps(compact, ensure_ascii=False) + ")")
(out / "posts.js").write_text("Object.assign(window.__Q=window.__Q||{}," + json.dumps(Q, ensure_ascii=False) + ");Object.keys(__Q).length")
print(f"{len(Q)} posts, {len(compact)} cards -> {out}")
