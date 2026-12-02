"""Baut die statische Tracker-Seite aus data/tracker.json nach docs/.

Aufruf:  python build.py
Danach docs/ committen und pushen, GitHub Pages liefert docs/ aus.
"""
import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "tracker.json"
OUT = ROOT / "docs"
CHECKER = ROOT / "checker.js"

TITLE = "GTA 6 PC Crack Tracker: PC-Version, DRM und Crack-Status"
DESC = ("Gibt es GTA 6 für PC, ist es gecrackt, und wie weit sind inoffizielle Ports wie Mandy und Leonida? "
        "Der aktuelle Stand mit Originalquellen.")
TAGS = ["Alle", "PC-Version", "DRM", "Szene", "Rockstar", "Gerücht"]
STATES = {"ok", "warn", "bad", "idle"}
ID_RE = re.compile(r"^[a-z0-9-]{1,80}$")

# Einstufung einer Meldung: Stufe 1 bis 3 der Punktskala
CONF_LEVELS = [("Gerücht", 1), ("Bericht", 2), ("Bestätigt", 3)]

# Inoffizielle Ports: Stufen von "Programm startet" bis "komplett durchspielbar", 0 = nicht belegt
STAGES = ["Startet", "Menü", "Spielwelt", "Stabile 30 fps", "Durch\u00adspielbar"]
PORT_STATES = {"aktiv": "Aktiv", "gesperrt": "Gesperrt", "offline": "Offline"}
# Links dürfen nie direkt auf Dateien zeigen (geprüft wird nur der Pfad, nicht die Domain)
DOWNLOAD_RE = re.compile(r"/(?:releases|archive|downloads?|zipball|tarball|raw)(?:/|$)|\.(?:torrent|zip|7z|rar|exe|msi|iso|apk|tar|gz)$", re.I)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
LINK_KINDS = ("original", "projekt", "tracker", "bericht")
REPO_RE = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
RESERVED_IDS = {"ports", "quellen", "wait", "feed", "fragen", "pruefen"}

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


def links_html(items):
    return "".join(f'<a href="{e(s["url"])}" target="_blank" rel="noopener noreferrer nofollow">{e(s["label"])}</a>'
                   for s in items if safe_url(s["url"]))


def sources_html(sources):
    """Originalquellen (primary) und Berichte getrennt ausgeben."""
    rows = [("Original", [s for s in sources if s.get("primary")]),
            ("Berichte", [s for s in sources if not s.get("primary")])]
    return "".join(f'<div class="src"><span>{label}:</span>{links_html(items)}</div>' for label, items in rows if items)


def need(obj, where, *keys):
    for k in keys:
        assert isinstance(obj.get(k), str) and obj[k].strip(), f"{where}: Feld {k} fehlt oder ist leer"


def check_date(value, where):
    try:
        assert DATE_RE.fullmatch(value)
        date.fromisoformat(value)
    except (AssertionError, ValueError, TypeError):
        raise AssertionError(f"{where}: Datum muss JJJJ-MM-TT sein") from None


def check_link(s, where):
    need(s, where, "label", "url")
    assert safe_url(s["url"]), f"{where}: ungültige URL {s['url']}"
    assert not DOWNLOAD_RE.search(urlsplit(s["url"]).path), f"{where}: Link zeigt auf einen Download, nicht erlaubt: {s['url']}"


