"""Baut die statische Tracker-Seite aus data/tracker.json nach docs/.

Aufruf:  python build.py
Danach docs/ committen und pushen, GitHub Pages liefert docs/ aus.
"""
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "tracker.json"
OUT = ROOT / "docs"

TITLE = "GTA 6 PC Crack Tracker: PC-Version, DRM und Crack-Status"
DESC = ("Gibt es GTA 6 für PC, hat es Denuvo, ist es gecrackt? Der Live-Tracker sammelt den "
        "aktuellen Stand zu PC-Version, Kopierschutz und Crack-Status mit Quellen.")
TAGS = ["Alle", "PC-Version", "DRM", "Szene", "Rockstar", "Gerücht"]
STATES = {"ok", "warn", "bad", "idle"}
ID_RE = re.compile(r"^[a-z0-9-]{1,80}$")

# Einstufung einer Meldung: Stufe 1 bis 3 der Punktskala
CONF_LEVELS = [("Gerücht", 1), ("Bericht", 2), ("Bestätigt", 3)]

# Zeitleiste: Abstand Konsole bis PC in Tagen bei früheren Rockstar-Spielen
# RDR2: 26.10.2018 Konsole, 05.11.2019 PC. GTA V: 17.09.2013 Konsole, 14.04.2015 PC.
COMPARE = [("RDR2-Abstand", 375), ("GTA-V-Abstand", 574)]
SPAN_DAYS = 640


def e(s):
    return html.escape(str(s), quote=True)


def fmt(ts):
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?", ts)
    if not m:
        return ts, ""
    day = f"{m[3]}.{m[2]}.{m[1]}"
    return day, (f"{m[4]}:{m[5]} Uhr" if m[4] else "")


def conf_level(c):
    k = (c or "").lower()
    for label, level in CONF_LEVELS:
        if k.startswith(label.lower()[:3]):
            return level
    return 1


def conf_html(label, level):
    return f'<span class="conf" data-l="{level}"><i></i><i></i><i></i>{e(label)}</span>'


def safe_url(u):
    return u if re.match(r"^https?://", u or "", re.I) else None


def validate(t):
    assert t["siteUrl"].startswith("https://") and t["siteUrl"].endswith("/"), "siteUrl fehlt oder endet nicht auf /"
    try:
        assert re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", t["consoleLaunch"])
        date.fromisoformat(t["consoleLaunch"])
    except (AssertionError, ValueError, TypeError):
        raise AssertionError("consoleLaunch muss ein gültiges Datum JJJJ-MM-TT sein") from None
    for k in ("pc", "date", "drm", "crack"):
        s = t["status"][k]
        assert s["state"] in STATES, f"status.{k}.state ungültig"
    ids = set()
    for p in t["posts"]:
        assert ID_RE.match(p["id"]), f"ungültige id {p['id']}"
        assert p["id"] not in ids, f"doppelte id {p['id']}"
        ids.add(p["id"])
        for tag in p["tags"]:
            assert tag in TAGS[1:], f"unbekannter Tag {tag} in {p['id']}"
        for s in p.get("sources", []):
            assert safe_url(s["url"]), f"ungültige Quelle in {p['id']}"


def pct(days):
    return f"{max(0.0, min(100.0, days / SPAN_DAYS * 100)):.2f}"


def wait_text(days, pc_released):
    if days < 0:
        return str(-days), ("Tag" if days == -1 else "Tage") + " bis zum Konsolen-Start"
    if days == 0:
        return "Heute", "erscheint GTA 6 auf Konsole"
    suffix = "" if pc_released else ", ohne PC\u2011Version"
    return str(days), ("Tag" if days == 1 else "Tage") + " seit dem Konsolen-Start" + suffix


