#!/usr/bin/env python3
"""demoreel: one tool, from video.json to a 60 s film.

  hv.py doctor                      check ffmpeg, node and python before starting
  hv.py init <dir> --name "Project" --team "Ann, Bo" --line "What it does"
  hv.py storyboard <dir>            low-fi hand-drawn storyboard.html from video.json
  hv.py record <dir> --name demo1 --seconds 12 [--app Safari] [--region x,y,w,h]   any app or the whole screen
  hv.py webrec <dir> --name demo1 --url URL --steps rec/demo1.steps.json   headless, no extension
  hv.py frames <video> [--step 1]   contact sheet to find the clean window and crop
  hv.py clip <dir> --src rec/demo1.mov --name demo1 --ss 3 --to 9 [--crop w:h:x:y] [--speed 1]
  hv.py build <dir> [--only id] [--draft] [--no-music]
  hv.py sheet <dir>                 contact sheet of the latest cut
  hv.py music                       list the royalty-free library and the score styles
  hv.py music <dir> --track NAME    fetch a library track and set it; --score STYLE generates one with ElevenLabs
  hv.py brand                       re-render assets/intro.mp4 and outro.mp4

Cutting is plain ffmpeg. HyperFrames renders only the graphic beats
(titles, clips in a panel with captions, team card, intro, outro).
"""
import argparse, hashlib, html, json, math, os, re, shutil, subprocess, sys, textwrap, time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
ASSETS = os.path.join(SKILL, "assets")
HF = "hyperframes@0.9.7"
W, H, FPS = 1920, 1080, 60
INTRO_D, OUTRO_D = 3.0, 5.0
G0, G1 = "#37E1FB", "#ACC893"
WARNED = set()
NPX = shutil.which("npx") or "npx"
NPM = shutil.which("npm") or "npm"


def run(cmd, **kw):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **kw)
    if r.returncode != 0:
        sys.exit("FAILED: %s\n%s" % (" ".join(map(str, cmd)), r.stdout[-3000:]))
    return r.stdout


