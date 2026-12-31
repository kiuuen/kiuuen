#!/usr/bin/env python3
"""Draw the static signs under the room: pipe headers, status pills, icons.

Shares the font, palettes and pixel grid with room.py. Nothing here depends on
live counts, so this is run by hand after an edit, not by the workflow.
"""
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
from room import DARK, LIGHT, ROOT, Layer, text_width, write  # noqa: E402

OUT = ROOT / "assets/signs"
MOTION = "@media (prefers-reduced-motion:no-preference)"


def sign(width, height, scale, layers, palette, css=""):
    """Stack (css class, layer) pairs into one SVG."""
    for _, layer in layers:
        assert all(0 <= x < width and 0 <= y < height for x, y in layer), "sign is clipped"
    body = "".join(
        f'<g class="{name}">{layer.svg(palette)}</g>' if name else layer.svg(palette)
        for name, layer in layers)
    style = f"<style>{css}</style>" if css else ""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width * scale}" height="{height * scale}" '
           f'viewBox="0 0 {width} {height}" shape-rendering="crispEdges">{style}{body}</svg>\n')
    ET.fromstring(svg)
    return svg


# --- headers: the plumbing under the floor ---------------------------------

def pipe(layer, x, y, length):
    layer.rect(x, y, length, 1, "woodlit").rect(x, y + 1, length, 2, "wood")


def joint(layer, x, y):
    layer.rect(x, y - 1, 3, 5, "wood").rect(x, y - 1, 3, 1, "woodlit")


def building(palette):
    """A pipe that ends in a slow drip."""
    base, front = Layer(), Layer()
    base.text(0, 0, "building", "text")
    pipe(base, 0, 9, 116)
    base.rect(116, 9, 3, 1, "woodlit").rect(116, 10, 3, 4, "wood")
    for x in (0, 40, 80):
        joint(front, x, 9)
    front.rect(115, 14, 5, 1, "woodlit")
    css = (MOTION + "{.flow{animation:flow 7s infinite}.drip{animation:drip 7s infinite}}"
           "@keyframes flow{0%{transform:translateX(0);animation-timing-function:steps(28)}"
           "70%,100%{transform:translateX(112px)}}"
           "@keyframes drip{0%,71%{transform:none;opacity:0}"
           "72%{transform:none;opacity:1;animation-timing-function:steps(3)}"
           "88%{transform:translateY(3px);opacity:1}89%,100%{transform:translateY(3px);opacity:0}}")
    return sign(140, 20, 3, [
        ("", base), ("flow", Layer().rect(3, 10, 3, 1, "teal")), ("", front),
        ("drip", Layer().rect(117, 15, 1, 2, "teal"))], palette, css)


def open_source(palette):
    """A branch joining the main line."""
    base, front = Layer(), Layer()
    base.text(0, 0, "open source", "text")
    pipe(base, 0, 9, 140)
    base.rect(90, 0, 1, 9, "woodlit").rect(91, 0, 2, 9, "wood")
    for x in (0, 40, 137):
        joint(front, x, 9)
    front.rect(89, 0, 5, 1, "woodlit").rect(88, 8, 7, 5, "wood").rect(88, 8, 7, 1, "woodlit")
    css = (MOTION + "{.down{animation:down 7s infinite}.along{animation:along 7s infinite}}"
           "@keyframes down{0%{transform:none;animation-timing-function:steps(8)}"
           "25%,100%{transform:translateY(8px)}}"
           "@keyframes along{0%,30%{transform:none;animation-timing-function:steps(12)}"
           "70%,100%{transform:translateX(48px)}}")
    return sign(140, 14, 3, [
        ("", base), ("down", Layer().rect(91, 1, 1, 3, "teal")),
        ("along", Layer().rect(90, 10, 3, 1, "teal")), ("", front)], palette, css)


# --- pills: same marks as in the room --------------------------------------

MARKS = {
    "private": (["###", "#.#", "###"], {"#": "muted"}),            # hollow stone
    "active": ([".f.", "ff.", "fcf", ".c."], {"f": "flame", "c": "core"}),  # lit candle
    "merged": (["###", "###", "###"], {"#": "teal"}),              # solid stone
}


def pill(label, palette):
    width = text_width(label) + 13
    rows, colors = MARKS[label]
    layer = Layer().rect(1, 0, width - 2, 9, "line").rect(0, 1, width, 7, "line")
    layer.rect(1, 1, width - 2, 7, "brick")
    layer.bitmap(4, 6 - len(rows), rows, colors)
    layer.text(9, 2, label, "text")
    return sign(width, 9, 2, [("", layer)], palette)


# --- icons -----------------------------------------------------------------

ICONS = {
    "discovery": """
...eeee....
..essssee..
.esggssse..
.esgsssse..
.esssssse..
.eessssee..
..eessee...
...eeeeww..
.......www.
........www
.........w.""",
    "ingestion": """
lllllllllll
wwwwwwwwwww
.wwwwwwwww.
..wwwwwww..
...wwwww...
....www....
....www....
....lll....
...........
.....t.....
.....t.....""",
    "promotions": """
.eeeeeeeee.
.eggggggge.
.egmmmmmge.
.eggggggge.
.egmmmggge.
.eggggggge.
.egttgmmge.
.egttgggge.
.eggggggge.
.egeegeege.
.ee..e..ee.""",
    "console": """
lllllllllll
lkkkkkkkkkw
lkttttkkkkw
lkkkkkkkkkw
lkkktttttkw
lkkkkkkkkkw
lllllllllww
wwwwwwwwwww
....www....
..lllllll..
...........""",
}
INKS = {"e": "edge", "g": "ghost", "s": "sky", "w": "wood", "l": "woodlit",
        "t": "teal", "m": "ghostsh", "k": "screen"}


def icon(name, palette):
    return sign(11, 11, 2, [("", Layer().bitmap(0, 0, ICONS[name].split(), INKS))], palette)


def main():
    changed = 0
    for mode, palette in (("dark", DARK), ("light", LIGHT)):
        signs = {"building": building(palette), "open-source": open_source(palette)}
        signs.update((label, pill(label, palette)) for label in MARKS)
        signs.update((name, icon(name, palette)) for name in ICONS)
        for name, svg in signs.items():
            changed += write(OUT / f"{name}-{mode}.svg", svg)
    print(f"{changed} signs redrawn")


if __name__ == "__main__":
    main()