def timeline(launch_iso, pc_state):
    launch = date.fromisoformat(launch_iso)
    days = (date.today() - launch).days
    num, lbl = wait_text(days, pc_state == "ok")
    now = pct(days)
    now_align = "end" if float(now) > 80 else "start"
    launch_day, _ = fmt(launch_iso)

    marks = [f'<div class="tl-mark" data-align="start" style="left:0%"><span>Konsolen-Start<small>{e(launch_day)}</small></span></div>']
    legend = [f'<li><span>Konsolen-Start</span><span>{e(launch_day)}</span></li>']
    for i, (label, gap) in enumerate(COMPARE):
        when = date.fromordinal(launch.toordinal() + gap).strftime("%d.%m.%Y")
        align = ' data-align="end"' if i == len(COMPARE) - 1 else ""
        marks.append(f'<div class="tl-mark"{align} style="left:{pct(gap)}%"><span>{e(label)}<small>ca. {e(when)}</small></span></div>')
        legend.append(f'<li><span>Bei {e(label)}</span><span>ca. {e(when)}</span></li>')
    marks.append(f'<div class="tl-mark tl-now" id="tlNow" data-align="{now_align}" style="left:{now}%"><span>Heute</span></div>')

    return (f'<section class="wait" id="wait" aria-labelledby="wait-title" data-launch="{e(launch_iso)}" '
            f'data-span="{SPAN_DAYS}" data-pc="{e(pc_state)}">'
            f'<h2 id="wait-title">Warten auf die PC-Version</h2>'
            f'<p class="wait-num"><b id="waitNum">{e(num)}</b><span id="waitLbl">{e(lbl)}</span></p>'
            f'<div class="tl" aria-hidden="true"><div class="tl-bar"><div class="tl-fill" id="tlFill" style="width:{now}%"></div></div>'
            f'{"".join(marks)}</div>'
            f'<ul class="tl-legend">{"".join(legend)}</ul>'
            f'<p class="cmp">Zum Vergleich: Red Dead Redemption 2 kam nach rund 12 Monaten auf PC, GTA V nach rund 19 Monaten. '
            f'Die Marken zeigen, wann GTA 6 bei gleichem Abstand käme.</p>'
            f'</section>')