def probe(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height:format=duration", "-of", "json", path])
    j = json.loads(out)
    s = j["streams"][0]
    return float(j["format"]["duration"]), int(s["width"]), int(s["height"])


def load(d):
    p = os.path.join(d, "video.json")
    if not os.path.exists(p):
        sys.exit("No video.json in %s. Run: hv.py init %s" % (d, d))
    return json.load(open(p, encoding="utf8"))


def resolve_music(d, v):
    m = v.get("music") or ""
    if not m:
        return None
    return m if os.path.isabs(m) else os.path.join(d, m)


def esc(s):
    return html.escape(str(s), quote=False)


def plain_name(s):
    """True for a name that stays a single file or folder inside the folder it is joined to."""
    return isinstance(s, str) and s not in ("", ".", "..") and not any(c in s for c in "/\\:\0")


def inside(root, p):
    """True when p resolves to a path strictly inside root."""
    root, p = os.path.realpath(root), os.path.realpath(p)
    try:
        return p != root and os.path.commonpath([root, p]) == root
    except ValueError:
        return False


def cmd_doctor(a):
    ok = True
    hint = {"darwin": "brew install %s", "win32": "winget install %s"}.get(sys.platform, "sudo apt install %s")
    print("python   %s  %s" % ("ok     " if sys.version_info >= (3, 8) else "TOO OLD", sys.version.split()[0]))
    ok &= sys.version_info >= (3, 8)
    for tool, pkg in (("ffmpeg", "ffmpeg"), ("ffprobe", "ffmpeg"), ("node", "nodejs" if sys.platform.startswith("linux") else "node"), ("npx", "npm" if sys.platform.startswith("linux") else "node")):
        path = shutil.which(tool)
        print("%-8s %s  %s" % (tool, "ok     " if path else "MISSING", path or hint % pkg))
        ok &= bool(path)
    if shutil.which("ffmpeg"):
        enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout
        has = "libx264" in enc
        print("libx264  %s" % ("ok" if has else "MISSING  this ffmpeg build has no H.264 encoder; install a full build"))
        ok &= has
    if shutil.which("node"):
        v = subprocess.run(["node", "--version"], stdout=subprocess.PIPE, text=True).stdout.strip()
        good = int(v.lstrip("v").split(".")[0] or 0) >= 18
        print("node     %s  %s" % ("ok     " if good else "TOO OLD", v + ("" if good else " (need 18 or newer)")))
        ok &= good
    print("\nReady." if ok else "\nFix the lines above, then run doctor again.")
    print("The first recording or build downloads about 500 MB (HyperFrames and its headless browser).")
    if not ok:
        sys.exit(1)


def cmd_init(a):
    os.makedirs(a.dir, exist_ok=True)
    p = os.path.join(a.dir, "video.json")
    if os.path.exists(p) and not a.force:
        sys.exit("video.json already exists (use --force to overwrite)")
    team = [t.strip() for t in (a.team or "").split(",") if t.strip()]
    v = {
        "project": a.name, "team": team, "one_liner": a.line or "",
        "event": a.event or "", "music": "", "music_start": "auto",
        "beats": [
            {"id": "hook", "kind": "title", "dur": 4, "text": "REPLACE: the hook, a *feeling* or question"},
            {"id": "problem", "kind": "title", "dur": 5, "eyebrow": "The problem",
             "text": "REPLACE: one concrete *pain* today"},
            {"id": "name", "kind": "title", "dur": 3, "eyebrow": "Meet", "text": "*%s*" % a.name,
             "sub": a.line or ""},
            {"id": "demo1", "kind": "clip", "src": "clips/demo1.mp4", "dur": 6, "caption": "REPLACE: what clip 1 shows",
             "sketch": "what the recording shows"},
            {"id": "demo2", "kind": "clip", "src": "clips/demo2.mp4", "dur": 6, "caption": "REPLACE: what clip 2 shows",
             "sketch": "what the recording shows"},
            {"id": "demo3", "kind": "clip", "src": "clips/demo3.mp4", "dur": 6, "caption": "REPLACE: what clip 3 shows",
             "sketch": "what the recording shows"},
            {"id": "result", "kind": "title", "dur": 5, "eyebrow": "The result",
             "text": "REPLACE: what *changed*"},
            {"id": "team", "kind": "team", "dur": 5},
        ],
    }
    json.dump(v, open(p, "w", encoding="utf8"), indent=2, ensure_ascii=False)
    for s in ("rec", "clips", "out"):
        os.makedirs(os.path.join(a.dir, s), exist_ok=True)
    print("Wrote", p, "- rewrite the beats for this project, then: hv.py storyboard", a.dir)


def beat_dur(d, b):
    if b["kind"] == "clip":
        p = os.path.join(d, b["src"])
        if not os.path.exists(p):
            return float(b.get("dur") or 6.0)
        own = round(probe(p)[0] - 0.05, 2)
        if b.get("dur") and float(b["dur"]) > own:
            if b["id"] not in WARNED:
                WARNED.add(b["id"])
                print("  note: beat %s asks for %s s but its clip is %.2f s; using the clip length" % (b["id"], b["dur"], own))
            return own
        return float(b.get("dur") or own)
    return float(b.get("dur") or 4.0)


def timeline(d, v):
    t = INTRO_D
    rows = [("intro", 0.0, INTRO_D)]
    for b in v["beats"]:
        du = beat_dur(d, b)
        rows.append((b["id"], t, du)); t += du
    rows.append(("outro", t, OUTRO_D))
    return rows, t + OUTRO_D


def mmss(t):
    return "%d:%04.1f" % (int(t // 60), t % 60)


BASE_CSS = '''
@font-face{font-family:"Onest";font-weight:100 900;src:url("assets/fonts/onest-var.woff2") format("woff2")}
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1920px;height:1080px;overflow:hidden;background:#0A0B0B}
#root{position:relative;width:1920px;height:1080px;font-family:"Onest",sans-serif;color:#fff;-webkit-font-smoothing:antialiased;background:#0A0B0B;overflow:hidden}
.full{position:absolute;left:0;top:0;width:1920px;height:1080px}
.glow{position:absolute;width:1500px;height:1500px;border-radius:50%}
#ga{right:-620px;top:-760px;background:radial-gradient(closest-side,rgba(172,200,147,.30),rgba(172,200,147,0))}
#gb{left:-700px;bottom:-820px;background:radial-gradient(closest-side,rgba(55,225,251,.24),rgba(55,225,251,0))}
.g{background:linear-gradient(100deg,#37E1FB,#ACC893);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent}
/* gradient text is painted only inside the line box: pad it so descenders (g, p, y) are not cut */
.g,.eb span,.kick span{padding:.14em 0 .24em;margin:-.14em 0 -.24em}
.ti,.sub,.cap,.names{text-wrap:balance}
.w{display:inline-block;white-space:pre;opacity:0}
.stack{position:absolute;left:0;top:0;width:1920px;height:1080px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:38px;padding-bottom:20px}
.eb{text-align:center;font-size:30px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;opacity:0}
.eb span{background:linear-gradient(100deg,#37E1FB,#ACC893);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.ti{width:1560px;text-align:center;font-weight:500;letter-spacing:-.025em;line-height:1.08}
.sub{width:1400px;text-align:center;font-size:46px;font-weight:400;line-height:1.25;opacity:0}
.cap{position:absolute;left:160px;width:1600px;text-align:center;font-size:56px;font-weight:500;letter-spacing:-.01em;opacity:0}
.kick{position:absolute;left:0;width:1920px;text-align:center;font-size:28px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;opacity:0}
.panel{position:absolute;border-radius:26px;overflow:hidden;box-shadow:0 50px 140px rgba(0,0,0,.6),0 0 0 1px rgba(255,255,255,.10);object-fit:cover;background:#111}
.np{position:absolute;left:110px;bottom:104px;opacity:0;text-shadow:0 2px 24px rgba(0,0,0,.5)}
.npl{position:absolute;left:160px;width:1600px;text-align:center;font-size:34px;font-weight:500;opacity:0}
.np .n{font-size:46px;font-weight:600;letter-spacing:-.01em}.np .r{font-size:30px;font-weight:400;margin-top:6px}
.names{width:1600px;text-align:center;font-size:48px;font-weight:500;line-height:1.5}
.names span{display:inline-block;margin:0 26px;opacity:0}
'''

TL_HEAD = '''window.__timelines = window.__timelines || {};
var tl = gsap.timeline({ paused: true });
var O = 'expo.out', IO = 'expo.inOut';
function rise(sel, at, each) { tl.fromTo(sel, { opacity: 0, y: 34 }, { opacity: 1, y: 0, duration: 0.7, ease: O, stagger: each || 0.07 }, at); }
function show(sel, at) { tl.fromTo(sel, { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.6, ease: O }, at); }
'''


def words(text):
    out = []
    for i, part in enumerate(re.split(r"\*(.+?)\*", text)):
        for w in re.findall(r"\s*\S+\s*", part):
            cls = "w g" if i % 2 else "w"
            out.append('<span class="%s">%s</span>' % (cls, esc(w)))
    return "".join(out)


def title_size(text):
    n = len(re.sub(r"\*", "", text))
    return 176 if n <= 16 else 140 if n <= 30 else 116 if n <= 52 else 92


def page(D, body, js, css="", media=""):
    return '''<!doctype html>
<html lang="en"><head><meta charset="UTF-8" /><meta name="viewport" content="width=1920, height=1080" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>%s%s</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="%s" data-width="1920" data-height="1080">
%s
  <div id="film" class="clip full" data-start="0" data-duration="%s" data-track-index="1" data-track-kind="graphics" style="z-index:5">
%s
  </div>
</div>
<script>
%s%s
tl.to({}, { duration: 0.01 }, %s);
window.__timelines["main"] = tl;
</script>
</body></html>''' % (BASE_CSS, css, D, media, D, body, TL_HEAD, js, round(D - 0.01, 3))


GLOWS = '<div class="glow" id="ga"></div><div class="glow" id="gb"></div>'
GLOW_JS = "tl.fromTo('#ga', { x: 0, y: 0 }, { x: -70, y: 50, duration: %(D)s, ease: 'none' }, 0); tl.fromTo('#gb', { x: 0, y: 0 }, { x: 80, y: -40, duration: %(D)s, ease: 'none' }, 0);\n"


def html_title(b, D):
    size = title_size(b["text"])
    body = GLOWS + '<div class="stack">'
    js = GLOW_JS % {"D": D}
    if b.get("eyebrow"):
        body += '<p class="eb" id="eb"><span>%s</span></p>' % esc(b["eyebrow"])
        js += "show('#eb', 0);\n"
    body += '<p class="ti" id="ti" style="font-size:%dpx">%s</p>' % (size, words(b["text"]))
    js += "rise('#ti .w', %s, 0.08);\n" % (0.12 if b.get("eyebrow") else 0)
    if b.get("sub"):
        body += '<p class="sub" id="sub">%s</p>' % esc(b["sub"])
        js += "show('#sub', 1.0);\n"
    return page(D, body + "</div>", js)


def html_team(v, b, D):
    team = v.get("team") or []
    eb = b.get("eyebrow") or (("Built at " + v["event"]) if v.get("event") else "The team")
    body = GLOWS + '<div class="stack"><p class="eb" id="eb"><span>%s</span></p>' % esc(eb)
    body += '<p class="ti" id="ti" style="font-size:%dpx">%s</p>' % (title_size(v["project"]), words("*%s*" % v["project"]))
    js = GLOW_JS % {"D": D} + "show('#eb', 0); rise('#ti .w', 0.12, 0.08);\n"
    if v.get("one_liner"):
        body += '<p class="sub" id="sub">%s</p>' % esc(v["one_liner"])
        js += "show('#sub', 0.9);\n"
    if team:
        body += '<p class="names" id="nm">%s</p>' % "".join("<span>%s</span>" % esc(t) for t in team)
        js += "rise('#nm span', 1.3, 0.14);\n"
    return page(D, body + "</div>", js)


def html_clip(d, b, D, work):
    src = os.path.join(d, b["src"])
    _, cw, ch = probe(src)
    shutil.copy2(src, os.path.join(work, "assets", "clip.mp4"))
    cap, kick, np_ = b.get("caption"), b.get("kicker"), b.get("nameplate")
    full = b.get("frame") == "full"
    body, js = "", ""
    if full:
        st = "left:0;top:0;width:1920px;height:1080px;object-fit:cover"
        cls = "clip"
        body += '<div class="full" style="background:linear-gradient(180deg,rgba(8,12,12,0) 48%,rgba(8,12,12,.55) 72%,rgba(8,12,12,.92))"></div>'
        cap_top = 930
    else:
        top_pad = 110 if kick else 60
        bot_pad = (190 if cap else 60) + (70 if np_ else 0)
        bw, bh = 1700, H - top_pad - bot_pad
        s = min(bw / cw, bh / ch)
        pw, ph = int(cw * s) // 2 * 2, int(ch * s) // 2 * 2
        px, py = (W - pw) // 2, top_pad + (bh - ph) // 2
        st = "left:%dpx;top:%dpx;width:%dpx;height:%dpx;z-index:3" % (px, py, pw, ph)
        cls = "clip panel"
        body += GLOWS
        js += GLOW_JS % {"D": D}
        js += "tl.fromTo('#v', { scale: 0.9, y: 44 }, { scale: 1, y: 0, duration: 0.5, ease: O }, 0);\n"
        cap_top = py + ph + (H - py - ph - 60 - (70 if np_ else 0)) // 2 - 6
        if kick:
            body += '<p class="kick" id="kick" style="top:%dpx"><span class="g">%s</span></p>' % (py - 62, esc(kick))
            js += "show('#kick', 0.05);\n"
    media = '  <video id="v" class="%s" src="assets/clip.mp4" data-start="0" data-duration="%s" data-track-index="0" muted playsinline style="position:absolute;%s"></video>' % (cls, D, st)
    if cap:
        body += '<p class="cap" id="cap" style="top:%dpx;text-shadow:0 2px 24px rgba(0,0,0,.5)">%s</p>' % (cap_top, words(cap).replace('class="w', 'style="opacity:1" class="w'))
        js += "show('#cap', 0.15);\n"
    if np_ and not full:
        line = " · ".join(esc(x) for x in (np_.get("name"), np_.get("role")) if x)
        body += '<p class="npl" id="np" style="top:%dpx">%s</p>' % ((cap_top + 86) if cap else cap_top, line)
        js += "show('#np', 0.5);\n"
    elif np_:
        pos = ' style="bottom:auto;top:96px"' if cap else ""
        if cap:
            body += '<div class="full" style="background:linear-gradient(180deg,rgba(8,12,12,.8),rgba(8,12,12,0) 30%)"></div>'
        body += '<div class="np" id="np"%s><p class="n">%s</p><p class="r">%s</p></div>' % (pos, esc(np_.get("name", "")), esc(np_.get("role", "")))
        js += "show('#np', 0.6); tl.to('#np', { opacity: 0, y: -10, duration: 0.3 }, %s);\n" % round(min(D - 0.5, 4.5), 2)
    return page(D, body, js, media=media)


def html_custom(d, b, D, work):
    rd = lambda k: open(os.path.join(d, b[k]), encoding="utf8").read() if b.get(k) else ""
    ad = os.path.join(d, b.get("assets", "")) if b.get("assets") else None
    if ad and os.path.isdir(ad):
        for f in os.listdir(ad):
            shutil.copy2(os.path.join(ad, f), os.path.join(work, "assets", f))
    return page(D, rd("html"), rd("js"), css=rd("css"), media=rd("media"))


def logo_block():
    return open(os.path.join(ASSETS, "brand", "logo_block.html"), encoding="utf8").read()


LOGO_JS = '''tl.fromTo('#lgw', { scale: 0.96 }, { scale: 1.03, duration: %(D)s, ease: 'none' }, 0);
tl.fromTo('#lg_sym', { opacity: 0, scale: 0.35, rotation: -150, svgOrigin: '31.5 39.5' }, { opacity: 1, scale: 1, rotation: 0, svgOrigin: '31.5 39.5', duration: %(spin)s, ease: O }, %(t)s);
tl.fromTo('.lg_l', { opacity: 0, x: -22 }, { opacity: 1, x: 0, duration: %(let)s, ease: 'power3.out', stagger: { each: %(each)s, from: 'end' } }, %(t)s + %(lag)s);
'''


def html_intro():
    D = INTRO_D
    body = '<div id="lw" class="full">' + logo_block() + '</div><div class="full" id="veil" style="background:#0A0B0B;opacity:0;z-index:9"></div>'
    js = "tl.set('.lg_l', { opacity: 0 }, 0);\n" + LOGO_JS % dict(D=D, spin=1.1, t=0.1, let=0.7, each=0.05, lag=0.3)
    js += "tl.to('#veil', { opacity: 1, duration: 0.3, ease: 'power2.in' }, %s);\n" % (D - 0.32)
    return page(D, body, js)


def html_outro():
    D = OUTRO_D
    body = ('<p id="cw" style="position:absolute;left:0;width:1920px;top:338px;text-align:center;font-size:52px;font-weight:500;letter-spacing:-.005em;opacity:0">Created with</p>'
            '<div id="lw" class="full">' + logo_block() + '</div>'
            '<p id="url" style="position:absolute;left:0;width:1920px;top:668px;text-align:center;font-size:30px;letter-spacing:.02em;opacity:0">pangeai.com</p>')
    js = "tl.set('.lg_l', { opacity: 0 }, 0);\nshow('#cw', 0.25);\n" + LOGO_JS % dict(D=D, spin=1.5, t=0.6, let=1.0, each=0.07, lag=0.45)
    js += "tl.fromTo('#url', { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: 0.7, ease: 'power2.out' }, 2.3);\n"
    return page(D, body, js)


def render(html_s, work, out, png_frames=False, draft=False):
    os.makedirs(os.path.join(work, "assets", "fonts"), exist_ok=True)
    shutil.copy(os.path.join(ASSETS, "fonts", "onest-var.woff2"), os.path.join(work, "assets", "fonts"))
    h = hashlib.sha1(html_s.encode("utf8"))
    for f in sorted(os.listdir(os.path.join(work, "assets"))):
        p = os.path.join(work, "assets", f)
        if os.path.isfile(p):
            h.update(("%s:%d:%d" % (f, os.path.getsize(p), int(os.path.getmtime(p)) if f != "onest-var.woff2" else 0)).encode())
    key = h.hexdigest() + ("d" if draft else "f")
    stamp = out + ".hash"
    if os.path.exists(out) and os.path.exists(stamp) and open(stamp).read() == key:
        print("  cached  ", os.path.basename(out)); return
    open(os.path.join(work, "index.html"), "w", encoding="utf8").write(html_s)
    json.dump({"name": "hv", "private": True, "type": "module"}, open(os.path.join(work, "package.json"), "w"))
    json.dump({"paths": {"assets": "assets"}, "media": {"autoProxy": True}}, open(os.path.join(work, "hyperframes.json"), "w"))
    cmd = [NPX, "--yes", HF, "render", "-o", os.path.abspath(out), "-f", str(FPS), "-q", "draft" if draft else "standard", "--quiet"]
    if png_frames:
        cmd += ["--video-frame-format", "png"]
    t = time.time()
    log = run(cmd + [os.path.abspath(work)])
    open(os.path.join(work, "render.log"), "w").write(log)
    if not os.path.exists(out):
        sys.exit("HyperFrames wrote no file for %s; see %s/render.log\n%s" % (out, work, log[-1500:]))
    open(stamp, "w").write(key)
    print("  rendered", os.path.basename(out), "%.0fs" % (time.time() - t))


def cmd_brand(a):
    tmp = os.path.join(SKILL, ".brand_build")
    for name, h in (("intro", html_intro()), ("outro", html_outro())):
        work = os.path.join(tmp, name)
        os.makedirs(os.path.join(work, "assets"), exist_ok=True)
        render(h, work, os.path.join(ASSETS, name + ".mp4"))
        os.remove(os.path.join(ASSETS, name + ".mp4.hash"))
    shutil.rmtree(tmp, ignore_errors=True)
    print("assets/intro.mp4 and assets/outro.mp4 rebuilt")


def cmd_build(a):
    d, v = a.dir, load(a.dir)
    for b in v["beats"]:
        if not plain_name(b.get("id")):
            sys.exit("Beat id %s in video.json is not a plain name. An id names files inside the work folder, "
                     "so it cannot be empty, \".\" or \"..\", or contain \"/\", \"\\\" or \":\"." % json.dumps(b.get("id")))
    mp = resolve_music(d, v)
    if not a.no_music and (not mp or not os.path.exists(mp)):
        sys.exit("No music. Ask the user for a track and set \"music\" in video.json "
                 "(or pass --no-music for a silent working cut).")
    left = [b["id"] for b in v["beats"] if any("REPLACE:" in str(b.get(k, "")) for k in ("text", "sub", "caption", "eyebrow", "kicker"))]
    if left:
        sys.exit("These beats still carry template text (REPLACE: ...): %s. Rewrite them in video.json first." % ", ".join(left))
    seg = os.path.join(d, "seg"); os.makedirs(seg, exist_ok=True)
    os.makedirs(os.path.join(d, "out"), exist_ok=True)
    parts = [os.path.join(ASSETS, "intro.mp4")]
    for b in v["beats"]:
        D = beat_dur(d, b)
        out = os.path.join(seg, b["id"] + ".mp4")
        if not inside(seg, out) or not inside(os.path.join(d, "hf"), os.path.join(d, "hf", b["id"])):
            sys.exit("Beat id %s would write outside %s; rename it." % (json.dumps(b["id"]), d))
        parts.append(out)
        if a.only and b["id"] != a.only:
            if not os.path.exists(out):
                sys.exit("Segment %s missing; run a full build first" % b["id"])
            continue
        k = b["kind"]
        if k == "clip" and not os.path.exists(os.path.join(d, b["src"])):
            sys.exit("Clip %s is missing for beat %s. Record it (hv.py webrec or hv.py record, then hv.py clip) or change the beat." % (b["src"], b["id"]))
        if k == "clip" and b.get("frame") == "full" and not b.get("caption") and not b.get("nameplate"):
            run(["ffmpeg", "-y", "-i", os.path.join(d, b["src"]), "-t", str(D), "-an", "-vf",
                 "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1,fps=%d,format=yuv420p" % (W, H, W, H, FPS),
                 "-c:v", "libx264", "-crf", "16", out])
            print("  ffmpeg  ", os.path.basename(out)); continue
        work = os.path.join(d, "hf", b["id"]); os.makedirs(os.path.join(work, "assets"), exist_ok=True)
        if k == "title":
            h = html_title(b, D)
        elif k == "team":
            h = html_team(v, b, D)
        elif k == "clip":
            h = html_clip(d, b, D, work)
        elif k == "custom":
            h = html_custom(d, b, D, work)
        else:
            sys.exit("Unknown beat kind: " + k)
        render(h, work, out, png_frames=(k == "clip"), draft=a.draft)
    parts.append(os.path.join(ASSETS, "outro.mp4"))
    durs = [probe(p)[0] for p in parts]
    total = sum(durs)
    cmd = ["ffmpeg", "-y"]
    for p in parts:
        cmd += ["-i", p]
    fc = []
    for i in range(len(parts)):
        f = "[%d:v]scale=%d:%d,setsar=1,fps=%d,format=yuv420p" % (i, W, H, FPS)
        if i == len(parts) - 2:
            f += ",fade=t=out:st=%.2f:d=0.3" % (durs[i] - 0.3)
        fc.append(f + "[v%d]" % i)
    fc.append("".join("[v%d]" % i for i in range(len(parts))) + "concat=n=%d:v=1:a=0[v]" % len(parts))
    maps = ["-map", "[v]"]
    if not a.no_music:
        ms = v.get("music_start") or 0
        if ms == "auto":
            lift = find_lift(mp)
            t_first = next((t for (bid, t, du), b in zip(timeline(d, v)[0][1:], v["beats"]) if b["kind"] == "clip"), None)
            ms = round(max(0.0, lift - t_first), 1) if (lift and t_first is not None) else 0
            print("  music: lift found at %.1f s, first clip at %s s -> starting the track at %.1f s" % (lift, t_first, ms))
        cmd += ["-stream_loop", "-1", "-ss", str(ms), "-i", mp]
        det = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(ms), "-t", "%.2f" % total, "-i", mp, "-af", "volumedetect", "-vn", "-f", "null", "-"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
        mean = re.search(r"mean_volume: (-?[0-9.]+)", det)
        peak = re.search(r"max_volume: (-?[0-9.]+)", det)
        gain = 0.0
        if mean and peak:
            gain = min(-16.0 - float(mean.group(1)), -1.0 - float(peak.group(1)))
        fc.append("[%d:a]atrim=duration=%.2f,asetpts=PTS-STARTPTS,volume=%.1fdB,"
                  "afade=t=in:d=0.4,afade=t=out:st=%.2f:d=2.5[a]" % (len(parts), total, gain, total - 2.5))
        maps += ["-map", "[a]", "-c:a", "aac", "-b:a", "256k"]
    slug = re.sub(r"[^a-z0-9]+", "-", v["project"].lower()).strip("-") or "video"
    n = 1
    while os.path.exists(os.path.join(d, "out", "%s_v%d.mp4" % (slug, n))):
        n += 1
    out = os.path.join(d, "out", "%s_v%d.mp4" % (slug, n))
    run(cmd + ["-filter_complex", ";".join(fc)] + maps +
        ["-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-t", "%.2f" % total, out])
    print("\n%s  %.1f s%s" % (out, total, "" if 55 <= total <= 62 else "   <- target is 60 s, adjust beat durations"))
    if not a.no_music:
        md = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp]).strip())
        if md - float(ms) < total:
            print("NOTE: the track is shorter than the film and was looped; ask for a longer one or shorten the cut.")


