#!/usr/bin/env python3
"""Draws the README room: live Srinagar weather in the window, latest public
commits on the monitor. Standard library only.

    python scripts/room.py                  live data, writes dist/*.svg
    python scripts/room.py --data demo.json  offline preview

GitHub does not allow links inside an SVG, so the room is saved as five tiles
that sit edge to edge in the README. Only the nameplate tile is wrapped in a link.
"""
import argparse
import json
import math
import os
import random
import sys
import textwrap
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

USER = os.environ.get("ROOM_USER", "BabarZargar")
LAT, LON = 34.08, 74.80
IST = timezone(timedelta(hours=5, minutes=30))
COMMITS = 8

W, H = 1200, 600
TILES = {  # name: (x, y, width, height)
    "room-top": (0, 0, 1200, 392),
    "room-left": (0, 392, 300, 84),
    "room-nameplate": (300, 392, 360, 84),
    "room-right": (660, 392, 540, 84),
    "room-bottom": (0, 476, 1200, 124),
}
SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"


# ---------------------------------------------------------------- data

def get_json(url, headers=None):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "readme-room", **(headers or {})})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(4 * (attempt + 1))


def fetch_weather():
    q = urllib.parse.urlencode({
        "latitude": LAT, "longitude": LON, "timezone": "Asia/Kolkata", "forecast_days": 1,
        "current": "temperature_2m,weather_code,is_day", "daily": "sunrise,sunset"})
    d = get_json("https://api.open-meteo.com/v1/forecast?" + q)
    return {"temp": d["current"]["temperature_2m"], "code": d["current"]["weather_code"],
            "is_day": bool(d["current"]["is_day"]),
            "sunrise": d["daily"]["sunrise"][0], "sunset": d["daily"]["sunset"][0]}


def fetch_commits():
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    # is:public keeps private work off the monitor whatever token is used.
    q = urllib.parse.urlencode({"q": f"author:{USER} merge:false is:public",
                                "sort": "author-date", "order": "desc", "per_page": COMMITS})
    items = get_json("https://api.github.com/search/commits?" + q, headers)["items"]
    return [{"repo": i["repository"]["name"], "date": i["commit"]["author"]["date"],
             "message": i["commit"]["message"].split("\n")[0]} for i in items]


# ---------------------------------------------------------------- weather

def describe(code, is_day):
    if code == 0:
        return "clear", "Sunny" if is_day else "Clear"
    if code in (1, 2):
        return "partly", "Partly cloudy"
    if code == 3:
        return "cloudy", "Cloudy"
    if code in (45, 48):
        return "fog", "Foggy"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow", "Snowing"
    if code >= 95:
        return "storm", "Thunderstorm"
    if 51 <= code <= 82:
        return "rain", "Raining"
    return "cloudy", "Cloudy"


def phase(w, now):
    """day, golden (within 40 min of sunrise or sunset) or night"""
    for key in ("sunrise", "sunset"):
        t = datetime.fromisoformat(w[key]).replace(tzinfo=IST)
        if abs((now - t).total_seconds()) < 40 * 60:
            return "golden"
    return "day" if w["is_day"] else "night"


SKY = {
    ("day", True): ("#4f9bd0", "#cfe7ee"), ("day", False): ("#8fa3b0", "#d5dde0"),
    ("golden", True): ("#5b6fa3", "#f6b47c"), ("golden", False): ("#77788f", "#d9ae98"),
    ("night", True): ("#0b1734", "#2b4168"), ("night", False): ("#161f33", "#36435a"),
}