CSS = r"""
:root{--bg:#fafafa;--surface:#fff;--raised:#f4f4f5;--fg:#171717;--fg2:#525252;--muted:#737373;--line:rgba(23,23,23,.1);--accent:#c4245c;--ok:#16a34a;--warn:#c2410c;--bad:#dc2626;--idle:#a1a1aa;--f-body:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;--f-mono:"IBM Plex Mono",ui-monospace,"Cascadia Mono",Consolas,monospace;--ease:cubic-bezier(.22,1,.36,1);color-scheme:light}
@media (prefers-color-scheme:dark){:root{--bg:#141415;--surface:#19191b;--raised:#232325;--fg:#ededed;--fg2:#a1a1a6;--muted:#85858b;--line:rgba(237,237,237,.1);--accent:#ff6b9a;--ok:#4cc38a;--warn:#e0a43f;--bad:#e5484d;--idle:#6e6e73;color-scheme:dark}}
*,*::before,*::after{box-sizing:border-box}
html,body{background:var(--bg);color:var(--fg)}
body{margin:0;font-family:var(--f-body);font-size:16px;line-height:1.6;-webkit-font-smoothing:antialiased}
a{color:inherit}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
.wrap{max-width:980px;margin:0 auto;padding-block:48px 64px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:40px}
header.top{display:flex;flex-direction:column;gap:16px}
.kicker{margin:0;font:400 13px/20px var(--f-mono);color:var(--muted)}
h1{font-weight:500;font-size:clamp(36px,6.4vw,56px);line-height:1.04;letter-spacing:-.03em;margin:0;text-wrap:balance}
.lede{margin:0;font-size:18px;line-height:28px;color:var(--fg2);max-width:36rem}
.board{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border:1px solid var(--line);background:var(--surface);border-radius:12px;overflow:hidden}
.cell{padding:16px 20px 20px;display:flex;flex-direction:column;gap:8px;min-width:0}
.cell+.cell{border-left:1px solid var(--line)}
.cell h2{margin:0;font-weight:400;font-size:13px;line-height:20px;color:var(--muted)}
.state{display:inline-flex;align-items:center;gap:8px;font-weight:500;font-size:17px;line-height:24px}
.state::before{content:"";flex:none;width:8px;height:8px;border-radius:50%;background:var(--idle)}
.state[data-s=ok]::before{background:var(--ok)}.state[data-s=warn]::before{background:var(--warn)}.state[data-s=bad]::before{background:var(--bad)}
.cell p{margin:0;font-size:14px;line-height:20px;color:var(--fg2)}
@media (max-width:760px){.board{grid-template-columns:repeat(2,minmax(0,1fr))}.cell:nth-child(3){border-left:0}.cell:nth-child(n+3){border-top:1px solid var(--line)}}
@media (max-width:420px){.board{grid-template-columns:1fr}.cell+.cell{border-left:0;border-top:1px solid var(--line)}}
.wait{border:1px solid var(--line);background:var(--surface);border-radius:12px;padding:24px;display:flex;flex-direction:column;gap:16px}
.wait h2{margin:0;font-weight:400;font-size:13px;line-height:20px;color:var(--muted)}
.wait-num{margin:0;display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 12px}
.wait-num b{font-weight:500;font-size:56px;line-height:1;letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.wait-num span{font-size:16px;line-height:24px;color:var(--fg2)}
.tl{position:relative;padding:28px 0 44px}
.tl-bar{height:8px;border-radius:4px;background:var(--raised);box-shadow:inset 0 0 0 1px var(--line);overflow:hidden}
.tl-fill{height:100%;min-width:4px;background:var(--accent);border-radius:4px;transform-origin:left center}
.tl-mark{position:absolute;top:24px;height:16px;width:0}
.tl-mark::before{content:"";position:absolute;left:0;top:0;width:1px;height:16px;background:var(--fg2)}
.tl-mark span{position:absolute;top:20px;left:0;transform:translateX(-50%);white-space:nowrap;font-size:13px;line-height:20px;color:var(--fg2)}
.tl-mark[data-align=start] span{transform:none}
.tl-mark[data-align=end] span{transform:translateX(-100%)}
.tl-mark small{display:block;font:400 12px/16px var(--f-mono);color:var(--muted);font-variant-numeric:tabular-nums}
.tl-now::before{left:-1px;width:2px;background:var(--accent)}
.tl-now span{top:-24px;color:var(--fg);font-weight:500}
.tl-legend{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:4px}
.tl-legend li{display:flex;justify-content:space-between;gap:12px;font-size:14px;line-height:20px;color:var(--fg2)}
.tl-legend li span:last-child{font-family:var(--f-mono);font-size:13px;color:var(--muted);font-variant-numeric:tabular-nums}
.cmp{margin:0;font-size:14px;line-height:20px;color:var(--fg2);max-width:68ch}
@media (min-width:641px){.tl-legend{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}}
@media (max-width:640px){.wait{padding:20px}.wait-num b{font-size:44px}.tl{padding-bottom:8px}.tl-mark:not(.tl-now) span{display:none}}
@media (prefers-reduced-motion:no-preference){.tl-fill{animation:grow .6s var(--ease) both}@keyframes grow{from{transform:scaleX(0)}}}
.section{display:flex;flex-direction:column;gap:16px}
.feed-head{display:flex;flex-direction:column;gap:12px}
.section>h2,.feed-head h2{font-weight:500;font-size:24px;line-height:32px;letter-spacing:-.01em;margin:0;text-wrap:balance}
.feed-tools{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 24px}
.chips{display:flex;flex-wrap:wrap;gap:4px}
.chip{font:400 14px/20px var(--f-body);color:var(--fg2);background:transparent;border:1px solid transparent;border-radius:8px;height:32px;padding:0 12px;cursor:pointer;transition:background-color .15s var(--ease),color .15s var(--ease),border-color .15s var(--ease)}
.chip:hover{color:var(--fg)}
.chip[aria-pressed=true]{background:var(--raised);border-color:var(--line);color:var(--fg);font-weight:500}
.conf-key{margin:0;display:flex;flex-wrap:wrap;gap:4px 16px}
.conf{display:inline-flex;align-items:center;gap:4px;font:500 12px/16px var(--f-mono);color:var(--fg2);white-space:nowrap}
.conf i{width:6px;height:6px;border-radius:50%;box-shadow:inset 0 0 0 1px var(--fg2)}
.conf i:nth-child(3){margin-right:4px}
.conf[data-l="1"] i:nth-child(1),.conf[data-l="2"] i:nth-child(-n+2),.conf[data-l="3"] i{background:var(--fg2)}
.conf[data-l="3"]{color:var(--fg)}.conf[data-l="3"] i{background:var(--fg);box-shadow:none}
.feed{list-style:none;margin:0;padding:0;display:flex;flex-direction:column}
.post{display:grid;grid-template-columns:128px minmax(0,1fr);gap:20px;padding:20px 0;border-top:1px solid var(--line);scroll-margin-top:16px}
.post[hidden]{display:none}
.post article{min-width:0}
.when{font:400 13px/20px var(--f-mono);color:var(--muted);font-variant-numeric:tabular-nums}
.when strong{display:block;color:var(--fg);font-weight:500}
.pmeta{display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;margin-bottom:8px}
.topics{font:400 12px/16px var(--f-mono);color:var(--muted)}
.post h3{margin:0 0 8px;font-weight:600;font-size:18px;line-height:26px;letter-spacing:-.005em;text-wrap:balance}
.post p{margin:0 0 12px;max-width:66ch}
.src{font-size:14px;line-height:20px;color:var(--muted);display:flex;flex-wrap:wrap;gap:4px 12px}
.src a{color:var(--fg2);text-decoration-color:var(--line);text-decoration-thickness:1px;text-underline-offset:3px;transition:color .15s var(--ease),text-decoration-color .15s var(--ease)}
.src a:hover{color:var(--fg);text-decoration-color:currentColor}
@media (max-width:560px){.post{grid-template-columns:1fr;gap:4px}.when strong{display:inline;margin-right:8px}}
.empty{padding:24px 0;border-top:1px solid var(--line);color:var(--muted)}
.faq{display:flex;flex-direction:column;border-top:1px solid var(--line)}
.faq details{border-bottom:1px solid var(--line);padding:16px 0}
.faq summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;gap:16px;font-weight:500;font-size:16px;line-height:24px}
.faq summary::-webkit-details-marker{display:none}
.faq summary::after{content:"+";flex:none;font:400 18px/24px var(--f-mono);color:var(--muted);transition:transform .18s var(--ease)}
.faq details[open] summary::after{transform:rotate(45deg)}
.faq details p{margin:8px 0 0;max-width:68ch;color:var(--fg2)}
.warnbox{border:1px solid var(--line);border-radius:12px;padding:16px 20px;background:var(--surface);display:flex;flex-direction:column;gap:4px}
.warnbox strong{font-weight:600;font-size:15px;line-height:24px}
.warnbox p{margin:0;font-size:14px;line-height:22px;color:var(--fg2);max-width:70ch}
.foot{font-size:13px;line-height:20px;color:var(--muted);border-top:1px solid var(--line);padding-top:16px}
.foot p{margin:0;max-width:72ch}
"""