def validate_ports(ports):
    need(ports, "ports", "label", "note", "intro")
    check_date(ports.get("asOf"), "ports.asOf")
    assert ports.get("projects"), "ports.projects darf nicht leer sein"
    ids = set()
    for p in ports["projects"]:
        where = f"Port {p.get('id')}"
        need(p, where, "id", "name", "fps", "evidence", "body")
        assert ID_RE.match(p["id"]) and p["id"] not in ids, f"{where}: id ungültig oder doppelt"
        ids.add(p["id"])
        assert p.get("state") in PORT_STATES, f"{where}: state muss aktiv, gesperrt oder offline sein"
        assert type(p.get("stage")) is int and 0 <= p["stage"] <= len(STAGES), f"{where}: stage muss 0 bis {len(STAGES)} sein"
        check_date(p.get("asOf"), where)
        sources = p.get("sources") or []
        for s in sources:
            check_link(s, where)
        assert p["stage"] == 0 or any(s.get("primary") for s in sources), f"{where}: Originalquelle (primary) fehlt"
    for d in ports.get("takedowns", []):
        where = f"Sperrung {d.get('target')}"
        need(d, where, "target", "repos")
        check_date(d.get("date"), where)
        check_link(d, where)
        assert REPO_RE.fullmatch(d.get("repo", "")), f"{where}: repo muss konto/projekt sein"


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
        assert p["id"] not in RESERVED_IDS and not p["id"].startswith("port-"), f"id {p['id']} ist für die Seite reserviert"
        ids.add(p["id"])
        for tag in p["tags"]:
            assert tag in TAGS[1:], f"unbekannter Tag {tag} in {p['id']}"
        for s in p.get("sources", []):
            check_link(s, f"Post {p['id']}")
    assert "ports" in t and "press" in t and "tips" in t, "Abschnitt ports, press oder tips fehlt"
    validate_ports(t["ports"])
    for group in t["press"]:
        need(group, "press", "title")
        for s in group["links"]:
            check_link(s, f"press {group['title']}")
            need(s, f"press {group['title']}", "note")
            assert s.get("kind", "original") in LINK_KINDS, f"press {group['title']}: kind muss {', '.join(LINK_KINDS)} sein"
    for tip in t["tips"]:
        need(tip, "tips", "title", "text")
        for s in tip["links"]:
            check_link(s, f"tips {tip['title']}")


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


def stage_name(stage):
    return STAGES[stage - 1] if stage else "Nicht belegt"


def ladder_html(stage, labels=False):
    steps = []
    for i, name in enumerate(STAGES):
        on = " data-on" if i < stage else ""
        steps.append(f"<li{on}>" + (f"<span>{e(name)}</span>" if labels else "") + "</li>")
    return f'<ol class="ladder" aria-hidden="true">{"".join(steps)}</ol>'


def stage_sr(stage):
    return f"Stufe {stage} von {len(STAGES)}: " if stage else ""


def port_cell(ports):
    stage = max((p["stage"] for p in ports["projects"] if p["state"] == "aktiv"), default=0)
    return (f'<div class="cell cell-port"><h2>Inoffizieller PC-Port</h2>'
            f'<div class="cell-port-scale"><p class="sr">{stage_sr(stage)}{e(stage_name(stage))}</p>'
            f'{ladder_html(stage, labels=True)}</div>'
            f'<div class="cell-port-text"><span class="state" data-s="warn">{e(ports["label"])}</span>'
            f'<p>{e(ports["note"])} <a href="#ports">Alle Projekte</a></p></div></div>')


def port_item(p):
    day, _ = fmt(p["asOf"])
    dot = "ok" if p["state"] == "aktiv" else "bad"
    return (f'<li class="port" id="port-{e(p["id"])}" data-state="{e(p["state"])}"><div class="port-side"><h4>{e(p["name"])}</h4>'
            f'<span class="state" data-s="{dot}">{PORT_STATES[p["state"]]}</span></div>'
            f'<article><div class="port-stage">{ladder_html(p["stage"])}'
            f'<span><span class="sr">{stage_sr(p["stage"])}</span>{e(stage_name(p["stage"]))}</span></div>'
            f'<dl class="port-facts"><div><dt>Leistung</dt><dd>{e(p["fps"])}</dd></div>'
            f'<div><dt>Beleg</dt><dd>{e(p["evidence"])}, {e(day)}</dd></div></dl>'
            f'<p>{e(p["body"])}</p>{sources_html(p["sources"])}</article></li>')