def window(w, now):
    """The view: Zabarwan range, Dal Lake, a shikara. 505 x 236 at the origin."""
    kind, _ = describe(w["code"], w["is_day"])
    ph = phase(w, now)
    open_sky = kind in ("clear", "partly")
    top, low = SKY[(ph, open_sky)]
    winter, autumn = now.month in (11, 12, 1, 2, 3, 4), now.month in (10, 11)
    leafless = now.month in (12, 1, 2)
    rnd = random.Random(7)
    far, mid, near, snow, water, tree = {
        "day": ("#7f97a8", "#5f7d80", "#48665b", "#f3f7f8", "#87abb6", "#33513f"),
        "golden": ("#7d7391", "#5f5a70", "#48474f", "#f8d9c4", "#a98f95", "#34343a"),
        "night": ("#2a3855", "#1f2c43", "#17212f", "#8d9dba", "#1d2d49", "#0f1722"),
    }[ph]
    if leafless and ph == "day":
        near, tree = "#6c7168", "#4c4640"
    elif autumn and ph == "day":
        tree = "#a3522b"
    o = [f'<linearGradient id="sky" x2="0" y2="1"><stop stop-color="{top}"/><stop offset=".72" stop-color="{low}"/></linearGradient>',
         '<rect width="505" height="236" fill="url(#sky)"/>']

    if ph == "night" and open_sky:
        for i in range(26):
            o.append(f'<circle class="tw" style="animation-delay:-{i % 5}s" cx="{rnd.randint(8, 497)}" cy="{rnd.randint(26, 92)}" r="{rnd.choice((.9, 1.2, 1.7))}" fill="#fff"/>')
        o.append('<circle cx="372" cy="58" r="15" fill="#f4efd9"/><circle cx="379" cy="53" r="13" fill="#15254a"/>')
    elif open_sky:
        y, c = (112, "#ffd9a0") if ph == "golden" else (58, "#fff3c4")
        o.append(f'<circle class="sun" cx="352" cy="{y}" r="34" fill="{c}" opacity=".3"/><circle cx="352" cy="{y}" r="18" fill="{c}"/>')

    # mountains
    ridge = [(0, 118), (38, 96), (70, 106), (118, 66), (150, 86), (190, 58), (236, 92), (282, 70),
             (322, 98), (372, 74), (414, 100), (456, 82), (505, 108)]
    pts = " ".join(f"{x},{y}" for x, y in ridge)
    o.append(f'<polygon points="0,176 {pts} 505,176" fill="{far}"/>')
    depth = 30 if winter else 0 if now.month in (6, 7, 8, 9) else 11
    for i in range(1, len(ridge) - 1):
        (ax, ay), (bx, by), (cx, cy) = ridge[i - 1], ridge[i], ridge[i + 1]
        if depth and by < ay and by < cy:
            l, r = min(.9, depth / (ay - by)), min(.9, depth / (cy - by))
            lx, ly, rx, ry = bx + (ax - bx) * l, by + (ay - by) * l, bx + (cx - bx) * r, by + (cy - by) * r
            o.append(f'<path d="M{bx} {by}L{rx:.0f} {ry:.0f}L{bx + 9} {by + depth * .55:.0f}L{bx + 2} {by + depth * .95:.0f}L{bx - 8} {by + depth * .55:.0f}L{lx:.0f} {ly:.0f}Z" fill="{snow}"/>')
    o.append(f'<path d="M0 142Q60 112 130 134T262 124T392 136T505 118V178H0Z" fill="{mid}"/>')
    o.append(f'<path d="M0 160Q90 144 180 158T350 152T505 158V180H0Z" fill="{near}"/>')

    # poplars and houseboats on the far shore
    for x, h in ((22, 40), (34, 48), (47, 42), (60, 36), (402, 34), (414, 42), (427, 37)):
        if leafless:
            o.append(f'<path d="M{x} 172V{172 - h}M{x} {172 - h * .3:.0f}l-4 -9M{x} {172 - h * .45:.0f}l4 -10M{x} {172 - h * .6:.0f}l-3 -8" stroke="{tree}" stroke-width="1.5" fill="none"/>')
        else:
            o.append(f'<ellipse cx="{x}" cy="{172 - h / 2:.0f}" rx="5" ry="{h / 2 + 2:.0f}" fill="{tree}"/>')
    lit = "#ffd27a" if ph != "day" else "#3b2a20"
    for x in (118, 188):
        o.append(f'<path d="M{x} 172h58l-4 6h-50z" fill="#5a3b28"/><rect x="{x + 5}" y="160" width="46" height="12" fill="#8a5f3f"/><path d="M{x + 1} 160l6 -6h42l6 6z" fill="{snow if winter and ph != "night" else "#4b3225"}"/>'
                 + "".join(f'<rect x="{x + 10 + k * 10}" y="163" width="5" height="6" fill="{lit}"/>' for k in range(4)))

    # lake
    o.append(f'<rect y="176" width="505" height="60" fill="{water}"/>')
    for i in range(9):
        y = 184 + i * 5.6
        o.append(f'<path class="rip" style="animation-delay:-{i * .7:.1f}s" d="M{rnd.randint(0, 330)} {y:.0f}h{rnd.randint(40, 130)}" stroke="#fff" stroke-opacity=".28" stroke-width="1.4"/>')
    # shikara
    o.append('<g class="boat"><g class="bob"><path d="M-46 4Q-34 13 0 13T50 1Q36 7 0 7T-46 4Z" fill="#6b3d22"/>'
             '<path d="M-19 -13H17L21 -7H-23Z" fill="#c8452f"/><path d="M-23 -7H21V-4H-23Z" fill="#f0b63f"/>'
             '<path d="M-18 -4V8M16 -4V8" stroke="#6b3d22" stroke-width="2"/>'
             '<circle cx="34" cy="-9" r="3.6" fill="#3a2a22"/><path d="M29 6Q29 -5 34 -5T40 5Z" fill="#4b4f5c"/>'
             '<path d="M39 -3L49 13" stroke="#3a2a22" stroke-width="1.6"/></g></g>')

    # clouds and precipitation
    if kind != "clear" and kind != "fog":
        dark = {"day": "#aab6bd", "golden": "#b0929a", "night": "#2c3950"}[ph]
        light = {"day": "#fff", "golden": "#ffdcc6", "night": "#4c5b78"}[ph]
        if kind != "partly":
            o.append(f'<path d="M0 0H505V58Q470 74 430 60T340 66T250 58T160 68T70 58T0 64Z" fill="{dark}" opacity=".75"/>')
        for i, (x, y, s) in enumerate(((60, 52, 1), (250, 40, 1.25), (410, 62, .9))):
            o.append(f'<g class="cloud" style="animation-duration:{38 + i * 9}s;animation-delay:-{i * 11}s"><path transform="translate({x} {y}) scale({s})" d="M-44 14Q-52 -2 -32 -4Q-26 -22 -6 -16Q10 -28 22 -10Q44 -12 44 6Q46 14 36 14Z" fill="{light}" opacity="{.92 if kind == "partly" else .6}"/></g>')
    if kind in ("rain", "storm"):
        for i in range(46):
            o.append(f'<path class="rain" style="animation-delay:-{rnd.random():.2f}s" d="M{rnd.randint(0, 540)} -20l-5 17" stroke="#e4f1f7" stroke-opacity=".7" stroke-width="1.5"/>')
    if kind == "storm":
        o.append('<rect class="flash" width="505" height="236" fill="#fff"/>')
    if kind == "snow":
        for i in range(54):
            o.append(f'<circle class="snow" style="animation-duration:{rnd.uniform(5, 10):.1f}s;animation-delay:-{rnd.uniform(0, 10):.1f}s" cx="{rnd.randint(-10, 505)}" cy="-6" r="{rnd.choice((1.5, 2, 2.8))}" fill="#fff"/>')
    if kind == "fog":
        for i, y in enumerate((70, 112, 150, 186)):
            o.append(f'<ellipse class="cloud" style="animation-duration:{34 + i * 7}s;animation-delay:-{i * 8}s" cx="{140 + 90 * i}" cy="{y}" rx="330" ry="25" filter="url(#blur)" fill="{low}" opacity=".62"/>')
    return "".join(o)


