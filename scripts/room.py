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

W, H = 1200, 680
TILES = {  # name: (x, y, width, height)
    "room-top": (0, 0, 1200, 460),
    "room-left": (0, 460, 576, 84),
    "room-nameplate": (576, 460, 360, 84),
    "room-right": (936, 460, 264, 84),
    "room-bottom": (0, 544, 1200, 136),
}
# Books on the wardrobe, two stacks of five, top to bottom: (title, cover, lettering)
BOOKS = (
    (("Python", "#2f6a9f", "#ffe07a"), ("C", "#e9e3d0", "#24405e"), ("Java", "#b5432a", "#fff3e0"),
     ("JavaScript", "#e8c63a", "#26221a"), ("React", "#1d2c38", "#7fdcf5")),
    (("NumPy", "#3e7f86", "#f2fbfa"), ("Pandas", "#35285e", "#ffd1e3"), ("Matplotlib", "#e8e6dc", "#1f5470"),
     ("TensorFlow", "#cf6a1f", "#fff6e8"), ("Hugging Face", "#f0c64a", "#3a2a12")),
)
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
    for x, h in ((22, 40), (34, 48), (47, 42), (60, 36), (376, 38), (386, 46), (396, 40)):
        if leafless:
            o.append(f'<path d="M{x} 172V{172 - h}M{x} {172 - h * .3:.0f}l-4 -9M{x} {172 - h * .45:.0f}l4 -10M{x} {172 - h * .6:.0f}l-3 -8" stroke="{tree}" stroke-width="1.5" fill="none"/>')
        else:
            o.append(f'<ellipse cx="{x}" cy="{172 - h / 2:.0f}" rx="5" ry="{h / 2 + 2:.0f}" fill="{tree}"/>')
    lit = "#ffd27a" if ph != "day" else "#3b2a20"
    for x in (246, 314):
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
    """Screen contents, 336 x 192 at the origin. Holds on each commit, then scrolls on."""
    rows, y, stops = [], 0, []
    for c in commits:
        stops.append(y)
        d = datetime.fromisoformat(c["date"].replace("Z", "+00:00")).astimezone(IST)
        rows.append(f'<text x="16" y="{y + 19}" fill="#f2b84b" font-weight="700">{escape(textwrap.shorten(c["repo"], 22, placeholder="…") if " " in c["repo"] else c["repo"][:22])}</text>'
                    f'<text x="320" y="{y + 19}" fill="#7d93a8" text-anchor="end">{d.day} {d:%b}</text>')
        lines = textwrap.wrap(c["message"], 29, max_lines=3, placeholder="…") or ["(no message)"]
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
    svg = ('<rect width="336" height="192" fill="#0e1b26"/>'
           f'<g clip-path="url(#feedclip)"><g font-family="{MONO}" font-size="17" transform="translate(0 32)"><g class="feed">{body}<g transform="translate(0 {total})">{body}</g></g></g></g>'
           '<rect y="166" width="336" height="26" fill="url(#fade)"/>'
           '<rect width="336" height="30" fill="#1b2f3f"/>'
           f'<text x="16" y="20.5" font-family="{SANS}" font-size="15" font-weight="600" fill="#c6d6e1">Babar’s latest commits</text>'
           '<circle class="tw" cx="317" cy="15" r="4.5" fill="#5fcf80"/>')
    return svg, css


# ---------------------------------------------------------------- room

def books():
    """Two stacks on top of the wardrobe. Edit BOOKS at the top of this file."""
    o = []
    for s, stack in enumerate(BOOKS):
        for i, (title, cover, ink) in enumerate(reversed(stack)):
            x, y = 812 + s * 114 + (0, 3, -2, 2, 0)[(i + s) % 5], 176 - i * 20
            o.append(f'<rect x="{x}" y="{y}" width="108" height="20" rx="2" fill="{cover}"/>'
                     f'<path d="M{x + 3.5} {y}v20M{x + 104.5} {y}v20" stroke="{ink}" stroke-opacity=".45" stroke-width="1.5"/>'
                     f'<path d="M{x} {y + 19.3}h108" stroke="#0006" stroke-width="1.4"/>'
                     f'<text x="{x + 54}" y="{y + 15}" text-anchor="middle" font-family="{SANS}" font-size="14" font-weight="700" fill="{ink}">{escape(title)}</text>')
    return "".join(o)