def osa(s):
    return subprocess.run(["osascript", "-e", s], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout.strip()


MUSIC_STYLES = {
    "lift": ("bright optimistic modern electronic pop, 118 BPM, plucked synth lead, warm bass, crisp light drums, claps",
             "plucked synth motif", "a second, higher melody on a bell-like lead with a new chord progression"),
    "pulse": ("driving minimal electronic, 124 BPM, tight sequenced arpeggio, deep clean sub bass, crisp hats, launch-film energy",
              "filtered arpeggio", "the arpeggio moves up a key and a syncopated counter-line answers it"),
    "breathe": ("calm airy cinematic, 92 BPM, soft felt piano, glassy pads, marimba plucks, light brushed percussion",
                "felt piano motif", "strings take over the melody while the piano plays a new counter-figure"),
    "groove": ("light funk, 108 BPM, bouncy electric bass, clean muted guitar chops, hand claps, electric piano stabs, tight dry drums",
               "bass and finger snaps", "a horn-like synth riff trades phrases with the guitar over a new bass line"),
    "horizon": ("hopeful hybrid orchestral, 100 BPM, pulsing string ostinato, warm analog bass, wide pads, piano accents, restrained modern drums",
                "quiet string pulse and single piano notes", "brass-like pads lift the theme a third higher over bigger drums"),
}


MUSIC_FOLDER = "https://drive.google.com/drive/folders/1fNjpVAshPARBtsggm43HZbUT8vPjjaFt"
MUSIC_FILE = "https://drive.usercontent.google.com/download?id=%s&export=download&confirm=t"
MUSIC_LIBRARY = [
    ("a-different-life", "1iCKwMBs7ZzwO5v6jLyBDEDWGqFBUVFqs", "A Different Life", "Off Beat", "upbeat indie rock, guitars and piano", "instrumental"),
    ("clearpath", "1soR_LrZPrmOQZEuenTv53gDmpyFzsEol", "Clearpath", "Nonak", "laid-back funk pop, clean and warm", "instrumental"),
    ("when-in-france", "1qXqsCdMLlr6Pi4MqD0uxNk856g_trxch", "When In France", "Nonak", "stylish nu-disco funk, steady drive", "instrumental"),
    ("nothing-can-stop-us", "1TQyixrvEntqMLly7sQhQI3DDbAgotnRu", "Nothing Can Stop Us", "Nonak", "nu-disco house, four-on-the-floor energy", "instrumental"),
    ("visionary-connection", "1bJKykBlcP5nObVbdIJHilw_1m9rj87tC", "Visionary Connection", "Kike Gutz", "bright tropical house, late big drop", "instrumental"),
    ("synergy-success", "16GipiPDJgYGVjU1KA-rG8je41S0N9Cky", "Synergy Success", "Kike Gutz", "optimistic pop, acoustic guitar and synths", "instrumental"),
    ("growth-groove", "1EBZis3XJ4cX-wCioWTBnEdCGYNduLFbL", "Growth Groove", "Kike Gutz", "friendly indie pop, guitar and piano", "instrumental"),
    ("winter-sports", "1o1g7XzC1BUBFLqo60RGk4F4fZzkjV0pD", "Winter Sports", "Nonak", "calm synth-pop, arpeggios, slow build", "instrumental"),
    ("boyboy", "1mr5JdWWMqQh6bApuPVrM3dZUqLdxVmKP", "Boyboy", "Off Beat", "modern future bass, sleek and punchy", "wordless vocal chops"),
    ("you-were-right", "1yX-efMwwVYz-HAOwY6WsIT2ZJt3B-Fp5", "You Were Right", "Off Beat", "future bass, ambient intro into a heavy drop", "wordless vocal chops"),
]


def find_lift(path, limit=45):
    """Second where the track opens up (largest sustained jump in level), or 0 when it is steady."""
    import struct
    raw = subprocess.run(["ffmpeg", "-v", "error", "-t", str(limit + 6), "-i", path, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         stdout=subprocess.PIPE).stdout
    n = len(raw) // 2
    if n < 8000 * 12:
        return 0.0
    smp = struct.unpack("<%dh" % n, raw[:n * 2])
    w = 4000
    db = [20 * math.log10(max(math.sqrt(sum(x * x for x in smp[i:i + w]) / w), 1) / 32768) for i in range(0, n - w + 1, w)]
    best, jump = 0, 0.0
    for i in range(6, len(db) - 6):
        j = sum(db[i:i + 6]) / 6 - sum(db[i - 6:i]) / 6
        if j > jump:
            best, jump = i, j
    return best * 0.5 if jump >= 4 else 0.0


def music_plan(d, v, style):
    """Sections follow the cut: quiet under the titles, a lift on the first clip, a change halfway, a resolve on the team card."""
    rows, total = timeline(d, v)
    kinds = {b["id"]: b["kind"] for b in v["beats"]}
    clips = [(t, du) for bid, t, du in rows if kinds.get(bid) == "clip"]
    first = clips[0][0] if clips else INTRO_D + 8
    last = clips[-1][0] + clips[-1][1] if clips else total - OUTRO_D - 8
    mid = min((t for t, _ in clips), key=lambda t: abs(t - (first + last) / 2)) if len(clips) > 2 else (first + last) / 2
    outro = total - OUTRO_D
    base, seed, turn = MUSIC_STYLES[style]
    cuts = [0, first, mid, last, outro, total + 2.5]
    texts = [
        "[Intro] Quiet and expectant: %s only. No drums, no bass. A riser builds through the last two seconds." % seed,
        "[Drop] On the first beat the kick drum, bass and the whole arrangement hit at full energy with the main melody. Loud, confident, clear.",
        "[Variation] Stays at full energy but changes: %s. A drum fill leads in." % turn,
        "[Resolve] Broad and warm, the main melody returns slower and wider, drums thin out, a sense of arrival.",
        "[Ending] One final resolved chord with a clean hit and a long natural tail. Nothing new starts.",
    ]
    chunks = []
    for i in range(5):
        dur = cuts[i + 1] - cuts[i]
        if dur < 3 and chunks:
            chunks[-1]["duration_ms"] += int(dur * 1000)
            continue
        chunks.append({"text": texts[i], "duration_ms": int(max(dur, 3) * 1000),
                       "positive_styles": [base, "instrumental", "polished mix", "melodic variation between sections"],
                       "negative_styles": ["vocals", "lyrics", "one loop repeated", "monotonous", "abrupt cut-off"]})
    return chunks, total


def cmd_music(a):
    if not a.dir or not (a.track or a.score):
        print("PangeAI music library (%s):\n" % MUSIC_FOLDER)
        for name, _, title, artist, mood, voc in MUSIC_LIBRARY:
            print("  %-22s %-22s %-10s %-44s %s" % (name, title, artist, mood, voc))
        print("\n  hv.py music <dir> --track <name>\n\nOr a score generated to this cut with ElevenLabs (needs ELEVENLABS_API_KEY):\n")
        print("  hv.py music <dir> --score " + " | ".join(MUSIC_STYLES))
        return
    d, v = a.dir, load(a.dir)
    if a.track:
        hit = next((t for t in MUSIC_LIBRARY if t[0] == a.track), None)
        if not hit:
            sys.exit("Unknown track. Choose one of: " + ", ".join(t[0] for t in MUSIC_LIBRARY))
        import urllib.request
        os.makedirs(os.path.join(d, "music"), exist_ok=True)
        rel = os.path.join("music", hit[0] + ".mp3")
        dst = os.path.join(d, rel)
        if not os.path.exists(dst):
            data = b""
            try:
                req = urllib.request.Request(MUSIC_FILE % hit[1], headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=180) as r:
                    data = r.read()
            except Exception:
                pass
            if len(data) < 500000 or data[:1] == b"<":
                sys.exit("Could not fetch %s: the library folder is not open to this machine. Open %s in a browser, "
                         "download %s.mp3 and save it as %s, then run this again." % (hit[2], MUSIC_FOLDER, hit[0], dst))
            open(dst, "wb").write(data)
        v["music"], v["music_start"] = rel, "auto"
        json.dump(v, open(os.path.join(d, "video.json"), "w", encoding="utf8"), indent=2, ensure_ascii=False)
        print("%s by %s (%s) -> %s, set as \"music\" in video.json (music_start: auto)." % (hit[2], hit[3], hit[5], dst))
        return
    a.style = a.score
    if a.style not in MUSIC_STYLES:
        sys.exit("Unknown style. Choose one of: " + ", ".join(MUSIC_STYLES))
    chunks, total = music_plan(d, v, a.style)
    print("Score for a %.1f s film, style %s:" % (total, a.style))
    t = 0.0
    for c in chunks:
        print("  %5.1f s  %-10s %4.1f s" % (t, c["text"].split("]")[0] + "]", c["duration_ms"] / 1000)); t += c["duration_ms"] / 1000
    key = os.environ.get("ELEVENLABS_API_KEY")
    if a.plan_only:
        print(json.dumps({"model_id": "music_v2_5", "composition_plan": {"chunks": chunks}}, indent=1)); return
    if not key:
        sys.exit("No ELEVENLABS_API_KEY in the environment. Set one (the track is generated on the user's own ElevenLabs "
                 "account and counts against its music minutes), or ask the user for a track of their own.")
    import urllib.request, urllib.error
    body = json.dumps({"model_id": "music_v2_5", "composition_plan": {"chunks": chunks}}).encode()
    req = urllib.request.Request("https://api.elevenlabs.io/v1/music?output_format=mp3_44100_192", data=body, method="POST",
                                 headers={"xi-api-key": key, "Content-Type": "application/json"})
    os.makedirs(os.path.join(d, "music"), exist_ok=True)
    n = 1
    while os.path.exists(os.path.join(d, "music", "%s_%d.mp3" % (a.style, n))):
        n += 1
    rel = os.path.join("music", "%s_%d.mp3" % (a.style, n))
    print("generating %.0f s with ElevenLabs Music (about a minute)..." % t, flush=True)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        sys.exit("ElevenLabs refused the request (%s): %s" % (e.code, e.read().decode("utf8", "replace")[:600]))
    open(os.path.join(d, rel), "wb").write(data)
    v["music"], v["music_start"] = rel, 0
    json.dump(v, open(os.path.join(d, "video.json"), "w", encoding="utf8"), indent=2, ensure_ascii=False)
    print("%s written and set as \"music\" in video.json. Next: hv.py build %s" % (os.path.join(d, rel), d))
    print("If the cut changes length or the first clip moves, generate again so the lift still lands on it.")


def cmd_record(a):
    os.makedirs(os.path.join(a.dir, "rec"), exist_ok=True)
    mac = sys.platform == "darwin"
    out = os.path.join(a.dir, "rec", a.name + (".mov" if mac else ".mp4"))
    reg = a.region
    if mac and a.app:
        if a.url:
            osa('tell application "%s" to open location "%s"' % (a.app, a.url)); time.sleep(2.5)
        osa('tell application "%s" to activate' % a.app); time.sleep(1.0)
        if not reg:
            b = [int(x) for x in re.findall(r"-?\d+", osa(
                'tell application "System Events" to tell process "%s" to get {position, size} of front window' % a.app))]
            if len(b) == 4:
                reg = "%d,%d,%d,%d" % tuple(b)
            else:
                print("Could not read the %s window (Accessibility permission?); recording the whole screen." % a.app)
    print("recording %s s of %s -> %s (use the app now)" % (a.seconds, reg or "the whole screen", out), flush=True)
    if mac:
        subprocess.run(["screencapture", "-v", "-V", str(a.seconds)] + (["-R", reg] if reg else []) + ["-x", out])
    else:
        x, y, w, h = ([int(v) for v in reg.split(",")] if reg else (0, 0, 0, 0))
        if sys.platform.startswith("win"):
            src = ["-f", "gdigrab", "-framerate", "30"] + (["-offset_x", str(x), "-offset_y", str(y), "-video_size", "%dx%d" % (w, h)] if reg else []) + ["-i", "desktop"]
        else:
            disp = os.environ.get("DISPLAY", ":0")
            src = ["-f", "x11grab", "-framerate", "30"] + (["-video_size", "%dx%d" % (w, h)] if reg else []) + ["-i", "%s+%d,%d" % (disp, x, y)]
        subprocess.run(["ffmpeg", "-y", "-v", "error"] + src + ["-t", str(a.seconds), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", out])
    if mac and a.back:
        subprocess.run(["open", "-a", a.back])
    if not os.path.exists(out):
        sys.exit("No recording written. On macOS grant Screen Recording permission to the terminal or app running this; "
                 "on Wayland record with the system tool and pass the file to hv.py clip.")
    du, w, h = probe(out)
    print("done: %s  %.1f s  %dx%d. Next: hv.py frames %s" % (out, du, w, h, out))


def cmd_webrec(a):
    if not plain_name(a.name):
        sys.exit("--name must be a plain file name such as demo1, without folders or \"..\": %s" % json.dumps(a.name))
    deps = os.path.join(os.path.expanduser("~"), ".cache", "demoreel")
    if not os.path.exists(os.path.join(deps, "node_modules", "puppeteer-core")):
        os.makedirs(deps, exist_ok=True)
        print("installing puppeteer-core (one time)...", flush=True)
        run([NPM, "install", "--prefix", deps, "--no-audit", "--no-fund", "puppeteer-core@24"])
    out = os.path.join(a.dir, "rec", a.name + ".mp4")
    steps = next((p for p in (a.steps, os.path.join(a.dir, a.steps)) if os.path.isfile(p)), None)
    if not steps:
        sys.exit("Steps file not found: %s (looked in the current folder and in %s)" % (a.steps, a.dir))
    os.makedirs(os.path.join(a.dir, "rec"), exist_ok=True)
    w, h = (a.size or "1600x900").split("x")
    env = dict(os.environ)
    if a.scheme:
        env["HV_SCHEME"] = a.scheme
    if a.realtime:
        env["HV_REALTIME"] = "1"
    if not env.get("CHROME_PATH"):
        subprocess.run([NPX, "--yes", HF, "browser", "ensure"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        r = subprocess.run([NPX, "--yes", HF, "browser", "path"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        cand = [l.strip() for l in r.stdout.splitlines() if os.path.isfile(l.strip())]
        if cand:
            env["CHROME_PATH"] = cand[-1]
    res = run(["node", os.path.join(HERE, "record_web.mjs"), deps, a.url, os.path.abspath(steps), os.path.abspath(out), w, h], env=env).strip()
    print(res)
    du, w, h = probe(out)
    print("%.2f s, %dx%d; mark times are seconds into this file." % (du, w, h))
    print("Next: hv.py frames %s" % out)


def cmd_frames(a):
    du, w, h = probe(a.video)
    t0 = max(0.0, getattr(a, "start", None) or 0.0)
    t1 = min(du, getattr(a, "end", None) or du)
    step = a.step or max(0.25, round((t1 - t0) / 24, 2))
    times = []
    t = t0
    while t < t1 - 0.02:
        times.append(round(t, 2)); t += step
    cols = 4
    rows = math.ceil(len(times) / cols)
    out = os.path.splitext(a.video)[0] + "_sheet.jpg"
    tmp = out + ".tiles"
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for i, t in enumerate(times):
        run(["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % t, "-i", a.video, "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", os.path.join(tmp, "%04d.jpg" % i)])
    run(["ffmpeg", "-y", "-v", "error", "-framerate", "1", "-i", os.path.join(tmp, "%04d.jpg"), "-vf", "tile=%dx%d:padding=6:color=white" % (cols, rows), "-frames:v", "1", "-q:v", "3", out])
    shutil.rmtree(tmp, ignore_errors=True)
    print("%s\n%dx%d source, %.1f s. %d tiles, left to right, top to bottom, %d columns: tile k (from 0) is the frame at %s + %s*k s.\n"
          "Tile width 640 px = %d source px, so source x = tile x * %.3f." % (out, w, h, du, len(times), cols, t0, step, w, w / 640))


def cmd_clip(a):
    os.makedirs(os.path.join(a.dir, "clips"), exist_ok=True)
    src = a.src if os.path.isabs(a.src) else os.path.join(a.dir, a.src)
    out = os.path.join(a.dir, "clips", a.name + ".mp4")
    vf = []
    if a.crop:
        vf.append("crop=" + a.crop)
    if a.speed and a.speed != 1:
        vf.append("setpts=PTS/%s" % a.speed)
    vf += ["scale='min(1920,iw)':-2", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "setsar=1", "fps=%d" % FPS, "format=yuv420p"]
    cmd = ["ffmpeg", "-y", "-ss", str(a.ss)]
    if a.to is not None:
        cmd += ["-to", str(a.to)]
    run(cmd + ["-i", src, "-an", "-vf", ",".join(vf), "-c:v", "libx264", "-crf", "14", "-preset", "slow", out])
    du, w, h = probe(out)
    print("%s  %.2f s  %dx%d" % (out, du, w, h))


def cmd_sheet(a):
    outs = sorted((os.path.getmtime(os.path.join(a.dir, "out", f)), f) for f in os.listdir(os.path.join(a.dir, "out")) if f.endswith(".mp4"))
    if not outs:
        sys.exit("No cut in out/ yet")
    a.video = os.path.join(a.dir, "out", outs[-1][1]); a.step = a.step or 2
    cmd_frames(a)


def wob(seed):
    return ('<filter id="wb%d" x="-5%%" y="-5%%" width="110%%" height="110%%"><feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="%d"/>'
            '<feDisplacementMap in="SourceGraphic" scale="3.2"/></filter>' % (seed, seed))


def sk_text(lines, y=78, cls="t big", dy=26):
    y0 = y - (len(lines) - 1) * dy / 2
    return "".join('<text class="%s" x="160" y="%d" text-anchor="middle">%s</text>' % (cls, y0 + i * dy, esc(l)) for i, l in enumerate(lines))


def sk_logo(created=False):
    o = '<rect class="dark" x="0" y="0" width="320" height="180"/>'
    if created:
        o += '<text class="t wt" x="160" y="62" text-anchor="middle">Created with</text>'
    o += ('<ellipse class="w" cx="104" cy="94" rx="7" ry="20"/><ellipse class="w" cx="118" cy="94" rx="15" ry="19" transform="rotate(-32 118 94)"/>'
          '<text class="t big wt" x="142" y="103" style="font-size:26px">PangeAI</text>'
          '<text class="rt" x="160" y="150" text-anchor="middle" style="fill:#f0a59a">mark spins in, letters stagger</text>')
    return o


def sk_clip(b):
    note = textwrap.wrap(b.get("sketch") or "real screen recording", 30)[:3]
    o = ('<rect class="p" x="40" y="14" width="240" height="124" rx="8"/><path class="p" d="M40 30.5 L280 31"/>'
         '<circle class="p" cx="50" cy="22" r="2"/><circle class="p" cx="58" cy="22" r="2"/><circle class="p" cx="66" cy="22" r="2"/>'
         '<path class="p thin" d="M54 46 L120 46.6 M54 58 L104 58.5 M54 70 L112 70.6"/><rect class="p tf" x="140" y="44" width="124" height="78" rx="5"/>'
         '<path class="p" d="M196 96 l3 16 l4 -5 l7 1 z" style="fill:#262320"/>')
    o += "".join('<text class="rt" x="54" y="%d">%s</text>' % (92 + i * 13, esc(l)) for i, l in enumerate(note))
    if b.get("caption"):
        o += sk_text([re.sub(r"\*", "", b["caption"])[:44]], 162, "t")
    return o


def sk_team(v):
    team = (v.get("team") or ["team"])[:5]
    n = len(team); gap = 260 / max(n, 1)
    o = sk_text([v["project"]], 46)
    for i, t in enumerate(team):
        x = 30 + gap * (i + 0.5)
        o += '<circle class="p" cx="%d" cy="92" r="11"/><path class="p" d="M%d 126 q14 -28 28 0"/>' % (x, x - 14)
        o += '<text class="st" x="%d" y="146" text-anchor="middle">%s</text>' % (x, esc(t.split()[0]))
    return o


SB_CSS = '''
:root{--paper:#f4efe4;--ink:#262320;--red:#c8442f;--teal:#1f9aa6}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 -apple-system,"Helvetica Neue",Arial,sans-serif}
main{max-width:1280px;margin:0 auto;padding:28px 16px 60px}
h1,h2,.cap b{font-family:"Bradley Hand","Marker Felt","Comic Sans MS",cursive}
h1{font-size:34px;margin:0 0 4px}.sub{margin:0 0 22px;max-width:76ch}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:20px}
.pn{background:#fbf8f1;border-radius:6px;padding:10px;box-shadow:0 1px 0 rgba(0,0,0,.08)}
svg{width:100%;height:auto;display:block;background:#fffdf8}
.p{fill:none;stroke:var(--ink);stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}.thin{stroke-width:1}
.tf{fill:rgba(31,154,166,.22)}.dark{fill:#2a2826}.w{fill:none;stroke:#f4efe4;stroke-width:1.6}
.t,.st,.rt{font-family:"Bradley Hand","Marker Felt","Comic Sans MS",cursive;fill:var(--ink)}
.t{font-size:13px}.big{font-size:19px}.st{font-size:10px}.rt{font-size:10px;fill:var(--red)}.wt{fill:#f4efe4}
.cap{margin-top:8px;font-size:13px}.cap b{font-size:17px}.cap .tm{color:var(--red);font-weight:600}
.need{background:#fbf8f1;border-left:4px solid var(--red);padding:10px 14px;margin:0 0 22px;max-width:76ch}
'''


def cmd_storyboard(a):
    d, v = a.dir, load(a.dir)
    rows, total = timeline(d, v)
    beats = {b["id"]: b for b in v["beats"]}
    pn = []
    for i, (bid, t0, du) in enumerate(rows):
        if bid == "intro":
            art, title, how = sk_logo(), "PangeAI intro", "ready-made (HyperFrames)"
        elif bid == "outro":
            art, title, how = sk_logo(True), "Created with PangeAI", "ready-made (HyperFrames)"
        else:
            b = beats[bid]; k = b["kind"]
            if k == "title":
                lines = textwrap.wrap(re.sub(r"\*", "", b["text"]), 26)[:4]
                art = sk_text(lines, 92 if b.get("eyebrow") else 84)
                if b.get("eyebrow"):
                    art += '<text class="rt" x="160" y="34" text-anchor="middle" style="fill:#1f9aa6">%s</text>' % esc(b["eyebrow"].upper())
                title, how = b.get("eyebrow") or "Title", "type on black (HyperFrames)"
            elif k == "clip":
                have = os.path.exists(os.path.join(d, b["src"]))
                art, title = sk_clip(b), b.get("kicker") or "Product in action"
                how = "real screen recording" + ("" if have else " - to record")
            elif k == "team":
                art, title, how = sk_team(v), "Team", "type on black (HyperFrames)"
            else:
                art = sk_text(textwrap.wrap(b.get("sketch") or "custom motion graphic", 26)[:4])
                title, how = "Motion graphic", "custom HyperFrames"
        pn.append('<div class="pn"><svg viewBox="0 0 320 180"><defs>%s</defs><g filter="url(#wb%d)">%s</g></svg>'
                  '<p class="cap"><span class="tm">%s-%s</span> · <b>%s</b><br>%s</p></div>'
                  % (wob(i + 3), i + 3, art, mmss(t0), mmss(t0 + du), esc(title), esc(how)))
    need = "Music: <b>%s</b>" % (esc(os.path.basename(v["music"])) if v.get("music") else "still needed from you (one track, about %d s or longer)" % math.ceil(total))
    page_ = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>%s - storyboard</title><style>%s</style></head><body><main>'
             '<h1>%s</h1><p class="sub">%s<br>%d panels, %.0f s. Low-fi sketch to agree on beats and order, not on looks.</p>'
             '<p class="need">%s</p><div class="grid">%s</div></main></body></html>'
             % (esc(v["project"]), SB_CSS, esc(v["project"]), esc(v.get("one_liner", "")), len(rows), total, need, "".join(pn)))
    out = os.path.join(d, "storyboard.html")
    open(out, "w", encoding="utf8").write(page_)
    print("%s  (%.1f s total)" % (out, total))
    todo = [b["id"] for b in v["beats"] if b["kind"] == "clip" and not os.path.exists(os.path.join(d, b["src"]))]
    if todo:
        print("  not recorded yet, counted at their planned \"dur\" (6 s when unset): " + ", ".join(todo))
    for bid, t0, du in rows:
        print("  %-10s %s  %4.1f s" % (bid, mmss(t0), du))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("doctor"); p.set_defaults(f=cmd_doctor)
    p = sp.add_parser("init"); p.add_argument("dir"); p.add_argument("--name", required=True); p.add_argument("--team"); p.add_argument("--line"); p.add_argument("--event"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_init)
    p = sp.add_parser("storyboard"); p.add_argument("dir"); p.set_defaults(f=cmd_storyboard)
    p = sp.add_parser("record"); p.add_argument("dir"); p.add_argument("--name", required=True); p.add_argument("--seconds", type=int, default=12)
    p.add_argument("--url"); p.add_argument("--region", help="x,y,w,h in screen points"); p.add_argument("--app", help="macOS: record this app's front window, e.g. Safari, Firefox, Simulator"); p.add_argument("--back", help="app to bring to front afterwards, e.g. Claude"); p.set_defaults(f=cmd_record)
    p = sp.add_parser("webrec"); p.add_argument("dir"); p.add_argument("--name", required=True); p.add_argument("--url", required=True); p.add_argument("--steps", required=True); p.add_argument("--size"); p.add_argument("--scheme", choices=["dark", "light"], help="prefers-color-scheme the page sees"); p.add_argument("--realtime", action="store_true", help="record in real time instead of frame by frame (for apps that stream from a live server)"); p.set_defaults(f=cmd_webrec)
    p = sp.add_parser("frames"); p.add_argument("video"); p.add_argument("--step", type=float); p.add_argument("--from", dest="start", type=float); p.add_argument("--to", dest="end", type=float); p.set_defaults(f=cmd_frames)
    p = sp.add_parser("clip"); p.add_argument("dir"); p.add_argument("--src", required=True); p.add_argument("--name", required=True); p.add_argument("--ss", type=float, default=0)
    p.add_argument("--to", type=float); p.add_argument("--crop"); p.add_argument("--speed", type=float, default=1); p.set_defaults(f=cmd_clip)
    p = sp.add_parser("build"); p.add_argument("dir"); p.add_argument("--only"); p.add_argument("--draft", action="store_true"); p.add_argument("--no-music", action="store_true"); p.set_defaults(f=cmd_build)
    p = sp.add_parser("sheet"); p.add_argument("dir"); p.add_argument("--step", type=float); p.set_defaults(f=cmd_sheet)
    p = sp.add_parser("music"); p.add_argument("dir", nargs="?"); p.add_argument("--track"); p.add_argument("--score"); p.add_argument("--plan-only", action="store_true"); p.set_defaults(f=cmd_music)
    p = sp.add_parser("brand"); p.set_defaults(f=cmd_brand)
    a = ap.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
