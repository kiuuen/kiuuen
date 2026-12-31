#!/usr/bin/env python3
"""Draw the pixel-art room on my profile from aggregate repository counts.

Standard library only. Nothing but counts and language names leaves this file:
titles, messages, URLs and label names are never stored, drawn or logged.

  token  $TELEMETRY_TOKEN, else `gh auth token`
  repo   $TELEMETRY_REPO,  else `git config telemetry.repo`

Exit 0: drawn, unchanged, or skipped (not configured, or GitHub is having a
moment; the existing files stay as they are). Exit 1: needs a human, e.g. an
expired token.
"""
import datetime as dt
import json
import math
import os
import random
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"
PROFILE = "kiuuen"
RAW = f"https://raw.githubusercontent.com/{PROFILE}/{PROFILE}/main/assets"
WEEKS = 12
AWAKE_HOURS = 72
RETRY_WAITS = (2, 4, 8, 15, 25)
DEADLINE = time.monotonic() + 200  # stay well inside the job's 5 minutes

# Only these labels are recognised. Anything else is counted as "other".
CATEGORIES = {
    "bug": "fixes", "type:bug": "fixes",
    "enhancement": "features", "type:feature": "features",
}
ROWS = ("fixes", "features", "other")


class Transient(Exception):
    """Worth trying again on the next run."""


class Broken(Exception):
    """Will not fix itself."""


# --- data ------------------------------------------------------------------

def run(*cmd):
    try:
        out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def get(path, token, what):
    """GET a JSON document. `what` is a neutral name that is safe to log."""
    request = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "profile-room",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    problem = "no response"
    for wait in (*RETRY_WAITS, None):
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                if response.status == 200:
                    return json.load(response)
                problem = f"HTTP {response.status}"  # 202: stats are being computed
        except urllib.error.HTTPError as error:
            problem = f"HTTP {error.code}"
            limited = error.code == 429 or (error.code == 403 and (
                error.headers.get("retry-after")
                or error.headers.get("x-ratelimit-remaining") == "0"))
            if limited:
                raise Transient(f"{what}: rate limited") from None
            if error.code < 500 and error.code != 408:
                raise Broken(f"{what}: {problem} (token expired or missing a permission?)") from None
        except (OSError, ValueError) as error:  # network trouble, truncated JSON
            problem = type(error).__name__
        if wait is None or time.monotonic() + wait > DEADLINE:
            break
        time.sleep(wait)
    raise Transient(f"{what}: {problem}")


def pages(path, token, what):
    items, page = [], 1
    while True:
        batch = get(f"{path}&per_page=100&page={page}", token, what)
        items += batch
        if len(batch) < 100:
            return items
        page += 1


def collect(repo, token):
    base = "/repos/" + urllib.parse.quote(repo)
    info = get(base, token, "repository")
    activity = get(base + "/stats/commit_activity", token, "commit activity")
    issues = pages(base + "/issues?state=all", token, "issues")
    languages = dict(get(base + "/languages", token, "languages"))
    for other in pages(f"/users/{PROFILE}/repos?type=owner", token, "public repositories"):
        if other["fork"] or other["private"] or other["full_name"] == repo:
            continue
        found = get(f"/repos/{other['full_name']}/languages", token, "public languages")
        for name, size in found.items():
            languages[name] = languages.get(name, 0) + size

    if len(activity) < WEEKS or not languages:
        raise Transient("incomplete statistics")

    tracker = {row: [0, 0] for row in ROWS}  # [closed, total]
    for issue in issues:
        if "pull_request" in issue:
            continue
        names = [label["name"] for label in issue["labels"]]
        row = next((CATEGORIES[n] for n in names if n in CATEGORIES), "other")
        tracker[row][0] += issue["state"] == "closed"
        tracker[row][1] += 1

    pushed = dt.datetime.fromisoformat(info["pushed_at"].replace("Z", "+00:00"))
    idle = dt.datetime.now(dt.timezone.utc) - pushed
    return {
        "weeks": [
            (dt.datetime.fromtimestamp(week["week"], dt.timezone.utc).month,
             sum(count > 0 for count in week["days"]))
            for week in activity[-WEEKS:]
        ],
        "tracker": tracker,
        "languages": sorted(languages, key=lambda n: (-languages[n], n))[:4],
        "awake": idle < dt.timedelta(hours=AWAKE_HOURS),
    }


# --- pixels ----------------------------------------------------------------

W, H, SCALE = 280, 134, 3
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()