# ---------------------------------------------------------------- monitor

def monitor(commits):
    """Screen contents, 356 x 199 at the origin. Holds on each commit, then scrolls on."""
    rows, y, stops = [], 0, []
    for c in commits:
        stops.append(y)
        d = datetime.fromisoformat(c["date"].replace("Z", "+00:00")).astimezone(IST)
        rows.append(f'<text x="16" y="{y + 19}" fill="#f2b84b" font-weight="700">{escape(textwrap.shorten(c["repo"], 22, placeholder="…") if " " in c["repo"] else c["repo"][:22])}</text>'
                    f'<text x="340" y="{y + 19}" fill="#7d93a8" text-anchor="end">{d.day} {d:%b}</text>')
        lines = textwrap.wrap(c["message"], 31, max_lines=3, placeholder="…") or ["(no message)"]
        for i, line in enumerate(lines):
            rows.append(f'<text x="16" y="{y + 42 + i * 21}" fill="#d9e6ee">{escape(line)}</text>')
        y += 42 + len(lines) * 21 + 6
    n, total = len(commits), y
    hold, slide = 2.6, .7
    dur, frames = n * (hold + slide), []
    for i, s in enumerate(stops):
        nxt = stops[i + 1] if i + 1 < n else total
        a, b = i / n * 100, (i + hold / (hold + slide)) / n * 100
        frames.append(f"{a:.2f}%,{b:.2f}%{{transform:translateY(-{s}px)}}")
        if i == n - 1:
            frames.append(f"100%{{transform:translateY(-{nxt}px)}}")
    css = f"@keyframes feed{{{''.join(frames)}}}.feed{{animation:feed {dur:.1f}s cubic-bezier(.6,0,.2,1) infinite}}"
    body = "".join(rows)
    svg = ('<rect width="356" height="199" fill="#0e1b26"/>'
           f'<g clip-path="url(#feedclip)"><g font-family="{MONO}" font-size="17" transform="translate(0 32)"><g class="feed">{body}<g transform="translate(0 {total})">{body}</g></g></g></g>'
           '<rect y="172" width="356" height="27" fill="url(#fade)"/>'
           '<rect width="356" height="30" fill="#1b2f3f"/>'
           f'<text x="16" y="20.5" font-family="{SANS}" font-size="15" font-weight="600" fill="#c6d6e1">Babar’s latest commits</text>'
           '<circle class="tw" cx="337" cy="15" r="4.5" fill="#5fcf80"/>')
    return svg, css