JS = r"""
(function(){
  var w=document.getElementById('wait'), L=w?w.getAttribute('data-launch').split('-').map(Number):[];
  var span=w?Number(w.getAttribute('data-span')):1, released=!!w&&w.getAttribute('data-pc')==='ok';
  var num=document.getElementById('waitNum'), lbl=document.getElementById('waitLbl');
  var fill=document.getElementById('tlFill'), now=document.getElementById('tlNow');
  function tick(){
    var n=new Date(), today=Date.UTC(n.getFullYear(),n.getMonth(),n.getDate());
    var d=Math.round((today-Date.UTC(L[0],L[1]-1,L[2]))/86400000);
    if(d<0){num.textContent=-d;lbl.textContent=(d===-1?'Tag':'Tage')+' bis zum Konsolen-Start';}
    else if(d===0){num.textContent='Heute';lbl.textContent='erscheint GTA 6 auf Konsole';}
    else{num.textContent=d;lbl.textContent=(d===1?'Tag':'Tage')+' seit dem Konsolen-Start'+(released?'':', ohne PC\u2011Version');}
    var p=Math.max(0,Math.min(100,d/span*100)).toFixed(2)+'%';
    fill.style.width=p; now.style.left=p; now.setAttribute('data-align',parseFloat(p)>80?'end':'start');
  }
  if(w&&num&&lbl&&fill&&now){tick(); setInterval(tick,60000);}
  var chips=[].slice.call(document.querySelectorAll('.chip')), posts=[].slice.call(document.querySelectorAll('.post'));
  var empty=document.getElementById('emptyFilter');
  function apply(t){
    var shown=0;
    chips.forEach(function(c){c.setAttribute('aria-pressed',String(c.getAttribute('data-tag')===t));});
    posts.forEach(function(p){var ok=t==='Alle'||(' '+p.getAttribute('data-tags')+' ').indexOf(' '+t+' ')>-1;p.hidden=!ok;if(ok)shown++;});
    empty.hidden=shown>0;
  }
  var start='Alle'; try{var s=localStorage.getItem('gta6-filter'); if(s&&chips.some(function(c){return c.getAttribute('data-tag')===s;}))start=s;}catch(e){}
  apply(start);
  chips.forEach(function(c){c.addEventListener('click',function(){var t=c.getAttribute('data-tag');apply(t);try{localStorage.setItem('gta6-filter',t);}catch(e){}});});
})();
"""