DARK = {
    "brick": "#161b22", "glow": "#1d1f20", "text": "#b2c7d0", "muted": "#7697a8",
    "teal": "#9acccd", "line": "#30404b", "wood": "#3b4f5c", "woodlit": "#597583",
    "wax": "#e8eef0", "waxsh": "#b2c7d0", "wick": "#7697a8", "flame": "#f0b34a",
    "core": "#fff0c2", "sky": "#131d2b", "star": "#b2c7d0", "orb": "#e8eef0",
    "orbsh": "#b2c7d0", "ghost": "#e8eef0", "ghostsh": "#b2c7d0", "edge": "#7697a8",
    "face": "#0d1117", "screen": "#12262b", "case": "#597583", "casesh": "#3b4f5c",
    "ink": "#e8eef0", "b0": "#35626a", "b1": "#4a5a78", "b2": "#6b4f5e", "b3": "#5d6147",
}
LIGHT = {
    "brick": "#e9eef1", "glow": "#fbf3df", "text": "#33464f", "muted": "#557483",
    "teal": "#3f8c8f", "line": "#b2c7d0", "wood": "#8fa8b4", "woodlit": "#b2c7d0",
    "wax": "#ebe3cf", "waxsh": "#c4bfae", "wick": "#557483", "flame": "#e08f1f",
    "core": "#ffd978", "sky": "#dcedf2", "star": "#ffffff", "orb": "#f5c45c",
    "orbsh": "#e5a93a", "ghost": "#ffffff", "ghostsh": "#d3e0e6", "edge": "#557483",
    "face": "#22313a", "screen": "#22383e", "case": "#8fa8b4", "casesh": "#6b8796",
    "ink": "#ffffff", "b0": "#3f7880", "b1": "#5b6d90", "b2": "#8a6375", "b3": "#737a55",
}

FONT = {k: v.split("/") for k, v in {
    "A": ".#./#.#/###/#.#/#.#", "B": "##./#.#/##./#.#/##.", "C": ".##/#../#../#../.##",
    "D": "##./#.#/#.#/#.#/##.", "E": "###/#../##./#../###", "F": "###/#../##./#../#..",
    "G": ".###/#.../#.##/#..#/.###", "H": "#.#/#.#/###/#.#/#.#", "I": "#/#/#/#/#",
    "J": "..#/..#/..#/#.#/.#.", "K": "#.#/#.#/##./#.#/#.#", "L": "#../#../#../#../###",
    "M": "#...#/##.##/#.#.#/#...#/#...#", "N": "#..#/##.#/####/#.##/#..#",
    "O": ".#./#.#/#.#/#.#/.#.", "P": "##./#.#/##./#../#..", "Q": ".##./#..#/#..#/#.#./.#.#",
    "R": "##./#.#/##./#.#/#.#", "S": ".##/#../.#./..#/##.", "T": "###/.#./.#./.#./.#.",
    "U": "#.#/#.#/#.#/#.#/###", "V": "#.#/#.#/#.#/.#./.#.", "W": "#...#/#...#/#.#.#/##.##/#...#",
    "X": "#.#/#.#/.#./#.#/#.#", "Y": "#.#/#.#/.#./.#./.#.", "Z": "###/..#/.#./#../###",
    "0": "###/#.#/#.#/#.#/###", "1": ".#/##/.#/.#/.#", "2": "##./..#/.#./#../###",
    "3": "##./..#/.#./..#/##.", "4": "#.#/#.#/###/..#/..#", "5": "###/#../##./..#/##.",
    "6": ".##/#../###/#.#/###", "7": "###/..#/.#./.#./.#.", "8": "###/#.#/###/#.#/###",
    "9": "###/#.#/###/..#/##.", "+": ".../.#./###/.#./...", "#": "#.#/###/#.#/###/#.#",
    "-": ".../.../###/.../...", "/": "..#/..#/.#./#../#..", ".": "././././#", ",": "../../../.#/#.",
    " ": "../../../../..",
}.items()}

# Lettering for the name: two-pixel strokes, clipped corners.
NAME = {k: v.split("/") for k, v in {
    "k": "##....../##....../##....../##....../##...##./##..##../##.##.../####..../####..../##.##.../##..##../##...##.",
    "i": "##/##/../../##/##/##/##/##/##/##/##",
    "u": "......./......./......./......./##...##/##...##/##...##/##...##/##...##/##...##/#######/.####.#",
    "e": "......./......./......./......./.#####./##...##/##...##/#######/##...../##...../#######/.#####.",
    "n": "......./......./......./......./#.####./#######/##...##/##...##/##...##/##...##/##...##/##...##",
}.items()}