def ports_section(ports):
    day, _ = fmt(ports["asOf"])
    groups = [("Aktive Projekte", [p for p in ports["projects"] if p["state"] == "aktiv"]),
              ("Gesperrt oder offline", [p for p in ports["projects"] if p["state"] != "aktiv"])]
    lists = "".join(f'<h3 class="sub">{title}</h3><ol class="ports">{"".join(port_item(p) for p in items)}</ol>'
                    for title, items in groups if items)
    rows = "".join(f'<tr><td>{e(fmt(d["date"])[0])}</td><td>{e(d["target"])}</td><td>{e(d["repos"])}</td>'
                   f'<td><a href="{e(d["url"])}" target="_blank" rel="noopener noreferrer nofollow">{e(d["label"])}'
                   f'<span class="sr"> zu {e(d["target"])}</span></a></td></tr>' for d in ports["takedowns"])
    return (f'<section class="section" id="ports" aria-labelledby="ports-title">'
            f'<h2 id="ports-title">Wie weit sind die inoffiziellen PC-Ports?</h2>'
            f'<p class="intro">{e(ports["intro"])} Stand der Übersicht: {e(day)}.</p>{lists}'
            f'<h3 class="sub">Sperrungen durch Take-Two im Original</h3>'
            f'<div class="scroll" tabindex="0" role="region" aria-label="Tabelle der DMCA-Meldungen"><table><thead><tr>'
            f'<th scope="col">Datum</th><th scope="col">Projekt</th><th scope="col">Gesperrte Repos</th>'
            f'<th scope="col">Original</th></tr></thead><tbody>{rows}</tbody></table></div></section>')


def checker_data(t):
    """Alle verlinkten Quellen für den Prüfer. Leak- und Download-Seiten kommen hier nie hinein."""
    out = []

    def add(s, kind, context=""):
        out.append({"url": s["url"], "label": s["label"], "kind": kind, "context": context})

    trackers = {s["url"].rstrip("/") for g in t["press"] for s in g["links"] if s.get("kind") == "tracker"}
    for g in t["press"]:
        for s in g["links"]:
            if s.get("kind") != "projekt":
                add(s, s.get("kind", "original"))
    for p in t["ports"]["projects"]:
        for s in p["sources"]:
            if not s.get("primary"):
                add(s, "tracker" if s["url"].rstrip("/") in trackers else "bericht")
            elif "/github/dmca/" in s["url"]:
                add(s, "original")
            else:
                add(s, "projekt", p["name"])
    for d in t["ports"]["takedowns"]:
        add({"url": d["url"], "label": f"Meldung von Take-Two zu {d['target']}"}, "original")
    for p in t["posts"]:
        for s in p.get("sources", []):
            add(s, "original" if s.get("primary") else "bericht")
    for g in t["press"]:
        for s in g["links"]:
            if s.get("kind") == "projekt":
                add(s, "projekt", s["label"].removesuffix(" auf GitHub"))
    blocked = [{"repo": d["repo"], "target": d["target"], "date": fmt(d["date"])[0], "url": d["url"]} for d in t["ports"]["takedowns"]]
    data = {"checked": fmt(t["ports"]["asOf"])[0], "sources": out, "blocked": blocked}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\u003c")


def checker_section(t):
    tips = "".join(f'<div><h3>{e(x["title"])}</h3><p>{e(x["text"])}</p><div class="src">{links_html(x["links"])}</div></div>' for x in t["tips"])
    return (f'<section class="section" id="pruefen" aria-labelledby="check-title"><h2 id="check-title">Ist diese Quelle echt?</h2>'
            f'<p class="intro">Füge eine Adresse ein, und der Prüfer sagt dir, ob sie hier als Originalquelle, als Bericht oder als gesperrtes '
            f'Projekt bekannt ist. Er ruft die Adresse nicht auf und sendet deine Eingabe nirgendwohin.</p>'
            f'<form class="check" id="checkForm" novalidate hidden><label for="checkUrl">Adresse der Seite</label>'
            f'<div class="check-row"><input id="checkUrl" type="text" inputmode="url" autocomplete="off" autocapitalize="none" spellcheck="false" '
            f'placeholder="github.com/ProjectLeonida/mandy" aria-describedby="checkOut"><button type="submit">Quelle prüfen</button></div></form>'
            f'<noscript><p class="intro">Der Prüfer braucht JavaScript. Alle geprüften Quellen stehen auch weiter unten als Liste.</p></noscript>'
            f'<div class="check-out" id="checkOut" role="status" aria-live="polite"></div>'
            f'<div class="tips">{tips}</div>'
            f'<script type="application/json" id="checkData">{checker_data(t)}</script></section>')