def build():
    t = json.loads(DATA.read_text(encoding="utf-8"))
    validate(t)
    site = t["siteUrl"]
    posts = sorted(t["posts"], key=lambda p: p["ts"], reverse=True)
    upd_day, upd_time = fmt(t["updatedAt"])

    def cell(title, v):
        return (f'<div class="cell"><h2>{e(title)}</h2>'
                f'<span class="state" data-s="{e(v["state"])}">{e(v["label"])}</span>'
                f'<p>{e(v["note"])}</p></div>')

    board = "".join([cell("PC-Version", t["status"]["pc"]), cell("PC-Termin", t["status"]["date"]),
                     cell("Kopierschutz", t["status"]["drm"]), cell("Crack-Status", t["status"]["crack"])])

    items = []
    for p in posts:
        day, time = fmt(p["ts"])
        meta = ""
        if p.get("confidence"):
            meta += conf_html(p["confidence"], conf_level(p["confidence"]))
        if p["tags"]:
            meta += f'<span class="topics">{e(" · ".join(p["tags"]))}</span>'
        src = ""
        links = [f'<a href="{e(s["url"])}" target="_blank" rel="noopener noreferrer nofollow">{e(s["label"])}</a>'
                 for s in p.get("sources", []) if safe_url(s["url"])]
        if links:
            src = '<div class="src">Quellen:' + "".join(links) + "</div>"
        items.append(
            f'<li class="post" id="{e(p["id"])}" data-tags="{e(" ".join(p["tags"]))}">'
            f'<div class="when"><strong>{e(day)}</strong>{e(time)}</div>'
            f'<article><div class="pmeta">{meta}</div>'
            f'<h3>{e(p["title"])}</h3><p>{e(p["body"])}</p>{src}</article></li>')
    feed = "".join(items) + '<li class="empty" id="emptyFilter" hidden>Zu diesem Thema gibt es noch keinen Eintrag.</li>'

    chips = "".join(f'<button type="button" class="chip" data-tag="{e(x)}" aria-pressed="{"true" if x == "Alle" else "false"}">{e(x)}</button>' for x in TAGS)
    conf_key = "".join(conf_html(label, level) for label, level in CONF_LEVELS)
    faq = "".join(f'<details><summary>{e(f["q"])}</summary><p>{e(f["a"])}</p></details>' for f in t["faq"])
    wait = timeline(t["consoleLaunch"], t["status"]["pc"]["state"])

    ld = json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "@id": site + "#website", "name": "GTA 6 PC Crack Tracker", "url": site, "inLanguage": "de"},
            {"@type": "LiveBlogPosting", "@id": site + "#liveblog", "headline": TITLE, "description": DESC, "url": site,
             "inLanguage": "de", "datePublished": "2026-11-18", "dateModified": t["updatedAt"], "coverageStartTime": "2023-12-05",
             "author": {"@type": "Organization", "name": "GTA 6 PC Crack Tracker", "url": site},
             "publisher": {"@type": "Organization", "name": "GTA 6 PC Crack Tracker", "url": site},
             "image": site + "og.png",
             "about": {"@type": "VideoGame", "name": "Grand Theft Auto VI", "publisher": {"@type": "Organization", "name": "Rockstar Games"}},
             "liveBlogUpdate": [{"@type": "BlogPosting", "headline": p["title"], "articleBody": p["body"],
                                 "datePublished": p["ts"], "url": site + "#" + p["id"]} for p in posts]},
            {"@type": "FAQPage", "@id": site + "#faq", "mainEntity": [
                {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in t["faq"]]},
        ],
    }, ensure_ascii=False).replace("<", "\\u003c")

    verify = "".join(f'<meta name="google-site-verification" content="{e(v)}">' for v in t.get("googleVerification", []))

    page = f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(TITLE)}</title>