# ---------------------------------------------------------------- room

def khatamband():
    """Kashmiri khatamband ceiling: a star-and-diamond lattice, seen in perspective."""
    def p(u, v):  # u across, v from back wall (0) to viewer (1)
        y = 58 * (1 - v)
        left, right = 96 * (1 - v), W - 96 * (1 - v)
        return f"{left + (right - left) * u:.1f} {y:.1f}"
    cols, rows, d, stars = 14, 2, [], []
    for r in range(rows):
        for c in range(cols):
            u, v, du, dv = (c + .5) / cols, (r + .5) / rows, .5 / cols, .5 / rows
            d.append(f"M{p(u - du, v)}L{p(u, v - dv)}L{p(u + du, v)}L{p(u, v + dv)}Z")
            star = [p(u + (du * (.62 if k % 2 == 0 else .3)) * math.cos(k * math.pi / 8),
                      v + (dv * (.62 if k % 2 == 0 else .3)) * math.sin(k * math.pi / 8)) for k in range(16)]
            stars.append("M" + "L".join(star) + "Z")
    return (f'<path d="M0 0H{W}L{W - 96} 58H96Z" fill="#8a5733"/>'
            f'<path d="{"".join(d)}" fill="#a26a3f" stroke="#5e381f" stroke-width="2"/>'
            f'<path d="{"".join(stars)}" fill="#c58d55" stroke="#6d4325" stroke-width="1"/>')


def chair(x, y):
    return (f'<g transform="translate({x} {y})"><path d="M95 118V170" stroke="#17191b" stroke-width="13"/>'
            '<rect width="190" height="128" rx="34" fill="url(#leather)"/>'
            '<path d="M20 22Q95 6 170 22" stroke="#6a7074" stroke-width="3" fill="none" stroke-linecap="round" opacity=".7"/>'
            '<path d="M14 88Q95 104 176 88" stroke="#0c0d0e" stroke-width="2" fill="none"/></g>')