def press_section(groups):
    cols = "".join(f'<div><h3>{e(g["title"])}</h3><ul>' + "".join(
        f'<li>{links_html([s])}<span>{e(s["note"])}</span></li>' for s in g["links"]) + "</ul></div>" for g in groups)
    return (f'<section class="section" id="quellen" aria-labelledby="press-title">'
            f'<h2 id="press-title">Originalquellen für die Presse</h2>'
            f'<p class="intro">Die wichtigsten Primärquellen gesammelt. Zu gestohlenen Spieldateien, Crack-Gruppen und '
            f'Downloads verlinkt diese Seite bewusst nichts, dort stehen nur Presseberichte.</p>'
            f'<div class="press">{cols}</div></section>')


CSS = r"""
:root{--bg:#1a1026;--surface:#241734;--raised:#34224a;--fg:#fff1de;--fg2:#d9c5d6;--muted:#ab95b6;--line:rgba(255,241,222,.13);--accent:#ff7fb2;--star:#ffbe55;--ok:#62d6a4;--warn:#ffbe55;--bad:#ff6b6b;--idle:#9a85a8;--f-body:"Sofia Sans",system-ui,-apple-system,"Segoe UI",sans-serif;--f-poster:"Sofia Sans Extra Condensed","Arial Narrow",Impact,sans-serif;--ease:cubic-bezier(.22,1,.36,1);--star-shape:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M12 2.6l2.8 6.1 6.6.8-4.9 4.5 1.3 6.6L12 17.3l-5.8 3.3 1.3-6.6L2.6 9.5l6.6-.8z' stroke='%23000' stroke-width='1.6' stroke-linejoin='round'/%3E%3C/svg%3E");color-scheme:dark}
*,*::before,*::after{box-sizing:border-box}
html{background:var(--bg);scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;position:relative;color:var(--fg);background:var(--bg);font-family:var(--f-body);font-size:17px;line-height:1.6;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration-thickness:1px;text-underline-offset:3px;text-decoration-color:rgba(255,241,222,.4);transition:color .15s var(--ease),text-decoration-color .15s var(--ease)}
a:hover{color:var(--accent);text-decoration-color:currentColor}
:focus-visible{outline:2px solid var(--star);outline-offset:3px;border-radius:4px}
.sr{position:absolute;width:1px;height:1px;margin:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.scene{position:absolute;inset:0 0 auto;height:clamp(680px,104svh,1080px);overflow:hidden;z-index:0}
.scene img{display:block;width:100%;height:100%;object-fit:cover;object-position:50% 60%}
.scene::after{content:"";position:absolute;inset:0;background:linear-gradient(to bottom,transparent 68%,var(--bg) 100%),linear-gradient(to right,rgba(38,16,62,.72),rgba(38,16,62,.34) 38%,transparent 62%)}
.wrap{position:relative;z-index:1;max-width:1152px;margin:0 auto;padding-block:24px 72px;padding-left:max(20px,env(safe-area-inset-left,0px));padding-right:max(20px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:96px}
header.top{min-height:clamp(480px,66svh,720px);display:flex;flex-direction:column;margin-bottom:-96px}
.nav{display:flex;flex-wrap:wrap;gap:4px 28px;font-weight:600;font-size:16px;line-height:24px}
.nav a{padding:8px 0;text-decoration:none}
.nav a:hover{color:var(--fg);text-decoration:underline;text-decoration-color:currentColor}
.title{margin-top:clamp(32px,8svh,88px);display:flex;flex-direction:column;gap:20px}
h1,.section>h2,.feed-head h2,.wait h2{font-family:var(--f-poster);font-weight:900;text-transform:uppercase;margin:0;text-wrap:balance}
h1{font-size:clamp(68px,11.6vw,152px);line-height:.82;letter-spacing:-.012em}
h1 span{display:block}
.lede{margin:0;font-size:20px;line-height:30px;max-width:33rem}
.upd{margin:0;font-size:15px;line-height:24px;font-variant-numeric:tabular-nums}
.board{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) minmax(0,1fr);background:var(--surface);border-radius:16px;box-shadow:0 24px 56px rgba(16,6,28,.45);overflow:hidden}
.cell{padding:24px;display:flex;flex-direction:column;gap:4px;min-width:0;border-left:1px solid var(--line)}
.cell:nth-child(n+4){border-top:1px solid var(--line)}
.cell h2{margin:0;font-weight:500;font-size:15px;line-height:20px;color:var(--muted)}
.state{display:inline-flex;align-items:baseline;gap:8px;font-weight:700;font-size:19px;line-height:28px}
.state::before{content:"";flex:none;width:9px;height:9px;border-radius:50%;background:var(--idle);transform:translateY(-1px)}
.state[data-s=ok]::before{background:var(--ok)}.state[data-s=warn]::before{background:var(--warn)}.state[data-s=bad]::before{background:var(--bad)}
.cell p{margin:0;font-size:15px;line-height:22px;color:var(--fg2)}
.board .cell-port{grid-row:span 2;border-left:0;padding:28px;gap:16px}
.cell-port-text{display:flex;flex-direction:column;gap:8px;margin-top:8px}
.cell-port .state{font-family:var(--f-poster);font-weight:800;font-size:38px;line-height:38px}
.cell-port .state::before{display:none}
.cell-port p{font-size:16px;line-height:24px}
.cell-port a{white-space:nowrap}
.cell-port-scale{position:relative;min-width:0}
.ladder{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
.ladder li{min-width:0}
.ladder li::before{content:"";display:block;width:100%;max-width:52px;aspect-ratio:1;background:rgba(255,241,222,.15);-webkit-mask:var(--star-shape) center/contain no-repeat;mask:var(--star-shape) center/contain no-repeat}
.ladder li[data-on]::before{background:var(--star)}
.ladder span{display:block;margin-top:8px;font-size:14px;line-height:18px;color:var(--muted)}
.ladder li[data-on] span{color:var(--fg)}
@media (prefers-reduced-motion:no-preference){.cell-port .ladder li[data-on]::before{animation:star .42s var(--ease) both}.cell-port .ladder li:nth-child(1)::before{animation-delay:.25s}.cell-port .ladder li:nth-child(2)::before{animation-delay:.4s}.cell-port .ladder li:nth-child(3)::before{animation-delay:.55s}.cell-port .ladder li:nth-child(4)::before{animation-delay:.7s}.cell-port .ladder li:nth-child(5)::before{animation-delay:.85s}@keyframes star{from{transform:scale(.6)}}}
@media (max-width:960px){.board{grid-template-columns:repeat(2,minmax(0,1fr))}.board .cell-port{grid-column:1/-1;grid-row:auto}.cell:nth-child(n+2){border-top:1px solid var(--line)}.cell:nth-child(even){border-left:0}}
@media (max-width:480px){.cell{padding:20px 16px}.board .cell-port{padding:24px 20px}.cell-port .state{font-size:34px;line-height:34px}.ladder span{font-size:12px;line-height:16px}.ladder{gap:6px}}
@media (max-width:360px){.board{grid-template-columns:1fr}.cell{border-left:0}}
.section{display:flex;flex-direction:column;gap:20px}
#ports,#pruefen,#quellen,#feed,#fragen,.port,.post{scroll-margin-top:24px}
.section>h2,.feed-head h2,.wait h2{font-size:clamp(42px,6vw,68px);line-height:.92}
.intro{margin:0;max-width:66ch;color:var(--fg2)}
.sub{margin:32px 0 0;font-weight:700;font-size:19px;line-height:28px}
.ports{list-style:none;margin:0;padding:0}
.port{display:grid;grid-template-columns:264px minmax(0,1fr);gap:8px 40px;padding:32px 0;border-top:1px solid var(--line)}
.port article{min-width:0}
.port-side{display:flex;flex-direction:column;gap:8px;min-width:0}
.port h4{margin:0;font-family:var(--f-poster);font-weight:800;font-size:38px;line-height:36px;overflow-wrap:break-word}
.port .state{font-weight:500;font-size:15px;line-height:20px;color:var(--fg2)}
.port-stage{position:relative;display:flex;align-items:center;flex-wrap:wrap;gap:4px 14px;font-weight:700;font-size:19px;line-height:28px}
.port-stage .ladder{width:152px;flex:none;gap:4px}
.port[data-state=gesperrt] h4,.port[data-state=offline] h4{color:var(--muted)}
.port[data-state=gesperrt] .ladder li[data-on]::before,.port[data-state=offline] .ladder li[data-on]::before{background:var(--idle)}
.port-facts{margin:12px 0;display:flex;flex-direction:column;gap:4px;font-size:16px;line-height:24px}
.port-facts div{display:flex;gap:12px}
.port-facts dt{flex:none;width:72px;color:var(--muted)}
.port-facts dd{margin:0;min-width:0}
.port article>p{margin:0 0 12px;max-width:66ch;color:var(--fg2)}
.src{font-size:15px;line-height:22px;color:var(--muted);display:flex;flex-wrap:wrap;gap:4px 14px}
.src+.src{margin-top:4px}
.src>span{width:72px;margin-right:-2px}
.src a{color:var(--fg)}
.src a:hover{color:var(--accent)}
@media (max-width:760px){.port{grid-template-columns:1fr;padding:28px 0}.port-side{flex-direction:row;flex-wrap:wrap;align-items:baseline;gap:4px 16px}}
.scroll{position:relative;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:16px;line-height:24px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:8px 16px 8px 0;border-top:1px solid var(--line);white-space:nowrap}
th{border-top:0;font-weight:500;color:var(--muted);vertical-align:bottom}
@media (max-width:480px){table{font-size:14px}th,td{padding-right:8px}th{white-space:normal}th:last-child,td:last-child{padding-right:0}}
.wait{display:grid;grid-template-columns:minmax(0,1fr);gap:32px}
.wait-num{margin:0;display:flex;flex-wrap:wrap;align-items:flex-end;gap:4px 20px}
.wait-num b{font-family:var(--f-poster);font-weight:900;font-size:clamp(120px,17vw,208px);line-height:.76;color:var(--accent);font-variant-numeric:tabular-nums}
.wait-num span{font-size:20px;line-height:28px;max-width:15rem}
.tl{position:relative;padding:36px 0 52px}
.tl-bar{height:8px;border-radius:4px;background:var(--raised);overflow:hidden}
.tl-fill{height:100%;min-width:4px;background:var(--accent)}
.tl-mark{position:absolute;top:32px;height:16px;width:0}
.tl-mark::before{content:"";position:absolute;left:0;top:0;width:2px;height:16px;background:var(--fg2)}
.tl-mark span{position:absolute;top:24px;left:0;transform:translateX(-50%);white-space:nowrap;font-size:15px;line-height:20px;color:var(--fg2)}
.tl-mark[data-align=start] span{transform:none}
.tl-mark[data-align=end] span{transform:translateX(-100%)}
.tl-mark small{display:block;font-size:14px;line-height:20px;color:var(--muted);font-variant-numeric:tabular-nums}
.tl-now::before{background:var(--star)}
.tl-now span{top:-28px;color:var(--star);font-weight:700}
.tl-legend{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:4px}
.tl-legend li{display:flex;justify-content:space-between;gap:12px;font-size:16px;line-height:24px;color:var(--fg2)}
.tl-legend li span:last-child{color:var(--muted);font-variant-numeric:tabular-nums}
.cmp{margin:0;color:var(--fg2);max-width:66ch}
@media (min-width:641px){.tl-legend{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}}
@media (max-width:640px){.tl{padding-bottom:8px}.tl-mark:not(.tl-now) span{display:none}}
.feed-head{display:flex;flex-direction:column;gap:20px}
.feed-tools{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px 24px}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{font:600 16px/24px var(--f-body);color:var(--fg2);background:var(--surface);border:0;border-radius:8px;min-height:40px;padding:8px 16px;cursor:pointer;transition:background-color .15s var(--ease),color .15s var(--ease)}
.chip:hover{background:var(--raised);color:var(--fg)}
.chip[aria-pressed=true]{background:var(--fg);color:var(--bg)}
.conf-key{margin:0;display:flex;flex-wrap:wrap;gap:4px 20px}
.conf{display:inline-flex;align-items:center;gap:4px;font-weight:600;font-size:15px;line-height:20px;color:var(--fg2);white-space:nowrap}
.conf i{width:7px;height:7px;border-radius:50%;box-shadow:inset 0 0 0 1px var(--fg2)}
.conf i:nth-child(3){margin-right:4px}
.conf[data-l="1"] i:nth-child(1),.conf[data-l="2"] i:nth-child(-n+2),.conf[data-l="3"] i{background:var(--fg2)}
.conf[data-l="3"]{color:var(--ok)}.conf[data-l="3"] i{background:var(--ok);box-shadow:none}
.feed{list-style:none;margin:0;padding:0}
.post{display:grid;grid-template-columns:264px minmax(0,1fr);gap:8px 40px;padding:28px 0;border-top:1px solid var(--line)}
.post[hidden]{display:none}
.post article{min-width:0}
.when{font-size:16px;line-height:24px;color:var(--muted);font-variant-numeric:tabular-nums}
.when strong{display:block;color:var(--fg);font-weight:600}
.pmeta{display:flex;flex-wrap:wrap;align-items:center;gap:4px 16px;margin-bottom:8px}
.topics{font-size:15px;line-height:20px;color:var(--muted)}
.post h3{margin:0 0 8px;font-family:var(--f-poster);font-weight:800;font-size:32px;line-height:32px;text-wrap:balance}
.post p{margin:0 0 12px;max-width:66ch;color:var(--fg2)}
@media (max-width:760px){.post{grid-template-columns:1fr}.when strong{display:inline;margin-right:8px}}
.empty{padding:24px 0;border-top:1px solid var(--line);color:var(--muted)}
.check label{display:block;margin-bottom:8px;font-weight:600}
.check-row{display:flex;gap:12px}
.check input{flex:1;min-width:0;height:56px;padding:0 20px;border:1px solid var(--idle);border-radius:8px;background:var(--surface);color:var(--fg);font:500 18px/24px var(--f-body)}
.check input::placeholder{color:var(--muted);opacity:1}
.check input[aria-invalid=true]{border-color:var(--bad)}
.check button{flex:none;height:56px;padding:0 28px;border:0;border-radius:8px;background:var(--star);color:#2a1638;font:700 18px/24px var(--f-body);cursor:pointer;transition:background-color .15s var(--ease)}
.check button:hover{background:#ffd081}
.check-out:empty{display:none}
.check-out{--tone:var(--idle);display:flex;flex-direction:column;align-items:flex-start;gap:8px;padding:24px 28px;border-radius:16px;background:var(--surface);border:2px solid var(--tone);overflow-wrap:anywhere}
.check-out[data-level=ok]{--tone:var(--ok)}.check-out[data-level=known]{--tone:var(--fg2)}.check-out[data-level=warn]{--tone:var(--warn)}.check-out[data-level=bad],.check-out[data-level=error]{--tone:var(--bad)}
.check-out strong{font-family:var(--f-poster);font-weight:800;font-size:32px;line-height:34px;color:var(--tone)}
.check-out p{margin:0;max-width:66ch}
.tips{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:32px 40px;margin-top:20px}
.tips h3{margin:0 0 4px;font-weight:700;font-size:19px;line-height:28px}
.tips p{margin:0 0 12px;max-width:60ch;color:var(--fg2)}
@media (max-width:760px){.tips{grid-template-columns:1fr}}
@media (max-width:560px){.check-row{flex-direction:column}.check input{flex:none;width:100%}.check-out{padding:20px}}
.press{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:32px 40px;margin-top:12px}
.press h3{margin:0 0 12px;font-weight:700;font-size:19px;line-height:28px}
.press ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:16px;font-size:16px;line-height:24px}
.press a{font-weight:600}
.press li span{display:block;font-size:15px;line-height:22px;color:var(--muted)}
@media (max-width:760px){.press{grid-template-columns:1fr}}
.faq{border-top:1px solid var(--line)}
.faq details{border-bottom:1px solid var(--line)}
.faq summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;gap:16px;padding:20px 0;font-weight:700;font-size:19px;line-height:28px;transition:color .15s var(--ease)}
.faq summary:hover{color:var(--accent)}
.faq summary::-webkit-details-marker{display:none}
.faq summary::after{content:"+";flex:none;font-weight:500;font-size:24px;line-height:28px;color:var(--accent);transition:transform .18s var(--ease)}
.faq details[open] summary::after{transform:rotate(45deg)}
.faq details p{margin:0 0 24px;max-width:66ch;color:var(--fg2)}
.warnbox{border-radius:16px;padding:28px;background:var(--surface);display:flex;flex-direction:column;gap:8px}
.warnbox strong{font-family:var(--f-poster);font-weight:800;font-size:32px;line-height:32px;color:var(--star)}
.warnbox p{margin:0;color:var(--fg2);max-width:70ch}
.foot{font-size:15px;line-height:24px;color:var(--muted)}
.foot p{margin:0;max-width:76ch}
@media (max-width:760px){.wrap{gap:72px}header.top{margin-bottom:-72px;min-height:clamp(480px,68svh,620px)}.lede{font-size:18px;line-height:27px}.scene::after{background:linear-gradient(to bottom,rgba(38,16,62,.5),rgba(38,16,62,.42) 46%,transparent 62%,transparent 70%,var(--bg) 100%)}.nav{gap:4px 20px}.scene img{object-position:41% 60%}}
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

    board = "".join([port_cell(t["ports"]), cell("PC-Version", t["status"]["pc"]), cell("PC-Termin", t["status"]["date"]),
                     cell("Kopierschutz", t["status"]["drm"]), cell("Crack-Status", t["status"]["crack"])])

    items = []
    for p in posts:
        day, time = fmt(p["ts"])
        meta = ""
        if p.get("confidence"):
            meta += conf_html(p["confidence"], conf_level(p["confidence"]))
        if p["tags"]:
            meta += f'<span class="topics">{e(", ".join(p["tags"]))}</span>'
        src = sources_html(p.get("sources", []))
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
<meta name="theme-color" content="#3b1f58">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Sofia+Sans:wght@400;500;600;700&family=Sofia+Sans+Extra+Condensed:wght@800;900&display=swap">
<style>{CSS}</style>
<script type="application/ld+json">{ld}</script>
</head>
<body>
<div class="scene" aria-hidden="true"><img src="hero.webp" width="2400" height="1350" alt="" fetchpriority="high"></div>
<main class="wrap">
<header class="top">
<nav class="nav" aria-label="Abschnitte"><a href="#ports">Ports</a><a href="#feed">Live-Feed</a><a href="#pruefen">Prüfer</a><a href="#quellen">Quellen</a><a href="#fragen">Fragen</a></nav>
<div class="title">
<h1><span>GTA 6 PC</span> <span>Crack-Tracker</span></h1>
<p class="lede">Gibt es GTA 6 für PC, ist es schon geknackt, und wie weit sind die inoffiziellen Ports? Der aktuelle Stand mit <a href="#quellen">Originalquellen</a>. Download-Links gibt es hier keine.</p>
<p class="upd">Zuletzt aktualisiert: {e(upd_day)}{(", " + e(upd_time)) if upd_time else ""}</p>
</div>
</header>
<section class="board" aria-label="Aktueller Status von GTA 6 auf PC">{board}</section>
{ports_section(t["ports"])}
{wait}
<section class="section" id="feed" aria-labelledby="feed-title">
<div class="feed-head"><h2 id="feed-title">Live-Feed zu Port, Kopierschutz und Crack</h2><div class="feed-tools"><div class="chips" role="group" aria-label="Nach Thema filtern">{chips}</div><p class="conf-key" aria-label="Einstufung der Meldungen">{conf_key}</p></div></div>
<ol class="feed">{feed}</ol>
</section>
{checker_section(t)}
{press_section(t["press"])}
<section class="section" id="fragen" aria-labelledby="faq-title">
<h2 id="faq-title">Häufige Fragen zu GTA 6 auf PC</h2>
<div class="faq">{faq}</div>
</section>
<aside class="warnbox"><strong>Vorsicht vor „GTA 6 PC Download“-Seiten</strong><p>Solange Rockstar keine PC-Version veröffentlicht hat, gibt es kein offizielles PC-Spiel und damit auch keinen Crack. Seiten, Videos oder GitHub-Projekte, die einen „geleakten“ oder „gecrackten“ PC-Download anbieten und verlangen, den Virenschutz abzuschalten, verteilen fast immer Schadsoftware.</p></aside>
<footer class="foot"><p>Inoffizieller Fan-Tracker ohne Verbindung zu Rockstar Games oder Take-Two Interactive. Grand Theft Auto ist eine Marke von Take-Two Interactive. Hier stehen nur Nachrichten und Status, keine Downloads und keine Anleitungen. Die verlinkten Port-Projekte dienen als Quellennachweis. Sie gehören nicht zu diesem Tracker, sind nicht von Rockstar genehmigt und wurden hier nicht getestet.</p></footer>
</main>
<script>{JS}</script>
<script>{CHECKER.read_text(encoding="utf-8")}</script>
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
