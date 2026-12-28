"""Draw a place from above, as an SVG: its houses, trees and water, the sun, and where everyone stands and moves.
Used by tools/board.py. The place and its people come from layout.json (tools/layout.py says how they are written).

A place's "map" is the part to draw, in metres: [left, near, right, far]. Without one it is whatever holds every
spot within 25 metres of the main camera. "close" is a smaller part of it, where people stand too near together for
the first map to show. Anyone outside a map is drawn at its edge, with an arrow pointing out.
"""

import math
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import view  # noqa: E402

FAR = 25  # metres: a spot further off than this doesn't stretch the map
INK, SUN = "#3a2f28", "#c98a12"
ORDER = {"flat": 0, "box": 1, "house": 2, "door": 3, "tree": 4, "palm": 4}
ROUND = ((0, 2.1), (0, -1.3), (1.5, 0.4), (-1.5, 0.4), (1.2, 1.8), (-1.2, 1.8), (1.2, -1.1), (-1.2, -1.1), (0, 3.3), (0, -2.5),
         (2.6, 1.2), (-2.6, 1.2), (2.4, -0.8), (-2.4, -0.8))  # where a label may go round its dot, the best place first


def window(place, close=False):
    """(left, near, right, far) of the part to draw."""
    if place.get("close" if close else "map"):
        return place["close" if close else "map"]
    near = [p for p in place["spots"].values() if math.hypot(p[0], p[1]) <= FAR]
    near += [p for t in place.get("things", []) for p in t.get("base", []) + [t[k] for k in ("at", "from", "to") if k in t]
             if math.hypot(p[0], p[1]) <= FAR]
    xs, ys = [p[0] for p in near] or [-5, 5], [p[1] for p in near] or [0, 10]
    return [min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2]


def spot_of(place, now):
    at = now["at"]
    return (place["spots"][at] if isinstance(at, str) else at)[:2]


def called(place, at):
    """What a spot is called. One that is only numbers is called after the nearest spot that has a name."""
    if isinstance(at, str):
        return at
    return min(place["spots"], key=lambda name: math.dist([*place["spots"][name], 0][:3], [*at, 0][:3]), default="")


def standing(place, beat):
    """{who: (x, y)} for everyone who can be seen in a beat; those drawn together stand side by side."""
    out, by = {}, {}
    for who, now in beat["who"].items():
        if "at" in now:
            out[who] = tuple(spot_of(place, now))
    for who, now in beat["who"].items():
        if now.get("with") in out:
            x, y = out[now["with"]]
            by[now["with"]] = by.get(now["with"], 0) + 1
            out[who] = (x - 0.95 * by[now["with"]], y)
    return out


def looking(place, beat, who, here):
    """Which way someone faces, as a direction on the map."""
    way = beat["who"][who].get("faces") or beat["who"].get(beat["who"][who].get("with"), {}).get("faces", "us")
    flat = {"left": (-1, 0), "right": (1, 0), "us": (0, -1), "away": (0, 1)}
    if way in flat:
        return flat[way]
    to = here.get(way) or place["spots"].get(way) or (here[who][0] + 1, here[who][1])
    dx, dy = to[0] - here[who][0], to[1] - here[who][1]
    long = math.hypot(dx, dy) or 1
    return dx / long, dy / long


def numbers(first, last):
    """The beats from one to another, as a reader counts them: "3" or "3–5"."""
    return first.lstrip("b") + ("" if first == last else "–" + last.lstrip("b"))


def stops(place, plan, name, who):
    """Where someone is through the beats of a place: [{"where": words, "beat": the first one, "first": its id, "last": id, "seen": or hidden}]."""
    out = []
    for beat in plan["beats"]:
        now = beat["who"].get(who)
        if beat["place"] != name or not now:
            continue
        host = beat["who"].get(now.get("with"), now)
        where = now.get("hidden") or (called(place, host["at"]) if "at" in host else "")
        if out and out[-1]["where"] == where:
            out[-1]["last"] = beat["id"]
        else:
            out.append({"where": where, "beat": beat, "first": beat["id"], "last": beat["id"], "seen": "hidden" not in now})
    return out