# A little wax ghost. The top three rows are left free for its wick.
GHOST = """
................
................
................
.....eeeeee.....
...eeggggggee...
..egggggggggse..
..egggggggggse..
.egggggggggggse.
.egggggggggggse.
.egggggggggggse.
.eggggggggggsse.
.eggsggggggssse.
eggggsggggggssse
eggggsgggsgggsse
egggggggggsggsse
egeggggeggggesse
.e.eeee.eeee.ee.
""".split()

MONITOR = """
.cccccccccccccccccc.
ccccccccccccccccccck
cckkkkkkkkkkkkkkcckk
cckssssssssssssscckk
cckssssssssssssscckk
cckssssssssssssscckk
cckssssssssssssscckk
cckssssssssssssscckk
cckssssssssssssscckk
cckssssssssssssscckk
cckssssssssssssscckk
ccccccccccccccccccck
cccccccccccccctcccck
.kkkkkkkkkkkkkkkkkk.
......kkkkkkkk......
....cccccccccccc....
""".split()


class Layer(dict):
    """A sparse grid of palette keys, drawn as run-length rectangles."""

    def rect(self, x, y, w, h, color):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self[i, j] = color
        return self

    def bitmap(self, x, y, rows, colors):
        for j, row in enumerate(rows):
            for i, char in enumerate(row):
                if char in colors:
                    self[x + i, y + j] = colors[char]
        return self

    def text(self, x, y, string, color):
        for char in string.upper():
            rows = FONT.get(char, FONT[" "])
            self.bitmap(x, y, rows, {"#": color})
            x += len(rows[0]) + 1
        return x - 1

    def svg(self, palette):
        for x, y in self:
            if not (0 <= x < W and 0 <= y < H):
                raise Broken("drawing leaves the canvas")
        runs = {}
        for (x, y), color in sorted(self.items(), key=lambda p: (p[0][1], p[0][0])):
            rows = runs.setdefault(color, [])
            if rows and rows[-1][1] == y and rows[-1][0] + rows[-1][2] == x:
                rows[-1][2] += 1
            else:
                rows.append([x, y, 1])
        return "".join(
            f'<path fill="{palette[color]}" d="'
            + "".join(f"M{x} {y}h{w}v1h-{w}z" for x, y, w in rows) + '"/>'
            for color, rows in runs.items())


def text_width(string):
    return sum(len(FONT.get(c, FONT[" "])[0]) + 1 for c in string.upper()) - 1


def stones_scale(tracker, columns=32):
    """How many items one stone stands for, so a row always fits."""
    return max(1, math.ceil(max(total for _, total in tracker.values()) / (columns * 2)))