def ivy():
    """The big bushy plant in the corner."""
    rnd = random.Random(11)
    o = ['<path d="M196 470Q190 380 214 300T236 170M224 470Q250 380 244 290T262 190M206 470Q170 400 180 320T196 210" stroke="#3b4a26" stroke-width="4" fill="none"/>']
    shades = {"#2d4423": [], "#3f5c2c": [], "#567639": [], "#75934c": []}
    keys = list(shades)
    for i in range(430):
        a, r = rnd.uniform(0, 2 * math.pi), rnd.random() ** .55
        y = 292 + math.sin(a) * r * 158
        x = 224 + math.cos(a) * r * (80 + 12 * math.sin(y / 17)) + (y - 292) * -.07
        t, s = rnd.uniform(0, 2 * math.pi), rnd.uniform(9, 14)
        dx, dy, nx, ny = math.cos(t) * s, math.sin(t) * s, -math.sin(t) * s * 1.15, math.cos(t) * s * 1.15
        k = min(3, int(i / 430 * 3.2 + rnd.random() * .8))
        shades[keys[k]].append(f"M{x - dx:.0f} {y - dy:.0f}Q{x + nx:.0f} {y + ny:.0f} {x + dx:.0f} {y + dy:.0f}Q{x - nx:.0f} {y - ny:.0f} {x - dx:.0f} {y - dy:.0f}")
    o += [f'<path d="{"".join(d)}" fill="{c}"/>' for c, d in shades.items()]
    return "".join(o)


def ceiling(lit):
    """Drop ceiling: tiles and a fluorescent fitting, in perspective."""
    def p(u, v):  # u across, v from back wall (0) to viewer (1)
        edge = 140 * (1 - v)
        return f"{edge + (W - 2 * edge) * u:.1f} {72 * (1 - v):.1f}"
    grid = "".join(f"M{p(i / 8, 0)}L{p(i / 8, 1)}" for i in range(1, 8)) + "".join(f"M{p(0, v)}L{p(1, v)}" for v in (.3, .68))
    tube = lambda v0, v1: f"M{p(.27, v0)}L{p(.73, v0)}L{p(.73, v1)}L{p(.27, v1)}Z"
    glow = f'<ellipse cx="600" cy="44" rx="420" ry="60" fill="url(#glow)"/>' if lit else ""
    return (f'<path d="M0 0H{W}L{W - 140} 72H140Z" fill="#d5d5c6"/><path d="{grid}" stroke="#a9aa9b" stroke-width="2"/>'
            f'<path d="{tube(.16, .88)}" fill="#b9baae"/><path d="{tube(.22, .46)}{tube(.56, .82)}" fill="{"#fffef4" if lit else "#8f958f"}"/>{glow}')


def chair(x, y):
    """Black barrel-backed guest chair on a pedestal base, seen from behind."""
    return (f'<g transform="translate({x} {y})"><path d="M92 92V120M92 112L24 132M92 112L160 132M92 112V136" stroke="#101112" stroke-width="9" stroke-linecap="round"/>'
            '<path d="M14 4Q92 -12 170 4Q186 8 185 30L180 78Q177 98 156 101Q92 110 28 101Q7 98 4 78L-1 30Q-2 8 14 4Z" fill="url(#leather)"/>'
            '<path d="M18 13Q92 -2 166 13" stroke="#7b8185" stroke-width="3" fill="none" stroke-linecap="round" opacity=".65"/>'
            '<path d="M10 78Q92 92 174 78" stroke="#070808" stroke-width="2" fill="none"/></g>')


