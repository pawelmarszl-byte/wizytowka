"""Draw the broken tiles ("trencadís") used by albums with "styl": "mozaika".

    .venv/Scripts/python tools/mozaika.py

One seamless square of shards per colour: as <pattern>s for the drawings (app/templates/partials/gallery_tiles.html) and as
files for CSS backgrounds (app/static/img/mozaika/). The shards are Voronoi cells on a square that wraps around.
"""
from __future__ import annotations

import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIZE, CELLS, GROUT = 240, 7, 4.2
COLOURS = {
    "blue": ("#1b4f9c", "#2463b4", "#3b7cc9", "#173f80", "#5e9bd8", "#2b6fbe"),
    "sea": ("#1c7f86", "#2a979b", "#4fb3b0", "#17686f", "#83cbc4", "#238b90"),
    "sun": ("#f2a81d", "#f7bd45", "#e08f12", "#fbd277", "#eea02a", "#d9820f"),
    "red": ("#cf4b28", "#e0653b", "#b53b1d", "#ea8558", "#c2431f", "#d95a30"),
    "green": ("#5d9a3a", "#77b04a", "#477f2c", "#96c465", "#3b6d27", "#6aa540"),
    "white": ("#fffdf7", "#f8f1e2", "#efe5d0", "#ffffff", "#f3ead8", "#e6dac2"),
    "stone": ("#d9b98a", "#c9a472", "#e6cda3", "#b98f5c", "#d2ae7c", "#edd9b6"),
    "night": ("#16243f", "#1d3052", "#223a63", "#121d34", "#2a4675", "#192a49"),
    "mix": ("#2463b4", "#fffdf7", "#83cbc4", "#3b7cc9", "#f8f1e2", "#f7bd45", "#5e9bd8", "#1b4f9c", "#96c465", "#fffdf7", "#4fb3b0", "#e0653b"),
}


def clip(poly: list, nx: float, ny: float, d: float) -> list:
    """The part of a convex polygon where x * nx + y * ny <= d."""
    out = []
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        a, b = ax * nx + ay * ny - d, bx * nx + by * ny - d
        if a <= 0:
            out.append((ax, ay))
        if a * b < 0:
            t = a / (a - b)
            out.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    return out


def shards(rng: random.Random) -> list[list]:
    step = SIZE / CELLS
    seeds = [((i + rng.uniform(.08, .92)) * step, (j + rng.uniform(.08, .92)) * step) for i in range(CELLS) for j in range(CELLS)]
    around = [(x + dx, y + dy) for x, y in seeds for dx in (-SIZE, 0, SIZE) for dy in (-SIZE, 0, SIZE)]
    out = []
    for x, y in seeds:
        r = step * 2.2
        poly = [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)]
        for ox, oy in around:
            dx, dy = ox - x, oy - y
            far = (dx * dx + dy * dy) ** .5
            if 0 < far < r * 2:
                poly = clip(poly, dx / far, dy / far, (x * dx + y * dy) / far + far / 2 - GROUT / 2)
        out.append(poly)
    return out


def drawing(name: str) -> str:
    rng = random.Random(name)
    by_colour: dict[str, str] = {}
    last = None
    for poly in shards(rng):
        colour = rng.choice([c for c in COLOURS[name] if c != last])
        last = colour
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        for dx in (-SIZE, 0, SIZE):  # a shard over the edge comes back in on the other side
            for dy in (-SIZE, 0, SIZE):
                if max(xs) + dx > 0 and min(xs) + dx < SIZE and max(ys) + dy > 0 and min(ys) + dy < SIZE:
                    by_colour[colour] = by_colour.get(colour, "") + "M" + " ".join(f"{x + dx:.0f} {y + dy:.0f}" for x, y in poly) + "Z"
    grout = "#0d1628" if name == "night" else "#fbf6ea" if name != "white" else "#cdbfa3"
    return f'<path fill="{grout}" d="M0 0H{SIZE}V{SIZE}H0Z"/>' + "".join(f'<path fill="{c}" d="{d}"/>' for c, d in by_colour.items())


def main() -> None:
    files = ROOT / "app/static/img/mozaika"
    files.mkdir(parents=True, exist_ok=True)
    patterns = ""
    for name in COLOURS:
        art = drawing(name)
        (files / f"{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{SIZE}" height="{SIZE}" viewBox="0 0 {SIZE} {SIZE}">{art}</svg>\n', encoding="utf-8", newline="\n")
        patterns += (f'<pattern id="t-{name}" width="{SIZE}" height="{SIZE}" patternUnits="userSpaceOnUse">{art}</pattern>\n'
                     f'<pattern id="f-{name}" href="#t-{name}" patternTransform="scale(.5)"/>\n')
    (ROOT / "app/templates/partials/gallery_tiles.html").write_text(
        "{# Made by tools/mozaika.py: t-<colour> are broken tiles, f-<colour> the same in small pieces. #}\n"
        f'<svg class="defs" aria-hidden="true" focusable="false"><defs>\n{patterns}</defs></svg>\n', encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