def draw(data, palette, night):
    base = Layer()
    moving = []  # (css class, layer)
    dice = random.Random(7)

    # wall: a few loose brick corners, most of it left empty
    for y in range(4, 118, 8):
        for x in range(2 + (y // 8 % 2) * 8, W - 12, 16):
            if dice.random() < 0.22:
                base.rect(x, y, dice.choice((5, 9, 12)), 1, "brick")
                base.rect(x, y, 1, 4, "brick")

    # name
    x = 8
    for char in PROFILE:
        base.bitmap(x, 8, NAME[char], {"#": "text"})
        x += len(NAME[char][0]) + 2
    base.text(8, 26, "backend, cli, databases", "muted")

    # window
    wx, wy = 232, 4
    base.rect(wx, wy, 34, 26, "wood").rect(wx + 2, wy + 2, 30, 22, "sky")
    base.rect(wx - 2, wy + 26, 38, 2, "woodlit")
    disc = ["..####..", ".######.", "########", "########",
            "########", "########", ".######.", "..####.."]
    base.bitmap(wx + 20, wy + 4, disc, {"#": "orb"})
    if night:
        base.rect(wx + 23, wy + 6, 2, 2, "orbsh").rect(wx + 25, wy + 9, 1, 1, "orbsh")
        for i, (sx, sy) in enumerate(((5, 5), (11, 14), (7, 19), (25, 17), (12, 5))):
            moving.append((f"star s{i % 3}", Layer().rect(wx + sx, wy + sy, 1, 1, "star")))
    else:
        base.bitmap(wx + 20, wy + 4, ["........"] * 6 + disc[6:], {"#": "orbsh"})
        base.rect(wx + 5, wy + 12, 9, 2, "star").rect(wx + 7, wy + 10, 5, 2, "star")
    base.rect(wx + 16, wy + 2, 1, 22, "wood").rect(wx + 2, wy + 13, 30, 1, "wood")

    # shelf
    shelf = 74
    base.rect(6, shelf, 268, 1, "woodlit").rect(6, shelf + 1, 268, 2, "wood")
    for x in (14, 262):
        base.rect(x, shelf + 3, 3, 3, "wood").rect(x, shelf + 6, 2, 2, "wood")

    # candles: one per week, one step taller for every active day
    tall = ["..f..", ".ff..", ".fcf.", ".fcf.", "..c.."]
    lean = [".....", "..ff.", ".fcf.", ".fcf.", "..c.."]
    fire = {"f": "flame", "c": "core"}
    previous = None
    for i, (month, days) in enumerate(data["weeks"]):
        x = 24 + i * 13
        top = shelf - (2 + days * 3 if days else 2)
        if days:
            for gx in range(x - 5, x + 10):
                for gy in range(top - 11, top + 4):
                    near = (gx - x - 2) ** 2 + (gy - top + 4) ** 2 < 46
                    if near and (gx + gy) % 2 == 0:
                        base[gx, gy] = "glow"
        base.rect(x, top, 5, shelf - top, "wax").rect(x + 3, top, 2, shelf - top, "waxsh")
        if days:
            base.rect(x + 1, top, 1, 2, "waxsh").rect(x + 2, top - 1, 1, 1, "wick")
            if i == WEEKS - 1:  # this week's candle is the one still moving
                moving.append(("fa", Layer().bitmap(x, top - 6, tall, fire)))
                moving.append(("fb", Layer().bitmap(x, top - 6, lean, fire)))
            else:
                base.bitmap(x, top - 6, (tall, lean)[i % 2], fire)
        else:
            base.rect(x - 1, shelf - 1, 7, 1, "waxsh").rect(x + 2, top - 1, 1, 1, "wick")
        if month != previous:
            base.text(x - 3, shelf + 6, MONTHS[month - 1], "muted")
        previous = month

    # books: most used language at the bottom of the pile
    y = shelf
    for i, name in enumerate(data["languages"]):
        label = name[:18]
        width = max(46, text_width(label) + 14)
        x = 224 - width // 2 + (0, 3, -2, 1)[i]
        y -= 9
        base.rect(x, y, width, 9, f"b{i}")
        base.rect(x, y + 8, width, 1, "face" if night else "edge")
        base.rect(x + 2, y, 1, 8, "waxsh").rect(x + width - 3, y, 1, 8, "waxsh")
        base.text(x + (width - text_width(label)) // 2, y + 2, label, "ink")

    # tracker: one stone per item, solid once it is closed
    scale = stones_scale(data["tracker"])
    for r, row in enumerate(ROWS):
        closed, total = data["tracker"][row]
        y = 94 + r * 12
        base.text(8, y + 1, row, "text")
        full, count = round(closed / scale), math.ceil(total / scale)
        for n in range(count):
            sx, sy = 46 + n // 2 * 4, y + n % 2 * 4
            if n < full:
                base.rect(sx, sy, 3, 3, "teal")
            else:
                base.rect(sx, sy, 3, 3, "line")
                del base[sx + 1, sy + 1]
        base.text(46 + (count + 1) // 2 * 4 + 3, y + 1, f"{closed}/{total}", "muted")

    # floor, monitor on a crate, ghost
    base.rect(6, 131, 268, 1, "line")
    mx, my = 244, 103
    base.bitmap(mx, my, MONITOR, {"c": "case", "k": "casesh", "s": "screen", "t": "teal"})
    base.rect(mx - 1, 119, 22, 12, "wood").rect(mx - 1, 119, 22, 1, "woodlit")
    base.rect(mx + 1, 122, 18, 1, "line").rect(mx + 1, 126, 18, 1, "line")
    gx, gy = 220, 114
    base.bitmap(gx, gy, GHOST, {"e": "edge", "g": "ghost", "s": "ghostsh"})
    base.rect(gx + 7, gy + 2, 1, 1, "wick")
    if data["awake"]:
        for j, (indent, width) in enumerate(((0, 6), (2, 7), (2, 4))):
            base.rect(mx + 4 + indent, my + 4 + j * 2, width, 1, "teal")
        moving.append(("cursor", Layer().rect(mx + 11, my + 8, 2, 1, "ink")))
        for name, tip in (("fa", 7), ("fb", 8)):
            moving.append((name, Layer().rect(gx + tip, gy - 1, 1, 1, "flame")
                           .rect(gx + 7, gy, 2, 2, "flame").rect(gx + 15 - tip, gy + 1, 1, 1, "core")))
        base.rect(gx + 5, gy + 7, 2, 1, "face").rect(gx + 9, gy + 7, 2, 1, "face")
        moving.append(("eyes", Layer().rect(gx + 4, gy + 8, 2, 1, "face")
                       .rect(gx + 10, gy + 8, 2, 1, "face")))
        base.rect(gx + 7, gy + 10, 2, 1, "face")
        moving.append(("tear", Layer().rect(gx + 4, gy + 9, 1, 2, "teal")))
    else:
        base.rect(gx + 4, gy + 8, 3, 1, "face").rect(gx + 9, gy + 8, 3, 1, "face")
        base.rect(gx + 7, gy + 10, 2, 1, "face")
        zed = Layer()
        zed.text(gx + 17, gy - 8, "z", "muted")
        moving.append(("zed", zed))

    css = (
        ".fb{opacity:0}"
        "@media (prefers-reduced-motion:no-preference){"
        ".fa{animation:a 1.1s step-end infinite}.fb{animation:b 1.1s step-end infinite}"
        ".cursor{animation:a 1.4s step-end infinite}"
        ".eyes{animation:blink 5s step-end infinite}"
        ".tear{animation:fall 5s steps(5) infinite}"
        ".zed{animation:b 4s step-end infinite}"
        ".star{animation:dim 6s step-end infinite}.s1{animation-delay:-2s}.s2{animation-delay:-4s}"
        "}"
        "@keyframes a{0%{opacity:1}50%{opacity:0}}"
        "@keyframes b{0%{opacity:0}50%{opacity:1}}"
        "@keyframes blink{0%{opacity:1}94%{opacity:0}97%{opacity:1}}"
        "@keyframes dim{0%{opacity:1}70%{opacity:.3}}"
        "@keyframes fall{0%{transform:translateY(0);opacity:1}30%{transform:translateY(5px);opacity:1}"
        "31%,100%{transform:translateY(5px);opacity:0}}"
    )
    body = base.svg(palette) + "".join(
        f'<g class="{name}">{layer.svg(palette)}</g>' for name, layer in moving)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * SCALE}" height="{H * SCALE}" '
           f'viewBox="0 0 {W} {H}" shape-rendering="crispEdges"><style>{css}</style>{body}</svg>\n')
    ET.fromstring(svg)  # never hand over a malformed file
    return svg


# --- output ----------------------------------------------------------------

START, END = "<!-- room:start -->", "<!-- room:end -->"


def readme_block(data):
    active = sum(days for _, days in data["weeks"])
    closed = sum(c for c, _ in data["tracker"].values())
    total = sum(t for _, t in data["tracker"].values())
    scale = stones_scale(data["tracker"])
    stone = "one issue" if scale == 1 else f"{scale} issues"
    alt = (f"kiuuen: backend, CLI, databases. A pixel-art room where a small ghost sits by a monitor. "
           f"Commits on {active} of the last {WEEKS * 7} days; {closed} of {total} tracker items closed; "
           f"most used languages: {', '.join(data['languages'])}.")
    return f"""{START}
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="{RAW}/room-dark.svg">
  <img src="{RAW}/room-light.svg" width="{W * SCALE}" alt="{alt}">
</picture>

<sub>candle = week, height = days with commits · stone = {stone}, solid = closed · books = top languages · [redrawn every 8h](.github/workflows/room.yml)</sub>
{END}"""


def write(path, content):
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)
    return True


def main():
    repo = os.environ.get("TELEMETRY_REPO") or run("git", "config", "--get", "telemetry.repo")
    token = os.environ.get("TELEMETRY_TOKEN") or run("gh", "auth", "token")
    if not repo or not token:
        print("::warning::TELEMETRY_REPO or TELEMETRY_TOKEN is not set; leaving the room as it is.")
        return 0
    try:
        data = collect(repo, token)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        if readme.count(START) != 1 or readme.count(END) != 1:
            raise Broken("README.md has lost its room markers")
        before, rest = readme.split(START)
        after = rest.split(END)[1]
        # everything is built before anything is written
        files = {
            ROOT / "assets/room-dark.svg": draw(data, DARK, night=True),
            ROOT / "assets/room-light.svg": draw(data, LIGHT, night=False),
            ROOT / "README.md": before + readme_block(data) + after,
        }
    except Transient as problem:
        print(f"::warning::{problem}; leaving the room as it is.")
        return 0
    except Broken as problem:
        print(f"::error::{problem}")
        return 1
    changed = [write(path, content) for path, content in files.items()]
    print("room redrawn" if any(changed) else "nothing changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