def room(w, commits, now, tile):
    ph = phase(w, now)
    _, label = describe(w["code"], w["is_day"])
    t = round(w["temp"])
    temp = f"{'−' if t < 0 else ''}{abs(t)}°C"
    top = tile == "room-top"
    screen, feed_css = monitor(commits) if top else ("", "")
    o = []
    a = o.append

    def grad(name, *stops, across=False):
        body = "".join(f'<stop offset="{k}" stop-color="{c}"/>' for k, c in stops)
        return f'<linearGradient id="{name}"{"" if across else " x2=" + chr(34) + "0" + chr(34) + " y2=" + chr(34) + "1" + chr(34)}>{body}</linearGradient>'

    def halo(name, c, op):
        return f'<radialGradient id="{name}"><stop stop-color="{c}" stop-opacity="{op}"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>'

    a('<defs>'
      f'<clipPath id="card"><rect width="{W}" height="{H}" rx="16"/></clipPath>'
      '<clipPath id="pane"><rect width="400" height="280"/></clipPath><clipPath id="scr"><rect width="336" height="192" rx="3"/></clipPath>'
      '<clipPath id="feedclip"><rect y="30" width="336" height="162"/></clipPath>'
      '<linearGradient id="fade" x2="0" y2="1"><stop stop-color="#0e1b26" stop-opacity="0"/><stop offset="1" stop-color="#0e1b26"/></linearGradient>'
      '<filter id="blur" x="-20%" y="-80%" width="140%" height="260%"><feGaussianBlur stdDeviation="9"/></filter>'
      + grad("wall", (0, "#b3c09b"), (1, "#c6d0ae")) + grad("sideL", (0, "#7f8f70"), (1, "#a5b28f"), across=True)
      + grad("sideR", (0, "#b4c09c"), (1, "#8a9978"), across=True) + grad("floor", (0, "#666a6a"), (1, "#3e4243"))
      + grad("desk", (0, "#5c2c22"), (1, "#74382a")) + grad("front", (0, "#4a211b"), (1, "#2f1512"))
      + grad("leather", (0, "#4a4e50"), (.3, "#26292b"), (1, "#111213")) + grad("cherry", (0, "#a34f1f"), (.5, "#b95f2a"), (1, "#a04c1e"), across=True)
      + grad("oak", (0, "#d59a45"), (1, "#b57a2f")) + grad("brass", (0, "#f0d38a"), (1, "#b78a3c")) + grad("steel", (0, "#8d9294"), (.5, "#d3d6d6"), (1, "#7d8284"), across=True)
      + grad("shade", (0, "#e3dfd2"), (.45, "#fbf8ee"), (1, "#cfcabb"), across=True) + grad("shadelit", (0, "#f3c777"), (.5, "#fff0c4"), (1, "#eab965"), across=True)
      + halo("glow", "#fff", .55) + halo("lamp", "#ffc56b", .8) + halo("scrglow", "#7fc0ea", .4)
      + '<radialGradient id="vig" cx=".5" cy=".45" r=".75"><stop offset=".55" stop-opacity="0"/><stop offset="1" stop-opacity=".5"/></radialGradient></defs>')
    a('<g clip-path="url(#card)">')

    # shell
    a(f'<rect width="{W}" height="{H}" fill="url(#floor)"/><rect x="140" y="72" width="920" height="434" fill="url(#wall)"/>')
    a('<path d="M0 0L140 72V506L0 622Z" fill="url(#sideL)"/><path d="M1200 0L1060 72V506L1200 622Z" fill="url(#sideR)"/>')
    a(ceiling(ph != "night"))
    a('<path d="M140 74H1060" stroke="#20221d" stroke-width="6"/><path d="M0 0L140 73M1200 0L1060 73" stroke="#20221d" stroke-width="5"/>'
      '<path d="M140 74V506M320 74V506M790 74V506M1060 74V506M62 34V570M1126 40V560" stroke="#23261f" stroke-width="4"/>'
      '<path d="M140 502H1060M140 502L0 618M1060 502L1200 618" stroke="#8b8d80" stroke-width="9"/>')
    if ph == "day":
        a('<ellipse cx="570" cy="250" rx="420" ry="250" fill="url(#glow)"/>')

    # side window with a closed blind, left wall
    a('<path d="M14 118L58 130V414L14 440Z" fill="#1f211e"/>'
      + "".join(f'<path d="M17 {124 + i * 15.6:.1f}L55 {135 + i * 13.9:.1f}v8L17 {134 + i * 15.6:.1f}Z" fill="{"#f3f1e6" if ph != "night" else "#9aa3a6"}"/>' for i in range(20))
      + '<path d="M8 108L64 124V136L8 122Z" fill="#dcd6c6"/>')
    # wall map, left wall
    a('<path d="M78 196L126 204V374L78 396Z" fill="#e6ebe6" stroke="#7a8272" stroke-width="2"/><path d="M84 240Q96 226 104 246T120 250M84 290Q100 270 110 292T122 296M88 340Q98 322 120 330" stroke="#8fa9b5" stroke-width="2.5" fill="none"/>')

    # main window
    a('<rect x="360" y="98" width="420" height="304" fill="#1f211e"/><rect x="366" y="104" width="408" height="292" fill="#e9e7da"/>')
    if top:
        a(f'<g transform="translate(370 110)"><g clip-path="url(#pane)"><g transform="translate(-71 0) scale(1.19)">{window(w, now)}</g></g></g>')
        a('<path d="M370 284H770" stroke="#1f211e" stroke-width="5"/>')
        a("".join(f'<path d="M368 {117 + i * 8}H772" stroke="{"#fffdf4" if i % 2 else "#ece9dc"}" stroke-width="6"/>' for i in range(4)))
        # a few open slats, so it still reads as an office blind without hiding the weather
        a("".join(f'<path d="M368 {156 + i * 15}H772" stroke="#fffdf4" stroke-width="1.6" stroke-opacity=".5"/>' for i in range(16)))
        a('<path d="M418 112V394M722 112V394" stroke="#fffdf4" stroke-width="1.5" stroke-opacity=".7"/>')
    a('<rect x="346" y="90" width="448" height="17" rx="2" fill="#efe9d9"/><rect x="346" y="105" width="448" height="3" fill="#0003"/><rect x="352" y="398" width="436" height="10" fill="#efe9d9"/>')

    # wardrobe and books
    a('<path d="M798 200H1044V506H798Z" fill="#0003"/><rect x="804" y="196" width="234" height="310" fill="url(#cherry)"/>')
    a('<path d="M818 210Q822 290 816 384M842 206Q836 300 844 386M872 206Q880 280 870 386M900 206Q896 320 902 386M944 206Q950 300 942 386M974 206Q968 290 976 386M1004 206Q1010 320 1002 386M1024 206V386" stroke="#7c3512" stroke-opacity=".3" stroke-width="2" fill="none"/>')
    a('<path d="M921 204V392M804 392H1038M804 448H1038" stroke="#5d250c" stroke-width="3"/><path d="M804 196V506M1038 196V506" stroke="#7c3512" stroke-width="3"/>'
      '<rect x="799" y="194" width="244" height="9" fill="#c8702f"/><rect x="799" y="203" width="244" height="3" fill="#0004"/><circle cx="932" cy="220" r="4" fill="#2a1a10"/><circle cx="932" cy="220" r="1.5" fill="#c9a25a"/>')

    # torchiere floor lamp
    a('<path d="M1048 212V508" stroke="#151617" stroke-width="6"/><path d="M1010 196H1086Q1078 214 1048 216Q1018 214 1010 196Z" fill="#1b1c1e"/><path d="M1010 196H1086" stroke="#5a5d60" stroke-width="2"/>')

    # pictures, right wall
    a('<path d="M1076 190L1120 180V352L1076 340Z" fill="#8a4b22"/><path d="M1081 197L1115 189V342L1081 333Z" fill="#f2eee0"/>'
      '<path d="M1086 212L1110 207V322L1086 317Z" fill="#8cc3d6"/><path d="M1086 262L1096 240L1103 254L1110 242V290H1086Z" fill="#44698a"/><path d="M1086 288H1110V322L1086 317Z" fill="#d9e2c5"/><path d="M1090 214V314M1096 212V318" stroke="#2f3427" stroke-width="2.5"/>')
    a('<path d="M1136 206L1172 198V364L1136 354Z" fill="#1c1b1d"/><path d="M1141 213L1167 207V355L1141 348Z" fill="#4a3c78"/><path d="M1141 270Q1154 240 1167 262V310Q1152 290 1141 318Z" fill="#e2703a"/><path d="M1141 318Q1152 290 1167 310V355L1141 348Z" fill="#c23f5c"/>')

    # oak drawers with a binder and papers
    a('<path d="M1072 452L1096 444H1200V620H1096L1072 590Z" fill="#7d5220"/><path d="M1096 446H1200V622H1096Z" fill="url(#oak)"/><path d="M1066 444L1092 434H1200V448H1096Z" fill="#e0a953"/>'
      '<path d="M1096 504H1200M1096 562H1200" stroke="#7d5220" stroke-width="3"/><path d="M1138 474h26M1138 532h26M1138 590h26" stroke="#6b4519" stroke-width="5" stroke-linecap="round"/>'
      '<path d="M1096 436L1120 426H1196V438H1100Z" fill="#f4f2ea"/><path d="M1108 412H1190Q1196 418 1190 426H1108Z" fill="#26292c"/><path d="M1112 417H1186V422H1112Z" fill="#dcdad0"/>')

    # plant, on a low oak cabinet
    a('<rect x="146" y="462" width="160" height="50" fill="url(#oak)"/><rect x="142" y="456" width="168" height="8" fill="#e0a953"/>')
    a(ivy())

    # desk
    a('<ellipse cx="590" cy="662" rx="460" ry="16" fill="#0005"/>')
    a('<path d="M198 486H972L1008 532H164Z" fill="url(#desk)"/><path d="M260 498H900M230 516H820" stroke="#fff" stroke-opacity=".06" stroke-width="2"/>')
    a('<rect x="200" y="544" width="14" height="116" fill="url(#steel)"/><rect x="958" y="544" width="14" height="116" fill="url(#steel)"/>')
    a('<rect x="226" y="544" width="720" height="92" fill="url(#front)"/><rect x="164" y="532" width="844" height="13" fill="#8a4836"/><rect x="164" y="545" width="844" height="4" fill="#0006"/>')

    # monitor
    a('<ellipse cx="380" cy="511" rx="92" ry="8" fill="#0005"/><path d="M356 440H404L410 504H350Z" fill="#1b1d1f"/><rect x="306" y="500" width="148" height="9" rx="4" fill="#2b2e31"/>')
    a('<rect x="200" y="232" width="360" height="216" rx="8" fill="#17191a"/><path d="M208 233.5H552" stroke="#565b5e" stroke-width="2"/>')
    if top:
        a(f'<g transform="translate(212 244)"><g clip-path="url(#scr)">{screen}</g></g>')

    # desk clutter: pen cup, green ball, phone, paper tray
    a('<path d="M224 470L218 448M232 470L234 444M240 470L248 450" stroke="#c9a13b" stroke-width="4" stroke-linecap="round"/><path d="M216 468H250L247 508H219Z" fill="#26292b"/>'
      '<ellipse cx="560" cy="523" rx="16" ry="4" fill="#0005"/><circle cx="558" cy="508" r="15" fill="#5fae35"/><circle cx="553" cy="502" r="4.5" fill="#b5e38d" opacity=".8"/>'
      '<path d="M796 476H926L936 490H790Z" fill="#26292b"/><path d="M800 464H922V476H800Z" fill="#f4f2ea"/><path d="M806 455L918 458V466H804Z" fill="#dedbd0"/><path d="M800 470H922" stroke="#bdbaae" stroke-width="1.5"/>'
      '<path d="M932 500L940 476H976L988 506Q960 514 932 506Z" fill="#1d1f21"/><path d="M934 476Q958 462 984 476L982 484Q958 472 936 484Z" fill="#303437"/>'
      + "".join(f'<circle cx="{950 + c * 9}" cy="{489 + r * 6}" r="1.8" fill="#c8ccce"/>' for r in range(3) for c in range(3)))

    # side table with the tower-block lamp
    a('<path d="M32 578H46V680H32ZM150 578H164V680H150Z" fill="#b57a2f"/><path d="M22 560H174V580H22Z" fill="url(#oak)"/><path d="M22 560L36 546H162L174 560Z" fill="#e8b35c"/>')
    lit = ph != "day"
    a('<rect x="64" y="546" width="72" height="9" fill="#241a18"/><path d="M76 452H124L128 548H72Z" fill="#7e3227"/>'
      + "".join(f'<rect x="{81 + c * 15}" y="{462 + r * 17}" width="9" height="11" fill="{"#ffcf70" if lit else "#3d1712"}"/>' for r in range(5) for c in range(3))
      + f'<path d="M76 356H124L154 454H46Z" fill="url(#{"shadelit" if lit else "shade"})"/><path d="M46 454H154" stroke="#0003" stroke-width="2"/>')

    # after dark: dim everything but the view and the screen, then switch the lamps on
    if lit:
        night = ph == "night"
        a(f'<path fill-rule="evenodd" d="M0 0H{W}V{H}H0ZM370 110H770V390H560V232H370ZM212 244H548V436H212ZM76 356H124L154 454H46Z" fill="#0a1230" opacity="{.5 if night else .16}"/>')
        k = 1 if night else .5
        a(f'<ellipse cx="100" cy="440" rx="250" ry="210" fill="url(#lamp)" opacity="{.75 * k}"/><ellipse cx="1048" cy="150" rx="260" ry="130" fill="url(#lamp)" opacity="{.95 * k}"/>'
          f'<path d="M1012 196Q1048 184 1084 196Z" fill="#fff0c4"/><ellipse cx="380" cy="505" rx="260" ry="80" fill="url(#scrglow)" opacity="{k}"/>')

    # books go on after the lights, so their titles stay readable at night
    a(f'<g opacity="{.8 if ph == "night" else 1}">{books()}</g>')

    # weather plate under the sill
    text = f"Srinagar {temp}, {label.lower()}"
    pw = len(text) * 8 + 26
    a(f'<rect x="570" y="415" width="{pw}" height="29" rx="3" fill="#1f2522"/>'
      f'<text x="{570 + pw / 2:.0f}" y="435" text-anchor="middle" font-family="{SANS}" font-size="16" font-weight="600" fill="#f4ecd2">{text}</text>')

    # nameplate: this tile is the LinkedIn button
    a('<g transform="translate(296 68)"><path d="M316 462H602L608 468H310Z" fill="#0006"/><path d="M314 455H604L610 465H308Z" fill="#9a6a3b"/>'
      '<rect x="316" y="398" width="286" height="58" rx="4" fill="#121415"/><rect x="319" y="401" width="280" height="52" rx="2.5" fill="none" stroke="url(#brass)" stroke-width="1.8"/>'
      '<rect x="327" y="408" width="38" height="38" rx="5" fill="#0a66c2"/>'
      f'<text x="346" y="436" text-anchor="middle" font-family="{SANS}" font-size="26" font-weight="700" fill="#fff">in</text>'
      f'<text x="377" y="427" font-family="{SANS}" font-size="27" font-weight="700" fill="#f6dfa4" textLength="172" lengthAdjust="spacingAndGlyphs">Babar Zargar</text>'
      f'<text x="377" y="446" font-family="{SANS}" font-size="16" font-weight="500" fill="#fff" textLength="150" lengthAdjust="spacingAndGlyphs">Connect on LinkedIn</text>'
      '<path d="M572 418l9 9 -9 9" fill="none" stroke="#f6dfa4" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>')
    if tile == "room-nameplate":
        a('<clipPath id="plate"><rect x="316" y="398" width="286" height="58" rx="4"/></clipPath>'
          '<g clip-path="url(#plate)"><path class="glint" d="M270 398h26l-24 58h-26z" fill="#fff" opacity=".32"/></g>')
    a('</g>')

    a(chair(232, 562) + chair(446, 556))
    a(f'<rect width="{W}" height="{H}" fill="url(#vig)"/></g>')

    css = feed_css + (
        ".tw{animation:tw 4s ease-in-out infinite}@keyframes tw{50%{opacity:.35}}"
        ".sun{animation:sun 6s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes sun{50%{transform:scale(1.25)}}"
        ".cloud{animation:cloud 40s ease-in-out infinite alternate}@keyframes cloud{from{transform:translateX(-45px)}to{transform:translateX(60px)}}"
        ".rip{animation:rip 6s ease-in-out infinite}@keyframes rip{50%{transform:translateX(26px);opacity:.3}}"
        ".boat{animation:boat 48s linear -12s infinite}@keyframes boat{from{transform:translate(170px,206px)}to{transform:translate(460px,206px)}}"
        ".bob{animation:bob 3.4s ease-in-out infinite}@keyframes bob{50%{transform:translateY(2px) rotate(-1deg)}}"
        ".rain{animation:rain .8s linear infinite}@keyframes rain{to{transform:translate(-70px,275px)}}"
        ".snow{animation:snow 7s linear infinite}@keyframes snow{33%{transform:translate(12px,82px)}66%{transform:translate(-6px,164px)}to{transform:translate(10px,250px)}}"
        ".flash{opacity:0;animation:flash 9s infinite}@keyframes flash{0%,92%,95%,100%{opacity:0}93%{opacity:.5}96%{opacity:.25}}"
        ".glint{animation:glint 7s ease-in-out infinite}@keyframes glint{0%,70%{transform:none}100%{transform:translateX(420px)}}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}.boat{transform:translate(330px,206px)}}")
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