<meta name="description" content="{e(DESC)}">
<meta name="robots" content="index, follow, max-image-preview:large">
{verify}
<link rel="canonical" href="{e(site)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="de_DE">
<meta property="og:site_name" content="GTA 6 PC Crack Tracker">
<meta property="og:title" content="{e(TITLE)}">
<meta property="og:description" content="{e(DESC)}">
<meta property="og:url" content="{e(site)}">
<meta property="og:image" content="{e(site)}og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(TITLE)}">
<meta name="twitter:description" content="{e(DESC)}">
<meta name="twitter:image" content="{e(site)}og.png">
<meta name="theme-color" content="#fafafa" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#141415" media="(prefers-color-scheme: dark)">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>{CSS}</style>
<script type="application/ld+json">{ld}</script>
</head>
<body>
<main class="wrap">
<header class="top">
<p class="kicker">Live-Blog · zuletzt aktualisiert {e(upd_day)}{(", " + e(upd_time)) if upd_time else ""}</p>
<h1>GTA 6 PC Crack-Tracker</h1>
<p class="lede">Gibt es GTA 6 für PC, welcher Kopierschutz steckt drin, und ist es schon geknackt? Der aktuelle Stand mit Quellen, die neueste Meldung oben. Download-Links gibt es hier keine.</p>
</header>
<section class="board" aria-label="Aktueller Status von GTA 6 auf PC">{board}</section>
{wait}
<section class="section" aria-labelledby="feed-title">
<div class="feed-head"><h2 id="feed-title">Live-Feed: GTA 6 PC, DRM und Crack-News</h2><div class="feed-tools"><div class="chips" role="group" aria-label="Nach Thema filtern">{chips}</div><p class="conf-key" aria-label="Einstufung der Meldungen">{conf_key}</p></div></div>
<ol class="feed">{feed}</ol>
</section>
<section class="section" aria-labelledby="faq-title">
<h2 id="faq-title">Häufige Fragen zu GTA 6 auf PC</h2>
<div class="faq">{faq}</div>
</section>
<aside class="warnbox"><strong>Vorsicht vor „GTA 6 PC Download“-Seiten</strong><p>Solange Rockstar keine PC-Version veröffentlicht hat, gibt es keinen echten PC-Build und damit auch keinen Crack. Seiten, Videos oder GitHub-Projekte, die einen „geleakten“ oder „gecrackten“ PC-Download anbieten und verlangen, den Virenschutz abzuschalten, verteilen fast immer Schadsoftware.</p></aside>
<footer class="foot"><p>Inoffizieller Fan-Tracker ohne Verbindung zu Rockstar Games oder Take-Two Interactive. Grand Theft Auto ist eine Marke von Take-Two Interactive. Hier stehen nur Nachrichten und Status, keine Downloads und keine Anleitungen.</p></footer>
</main>
<script>{JS}</script>
</body>
</html>
"""
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(page, encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {site}sitemap.xml\n", encoding="utf-8")
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url>\n    <loc>{e(site)}</loc>\n    <lastmod>{t['updatedAt'][:10]}</lastmod>\n"
        "    <changefreq>daily</changefreq>\n    <priority>1.0</priority>\n  </url>\n</urlset>\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"OK: {len(posts)} Einträge, Stand {t['updatedAt']}, {site}")


if __name__ == "__main__":
    build()