def room(w, commits, now, tile):
    ph = phase(w, now)
    _, label = describe(w["code"], w["is_day"])
    t = round(w["temp"])
    temp = f"{'−' if t < 0 else ''}{abs(t)}°C"
    top = tile == "room-top"
    screen, feed_css = monitor(commits) if top else ("", "")
    o = []
    a = o.append

    a('<defs>'
      f'<clipPath id="card"><rect width="{W}" height="{H}" rx="16"/></clipPath>'
      '<clipPath id="pane"><rect width="505" height="236"/></clipPath><clipPath id="feedclip"><rect y="30" width="356" height="169"/></clipPath><linearGradient id="fade" x2="0" y2="1"><stop stop-color="#0e1b26" stop-opacity="0"/><stop offset="1" stop-color="#0e1b26"/></linearGradient><filter id="blur" x="-20%" y="-80%" width="140%" height="260%"><feGaussianBlur stdDeviation="9"/></filter><clipPath id="scr"><rect width="356" height="199" rx="3"/></clipPath>'
      '<linearGradient id="wall" x2="0" y2="1"><stop stop-color="#a9b795"/><stop offset="1" stop-color="#c0cba9"/></linearGradient>'
      '<linearGradient id="sideL"><stop stop-color="#76866a"/><stop offset="1" stop-color="#98a786"/></linearGradient>'
      '<linearGradient id="sideR"><stop stop-color="#a3b190"/><stop offset="1" stop-color="#7b8b6e"/></linearGradient>'
      '<linearGradient id="floor" x2="0" y2="1"><stop stop-color="#565c60"/><stop offset="1" stop-color="#34393d"/></linearGradient>'
      '<linearGradient id="desk" x2="0" y2="1"><stop stop-color="#7a3f2a"/><stop offset="1" stop-color="#8f4d33"/></linearGradient>'
      '<linearGradient id="front" x2="0" y2="1"><stop stop-color="#542819"/><stop offset="1" stop-color="#3a1b12"/></linearGradient>'
      '<linearGradient id="leather" x2="0" y2="1"><stop stop-color="#45494c"/><stop offset=".35" stop-color="#25282a"/><stop offset="1" stop-color="#131516"/></linearGradient>'
      '<linearGradient id="copper"><stop stop-color="#7c3d1c"/><stop offset=".3" stop-color="#e59a5c"/><stop offset=".5" stop-color="#c26f38"/><stop offset="1" stop-color="#6e3417"/></linearGradient>'
      '<linearGradient id="brass" x2="0" y2="1"><stop stop-color="#f0d38a"/><stop offset="1" stop-color="#b78a3c"/></linearGradient>'
      '<radialGradient id="glow"><stop stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
      '<radialGradient id="lampglow"><stop stop-color="#ffc56b" stop-opacity=".75"/><stop offset="1" stop-color="#ffb04a" stop-opacity="0"/></radialGradient>'
      '<radialGradient id="scrglow"><stop stop-color="#7fc0ea" stop-opacity=".45"/><stop offset="1" stop-color="#7fc0ea" stop-opacity="0"/></radialGradient>'
      '<radialGradient id="ember"><stop stop-color="#ffd27a"/><stop offset=".5" stop-color="#ff7a2b"/><stop offset="1" stop-color="#c2310f"/></radialGradient>'
      '<radialGradient id="vig" cx=".5" cy=".45" r=".75"><stop offset=".6" stop-opacity="0"/><stop offset="1" stop-opacity=".42"/></radialGradient>'
      '</defs>')
    a('<g clip-path="url(#card)">')

    # shell
    a(f'<rect width="{W}" height="{H}" fill="url(#floor)"/>')
    a('<rect x="96" y="58" width="1008" height="402" fill="url(#wall)"/>')
    a('<path d="M0 0L96 58V460L0 540Z" fill="url(#sideL)"/><path d="M1200 0L1104 58V460L1200 540Z" fill="url(#sideR)"/>')
    a(khatamband())
    a('<path d="M96 58H1104" stroke="#4a2d1a" stroke-width="7"/><path d="M0 0L96 58M1200 0L1104 58" stroke="#4a2d1a" stroke-width="5"/>')
    a('<path d="M180 62V460M764 62V460M1060 62V460" stroke="#3c4335" stroke-width="5"/>')
    a('<path d="M96 455H1104M96 455L0 535M1104 455L1200 535" stroke="#59614f" stroke-width="10"/>')
    if ph != "night":
        a('<ellipse cx="465" cy="220" rx="420" ry="230" fill="url(#glow)"/>')

    # window with raised blind
    a('<rect x="207" y="80" width="529" height="264" fill="#f1eee2"/><rect x="213" y="86" width="517" height="250" fill="#8b8c7d"/>')
    if top:
        a(f'<g transform="translate(219 90)"><g clip-path="url(#pane)">{window(w, now)}</g></g>')
        a('<path d="M387 90V326M557 90V326" stroke="#f1eee2" stroke-width="7"/><path d="M389.500 90V326M559.500 90V326" stroke="#0003" stroke-width="2"/>')
        a("".join(f'<rect x="215" y="{94 + i * 7}" width="513" height="5" fill="{"#fffdf4" if i % 2 else "#ebe7d8"}" stroke="#0002" stroke-width=".7"/>' for i in range(4)))
        a('<path d="M248 122V214" stroke="#ebe7d8" stroke-width="2"/><circle cx="248" cy="217" r="4" fill="#ebe7d8"/>')
    a('<rect x="198" y="74" width="547" height="16" rx="2" fill="#fbf8ec"/><rect x="198" y="88" width="547" height="3" fill="#0002"/>')
    a('<rect x="194" y="336" width="555" height="13" rx="2" fill="#fbf8ec"/><rect x="200" y="349" width="543" height="5" fill="#0002"/>')
    # certificate
    a('<rect x="902" y="72" width="136" height="84" fill="#2c2119"/><rect x="909" y="79" width="122" height="70" fill="#f7f1df"/>'
      '<rect x="914" y="84" width="112" height="60" fill="none" stroke="#b78a3c" stroke-width="1.5"/>'
      f'<text x="970" y="107" text-anchor="middle" font-family="Georgia,serif" font-size="16" font-weight="700" fill="#33271c">KATHE 2026</text>'
      f'<text x="970" y="127" text-anchor="middle" font-family="Georgia,serif" font-size="14.5" fill="#33271c">3rd place</text>')

    # plant
    a('<g transform="translate(-28 0)"><path d="M108 452L116 392H176L184 452Z" fill="#a4553a"/><rect x="111" y="384" width="70" height="13" rx="2" fill="#b9674a"/>')
    leaves = ((-62, 78, 0), (-38, 92, 1), (-16, 100, 2), (12, 104, 0), (34, 92, 1), (58, 76, 2), (-50, 52, 2), (46, 50, 0), (0, 66, 1))
    for ang, ln, k in leaves:
        sway = f' class="leaf" style="animation-delay:-{k * 1.7}s"' if top else ""
        a(f'<g transform="translate(146 390) rotate({ang})"><g{sway}><path d="M0 0C-17 {-ln * .5:.0f} -15 {-ln * 1.1:.0f} 0 {-ln * 1.55:.0f}C15 {-ln * 1.1:.0f} 17 {-ln * .5:.0f} 0 0Z" fill="{("#3f6b3c", "#52814a", "#345a35")[k]}"/><path d="M0 0V{-ln * 1.4:.0f}" stroke="#ffffff30" stroke-width="1.5"/></g></g>')

    a('</g>')

    # desk
    a('<ellipse cx="660" cy="590" rx="520" ry="22" fill="#0005"/>')
    a('<path d="M232 424H1092L1126 468H198Z" fill="url(#desk)"/>'
      '<path d="M300 434H980M260 452H900M700 444H1080" stroke="#fff" stroke-opacity=".07" stroke-width="2"/>')
    a('<rect x="198" y="468" width="928" height="13" fill="#a35c3e"/><rect x="198" y="481" width="928" height="4" fill="#0005"/>')
    a('<rect x="222" y="481" width="880" height="108" fill="url(#front)"/>')
    a('<path d="M240 497H640V575H240ZM660 497H1084V575H660Z" fill="none" stroke="#fff" stroke-opacity=".07" stroke-width="3"/>')

    # monitor
    a('<ellipse cx="850" cy="446" rx="96" ry="9" fill="#0005"/><path d="M826 380H874L880 438H820Z" fill="#26292c"/><rect x="772" y="434" width="156" height="9" rx="4" fill="#33373b"/>')
    a('<rect x="660" y="167" width="380" height="225" rx="9" fill="#1c1e20"/><path d="M669 168.5H1031" stroke="#5a5f63" stroke-width="2"/>')
    if top:
        a(f'<g transform="translate(672 179)"><g clip-path="url(#scr)">{screen}</g></g>')

    # samovar
    a('<ellipse cx="1078" cy="447" rx="34" ry="6" fill="#0005"/>')
    if top:
        for i in range(3):
            a(f'<path class="steam" style="animation-delay:-{i * 1.4}s" d="M{1070 + i * 8} 322q-7 -9 0 -18t0 -18" stroke="#fff" stroke-width="4" stroke-linecap="round" fill="none"/>')
    a('<path d="M1106 372Q1132 372 1128 398T1106 418" fill="none" stroke="#8a4822" stroke-width="6"/>'
      '<path d="M1057 392Q1041 390 1037 368L1029 366" fill="none" stroke="#b9683a" stroke-width="8" stroke-linecap="round"/>'
      '<path d="M1060 446H1096L1090 430H1066Z" fill="url(#copper)"/><path d="M1056 356Q1044 396 1064 432H1092Q1112 396 1100 356Z" fill="url(#copper)"/>'
      '<rect x="1054" y="349" width="48" height="8" rx="2" fill="#d98a50"/><path d="M1060 349Q1078 330 1096 349Z" fill="url(#copper)"/><rect x="1070" y="327" width="16" height="13" rx="2" fill="url(#copper)"/>'
      '<path d="M1053 382Q1078 390 1103 382M1053 398Q1078 406 1103 398" stroke="#5f2c12" stroke-width="2" fill="none"/>'
      '<path d="M1058 390l5 4 5 -4 5 5 5 -5 5 5 5 -5 5 4 5 -4" stroke="#f4c08a" stroke-width="1.5" fill="none"/>')

    # kangri, lit only when it is cold outside
    a('<ellipse cx="258" cy="455" rx="30" ry="5" fill="#0005"/>')
    cold = w["temp"] < 12
    a('<path d="M234 416Q236 396 258 396T282 416" fill="none" stroke="#8e6132" stroke-width="4"/>'
      '<path d="M230 418Q228 446 244 455H272Q288 446 286 418Z" fill="#b98444"/>'
      '<path d="M231 427H285M233 436H283M238 445H278M242 420V453M253 420V455M264 420V455M275 420V452" stroke="#7b5226" stroke-width="2"/>'
      f'<ellipse cx="258" cy="417" rx="28" ry="7" fill="#6b3c22"/><ellipse cx="258" cy="417" rx="22" ry="5" fill="{"url(#ember)" if cold else "#4a4541"}"{" class=" + chr(34) + "ember" + chr(34) if cold else ""}/>')

    # dim the room after dark, before the nameplate so the link stays bright
    if ph != "day":
        a(f'<path fill-rule="evenodd" d="M0 0H{W}V{H}H0ZM219 90H724V167H660V326H219ZM672 179H1028V378H672Z" fill="#0a1230" opacity="{.56 if ph == "night" else .2}"/>')
        a(f'<ellipse cx="850" cy="420" rx="330" ry="150" fill="url(#scrglow)" opacity="{1 if ph == "night" else .4}"/>')
        a(f'<ellipse cx="258" cy="420" rx="190" ry="120" fill="url(#lampglow)" opacity="{(.8 if ph == "night" else .4) if cold else 0}"/>')

    # weather plate under the sill
    text = f"Srinagar {temp}, {label.lower()}"
    pw = len(text) * 8.6 + 34
    a(f'<rect x="222" y="358" width="{pw:.0f}" height="30" rx="3" fill="#232a26"/>'
      f'<text x="{222 + pw / 2:.0f}" y="378.5" text-anchor="middle" font-family="{SANS}" font-size="16.5" font-weight="600" fill="#f4ecd2">{text}</text>')

    # nameplate: this tile is the LinkedIn button
    a('<path d="M316 462H646L652 468H310Z" fill="#0006"/><path d="M314 455H648L654 465H308Z" fill="#9a6a3b"/>'
      '<rect x="316" y="398" width="330" height="58" rx="4" fill="#121415"/><rect x="319" y="401" width="324" height="52" rx="2.5" fill="none" stroke="url(#brass)" stroke-width="1.8"/>'
      '<rect x="327" y="408" width="38" height="38" rx="5" fill="#0a66c2"/>'
      f'<text x="346" y="436" text-anchor="middle" font-family="{SANS}" font-size="26" font-weight="700" fill="#fff">in</text>'
      f'<text x="377" y="424" font-family="{SANS}" font-size="22" font-weight="700" fill="#f6dfa4" textLength="222" lengthAdjust="spacingAndGlyphs">Babar Haneef Zargar</text>'
      f'<text x="377" y="444" font-family="{SANS}" font-size="16" font-weight="500" fill="#fff" textLength="150" lengthAdjust="spacingAndGlyphs">Connect on LinkedIn</text>'
      '<path d="M614 418l9 9 -9 9" fill="none" stroke="#f6dfa4" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>')
    if tile == "room-nameplate":
        a('<clipPath id="plate"><rect x="316" y="398" width="330" height="58" rx="4"/></clipPath>'
          '<g clip-path="url(#plate)"><path class="glint" d="M270 398h26l-24 58h-26z" fill="#fff" opacity=".32"/></g>')

    a(chair(66, 474) + chair(906, 492))
    a(f'<rect width="{W}" height="{H}" fill="url(#vig)"/></g>')

    css = feed_css + (
        ".tw{animation:tw 4s ease-in-out infinite}@keyframes tw{50%{opacity:.35}}"
        ".sun{animation:sun 6s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes sun{50%{transform:scale(1.25)}}"
        ".cloud{animation:cloud 40s ease-in-out infinite alternate}@keyframes cloud{from{transform:translateX(-45px)}to{transform:translateX(60px)}}"
        ".rip{animation:rip 6s ease-in-out infinite}@keyframes rip{50%{transform:translateX(26px);opacity:.3}}"
        ".boat{animation:boat 70s linear -16s infinite}@keyframes boat{from{transform:translate(-60px,206px)}to{transform:translate(570px,206px)}}"
        ".bob{animation:bob 3.4s ease-in-out infinite}@keyframes bob{50%{transform:translateY(2px) rotate(-1deg)}}"
        ".rain{animation:rain .8s linear infinite}@keyframes rain{to{transform:translate(-70px,275px)}}"
        ".snow{animation:snow 7s linear infinite}@keyframes snow{33%{transform:translate(12px,82px)}66%{transform:translate(-6px,164px)}to{transform:translate(10px,250px)}}"
        ".flash{opacity:0;animation:flash 9s infinite}@keyframes flash{0%,92%,95%,100%{opacity:0}93%{opacity:.5}96%{opacity:.25}}"
        ".leaf{animation:leaf 7s ease-in-out infinite}@keyframes leaf{50%{transform:rotate(2.2deg)}}"
        ".steam{opacity:0;animation:steam 4.2s ease-out infinite}@keyframes steam{30%{opacity:.5}to{opacity:0;transform:translateY(-34px)}}"
        ".ember{animation:ember 3s ease-in-out infinite}@keyframes ember{50%{opacity:.7}}"
        ".glint{animation:glint 7s ease-in-out infinite}@keyframes glint{0%,70%{transform:none}100%{transform:translateX(420px)}}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}.boat{transform:translate(300px,206px)}.steam{opacity:.35}}")
    x, y, tw, th = TILES[tile]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{tw}" height="{th}" viewBox="{x} {y} {tw} {th}" preserveAspectRatio="none">'
            f'<style>{css}</style>{"".join(o)}</svg>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="JSON with weather, commits and an optional now, instead of live data")
    ap.add_argument("--out", default="dist")
    args = ap.parse_args()
    now = datetime.now(IST)
    if args.data:
        d = json.loads(Path(args.data).read_text(encoding="utf-8"))
        weather, commits = d["weather"], d["commits"]
        now = datetime.fromisoformat(d["now"]).replace(tzinfo=IST) if d.get("now") else now
    else:
        try:
            weather, commits = fetch_weather(), fetch_commits()
            if not commits:
                raise RuntimeError("GitHub returned no commits")
        except Exception as e:
            # Nothing is written, so the README keeps showing the last good room.
            print(f"::warning::Room not updated this time: {e}")
            return
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for tile in TILES:
        (out / f"{tile}.svg").write_text(room(weather, commits, now, tile), encoding="utf-8")
    print(f"Drew the room: {weather['temp']}°C, code {weather['code']}, {len(commits)} commits")


if __name__ == "__main__":
    sys.exit(main())