class Map:
    """One map being drawn. Everything is put in metres and turned into the picture's own units, y downwards."""

    def __init__(self, lay, name, close):
        self.place = lay["places"][name]
        self.left, self.near, self.right, self.far = window(self.place, close)
        self.wide, self.deep = self.right - self.left, self.far - self.near
        self.big, self.out, self.taken = self.wide / 26, [], []  # big: the size of the writing

    def at(self, p):
        return p[0] - self.left, self.far - p[1]

    def label(self, x, y, words, size=1.0, away=0):
        """Write next to a point, where it covers the least of what is there already. `away`: how big its dot is."""
        size *= self.big
        wide, best = 0.55 * size * len(words), None
        for n, (dx, dy) in enumerate(ROUND if away else ((0, 0), (0, 1.4), (0, -1.4), (0, 2.8), (0, -2.8))):
            cx = x + dx * (away or size) + (math.copysign(wide / 2, dx) if away and abs(dx) > 1.3 else 0)
            cy = y + dy * (away or size)
            box = (cx - wide / 2, cy - 0.8 * size, cx + wide / 2, cy + 0.25 * size)
            over = sum(max(0, min(box[2], b[2]) - max(box[0], b[0])) * max(0, min(box[3], b[3]) - max(box[1], b[1])) for b in self.taken)
            over += 9 * size * size * (box[0] < 0 or box[1] < 0 or box[2] > self.wide or box[3] > self.deep)
            if best is None or over + n * 0.02 * size * size < best[0]:
                best = (over + n * 0.02 * size * size, cx, cy, box)
        self.taken.append(best[3])
        self.out.append(f'<text x="{best[1]:.2f}" y="{best[2]:.2f}" font-size="{size:.2f}" fill="{INK}" text-anchor="middle" '
                        f'stroke="#fffaf0" stroke-width="{size * 0.24:.2f}" paint-order="stroke">{escape(words)}</text>')

    def thing(self, thing):
        """Draw one thing of the place. Returns the middle of the part of it that shows."""
        kind = thing["kind"]
        if kind in view.GROWS:
            x, y = self.at(thing["at"])
            self.out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{thing["crown"] / 2:g}" fill="#6f8f4e" fill-opacity=".38" '
                            f'stroke="#4f6b35" stroke-width=".08"/>'
                            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{thing["trunk"] / 2:g}" fill="#6e553c"/>')
            return thing["at"]
        if kind == "door":
            (x0, y0), (x1, y1) = self.at(thing["from"]), self.at(thing["to"])
            self.out.append(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="#4a2c17" stroke-width=".4"/>')
            return [(a + b) / 2 for a, b in zip(thing["from"], thing["to"])]
        points = thing.get("base") or thing["shape"]
        fill = {"flat": thing.get("colour", "#9cc5d0"), "box": "#a59a86", "house": "#c39a63"}[kind]
        self.out.append('<polygon points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in map(self.at, points))
                        + f'" fill="{fill}" stroke="{INK}" stroke-width=".06" stroke-opacity=".5"/>')
        inside = [p for p in points if self.left <= p[0] <= self.right and self.near <= p[1] <= self.far] or points
        return [sum(p[k] for p in inside) / len(inside) for k in (0, 1)]

    def sun(self, words):
        turn = math.radians(self.place["sun"]["from"])
        x, y = self.wide * 0.92, self.deep * 0.09
        dx, dy = -math.sin(turn) * self.wide * 0.1, math.cos(turn) * self.wide * 0.1
        self.out.append(f'<g stroke="{SUN}" stroke-width="{self.big * .22:.2f}" fill="{SUN}"><circle cx="{x:.2f}" cy="{y:.2f}" '
                        f'r="{self.big * .7:.2f}"/><line x1="{x:.2f}" y1="{y:.2f}" x2="{x + dx:.2f}" y2="{y + dy:.2f}"/></g>')
        self.taken.append((x - self.big, y - self.big, x + self.big, y + self.big))
        if words:
            self.label(x + dx * 1.5, y + dy * 1.5, "sun", 0.85)

    def dot(self, man, p, way=None):
        """Mark someone's place, with the way they face. Returns the middle of the mark and its size."""
        r = self.big * (1.1 if man["tall"] > 3 else 0.66)
        x, y = self.at(p)
        cx, cy = min(max(x, r * 1.8), self.wide - r * 1.8), min(max(y, r * 1.8), self.deep - r * 1.8)
        if abs(cx - x) + abs(cy - y) > r:
            long = math.hypot(x - cx, y - cy)
            way = ((x - cx) / long, -(y - cy) / long)
        if way:
            dx, dy = way[0], -way[1]
            self.out.append(f'<polygon points="{cx + dx * r * 1.75:.2f},{cy + dy * r * 1.75:.2f} {cx - dy * r * .8:.2f},{cy + dx * r * .8:.2f} '
                            f'{cx + dy * r * .8:.2f},{cy - dx * r * .8:.2f}" fill="{man["colour"]}"/>')
        self.out.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{man["colour"]}" stroke="#fff" stroke-width="{self.big * .13:.2f}"/>')
        self.taken.append((cx - r, cy - r, cx + r, cy + r))
        return cx, cy, r

    def ways(self, lay, plan, name):
        """Everyone's way through all the beats of the place, each stop with the beats they spend there. A step so short that its
        dot would lie on the last one is no new stop."""
        marks = []
        for who in sorted(lay["people"], key=lambda w: -lay["people"][w]["tall"]):
            man, line, before = lay["people"][who], [], None
            for stop in stops(self.place, plan, name, who):
                if stop["seen"]:
                    p = standing(self.place, stop["beat"])[who]
                    x, y = self.at(p)
                    if before and math.hypot(x - line[-1][0], y - line[-1][1]) < 0.66 * self.big:
                        marks[-1][3] = stop["last"]
                    else:
                        line.append((x, y))
                        marks.append([man, p, stop["first"], stop["last"]])
                before = stop["seen"]
            self.out += [f'<line x1="{a:.2f}" y1="{b:.2f}" x2="{c:.2f}" y2="{d:.2f}" stroke="{man["colour"]}" stroke-width="{self.big * .15:.2f}" '
                         f'stroke-dasharray="{self.big * .5:.2f} {self.big * .35:.2f}"/>' for (a, b), (c, d) in zip(line, line[1:])]
        spots, said = [(*self.dot(man, p), numbers(first, last)) for man, p, first, last in marks], []
        for x, y, r, words in spots:
            if not any(words == w and math.hypot(x - a, y - b) < 4 * r for a, b, w in said):  # one number for a huddle
                self.label(x, y, words, 1.0, r)
                said.append((x, y, words))


def svg(lay, plan, name, beat=None, close=False, people=True):
    """The place as an SVG. With a beat: who stands where in it. Without: everyone's way through all its beats, or, with
    people=False, the place alone and the names of its things."""
    m = Map(lay, name, close)
    drawn = [t for t in m.place.get("things", []) if t["kind"] != "flat" or view.grounded(t)]
    middles = [(m.thing(t), t) for t in sorted(drawn, key=lambda t: ORDER[t["kind"]])]
    if "sun" in m.place:
        m.sun(words=not beat and not close)
    if beat:
        here = standing(m.place, beat)
        for who, p in sorted(here.items(), key=lambda h: -lay["people"][h[0]]["tall"]):
            m.dot(lay["people"][who], p, looking(m.place, beat, who, here))
    elif people:
        m.ways(lay, plan, name)
    if not beat and not (people and close):
        for middle, thing in middles:
            x, y = m.at(thing.get("label") or middle)
            if thing.get("name") and 0 < x < m.wide and 0 < y < m.deep:
                m.label(x, y, thing["name"], 0.95)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {m.wide:g} {m.deep:g}" font-family="system-ui,sans-serif" role="img" '
            f'aria-label="{escape(m.place.get("name", name))} from above"><rect width="{m.wide:g}" height="{m.deep:g}" fill="#dcc7a2"/>'
            + "".join(m.out) + "</svg>")
