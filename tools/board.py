"""Put a stage's work on one page to approve: one file that opens on a phone, with every picture inside it.

    python3 tools/board.py layout SHOW_DIR EPISODE_DIR OUT.html                # the layout pack
    python3 tools/board.py roughcut SHOW_DIR EPISODE_DIR FILM.mp4 OUT.html     # the rough cut, to watch and answer
    python3 tools/board.py keyframes SHOW_DIR EPISODE_DIR OUT.html             # every start and end still, in order
    python3 tools/board.py motion SHOW_DIR EPISODE_DIR FILM.mp4 OUT.html       # the picked takes, joined, to watch and answer

The layout pack holds the set map (for a long fight one for every few shots), the scale lineup, a rough picture of the start and end of every
shot (and of the moments on the way through a long one), the continuity sheet (who is where in each beat, what they hold, their face, the light
and the state of things) and every face the story needs. Draw its pictures first (tools/layout.py draw). The page of the rough cut has the film in it
(tools/roughcut.py), smaller, with a few plain questions about the story, a bar of how long every shot is, and for each one who does what,
what its camera reacts to and what we hear; tap a shot to play it. The keyframe board shows
the picked stills (takes.json, under picks, stills and ends) in the order the viewer sees them, in the light the film shows them
in, and says how each shot joins the one before. The page of the takes has the film that they make (tools/assemble.py, with --review), and
beside each shot its start still, a moment of every piece that the edit cuts it into, and what the checks found there (tools/takes.py): once
for the small takes, and again for the sharp ones, since each of those is a new take.

Dust, damage and tiredness are what gets lost on the way from the story to the pictures, and no check can see them. So the board and the page of
the takes say what should show on whom (a beat's "state": tools/beats.py), first from where on, and then beside every picture.

What only the person can decide goes at the top: "ask" in layout.json, a list of questions. So does "answers": what
they asked for, and which shot shows it ({"Same size": "shot 11, after he is thrown out"}). The page also says what the
automatic checks found, and what they can't measure, so nothing is approved over a fault nobody mentioned. If the layout says that
an upright cut will be made ("upright"), both pages show what it keeps of every picture.
"""

import base64
import re
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble  # noqa: E402
import beats  # noqa: E402
import budget  # noqa: E402
import episode  # noqa: E402
import grade  # noqa: E402
import hear  # noqa: E402
import images  # noqa: E402
import keyframes  # noqa: E402
import layout  # noqa: E402
import light  # noqa: E402
import scale  # noqa: E402
import setmap  # noqa: E402
import stage  # noqa: E402
import standins  # noqa: E402
import takes  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

ON_A_MAP, A_FEW = 10, 3  # beats whose steps can be told apart on one map; and how many poses or cameras are named, before they are only counted
STYLE = """
:root{color-scheme:light;--ink:#2c2521;--soft:#6d615a;--line:#e3d9cf;--paper:#fbf7f1;--card:#fff;--mark:#a4551f}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1080px;margin:0 auto;padding:20px 16px 64px}
h1{font-size:1.6rem;line-height:1.2;margin:.2em 0}h2{font-size:1.25rem;margin:2.2em 0 .4em}h3{font-size:1.02rem;margin:0}
p{margin:.4em 0 .8em}.soft{color:var(--soft)}
.ask{background:#fff3df;border:1px solid #efd3a4;border-radius:12px;padding:12px 16px;margin:16px 0}
.ask.calm{background:#eef4ee;border-color:#cfdfcf}
.ask ol,.ask ul{margin:.4em 0;padding-left:1.3em}.ask li{margin:.35em 0}
img,svg{display:block;width:100%;height:auto;border-radius:8px}
.shot,.beat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin:14px 0}
.pair{display:grid;gap:10px;margin-top:8px}.pair figure{margin:0}
figcaption{font-size:.95rem;margin-top:5px}figcaption b{color:var(--mark)}
.join{font-size:.9rem;color:var(--soft);margin:2px 4px}
.beat{display:grid;gap:10px}
dl{margin:.4em 0 0;font-size:.95rem}dt{font-weight:600;margin-top:.45em}dd{margin:0}
summary{cursor:pointer;color:var(--mark)}details ul{margin:.3em 0;padding-left:1.2em}
.key{display:inline-block;width:.8em;height:.8em;border-radius:50%;margin-right:.35em;vertical-align:-.05em}
.ways{margin:.8em 0;padding:0;list-style:none}.ways li{margin:.5em 0}.gap{margin-top:1.4em}
.faces{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:12px}
.faces figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px}
.cuts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px 8px}.cuts figure{margin:0}.cuts figcaption{font-size:.8rem;color:var(--soft)}
.covered{position:relative;overflow:hidden;border-radius:8px}
.covered::before,.covered::after{content:"";position:absolute;background:rgba(20,18,25,.34)}
.covered::before{left:0;right:0;bottom:0;height:var(--below)}.covered::after{right:0;top:0;bottom:var(--below);width:var(--right)}
.pair.tall{grid-template-columns:1fr 1fr}.pair.tall.one{max-width:50%}
.pair.tall.many{grid-template-columns:repeat(3,1fr)}.pair.tall figcaption{font-size:.85rem}
.more{max-width:420px;margin:0 auto}
.good{color:#2f6b34}.bad{color:#a3271d}
.film{position:sticky;top:0;z-index:2;background:var(--paper);padding:6px 0 8px;margin:0 -4px}
video{display:block;width:100%;max-height:46vh;border-radius:8px;background:#000}video.tall{max-height:62vh}
button{font:inherit;font-size:.95rem;color:var(--mark);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:4px 12px;
cursor:pointer}
.bar{display:flex;gap:2px;margin-top:6px}.bar button{flex:1 1 0;min-width:0;padding:6px 0;font-size:.72rem;border-radius:4px;overflow:hidden;position:relative}
.bar i{position:absolute;top:0;bottom:0;width:1px;background:var(--mark);opacity:.6}.bar .now i{background:#fff;opacity:1}
.bar .now{background:var(--mark);color:#fff}.shot[data-from]{scroll-margin-top:48vh}.shot.now{border-color:var(--mark)}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:8px}
.beside{display:grid;grid-template-columns:repeat(2,1fr);gap:6px;margin-top:8px}.beside figure{margin:0}
.beside figcaption{font-size:.8rem;margin-top:2px;color:var(--soft)}
.head{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:4px}
table{width:100%;border-collapse:collapse;font-size:.95rem}
td,th{text-align:left;vertical-align:top;padding:7px 10px 7px 0;border-top:1px solid var(--line)}
@media(min-width:720px){.cuts{grid-template-columns:repeat(6,1fr)}.beside{grid-template-columns:repeat(4,1fr)}.pair.two{grid-template-columns:1fr 1fr}.beat{grid-template-columns:320px 1fr}}
"""


def picture(path, wide=960, alt="", upright=False):
    """A picture as an <img> that carries its own data, no wider than `wide`; or, `upright`, what a 9:16 cut from its middle keeps."""
    cut = "crop=ih*9/16:ih," if upright else ""
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-vf", f"{cut}scale='min({wide},iw)':-2:flags=area",
                          "-q:v", "5", "-f", "image2", "-c:v", "mjpeg", "-"], capture_output=True)
    if run.returncode:
        raise Refused(f"can't read {path}: {run.stderr.decode()[-200:]}")
    return f'<img alt="{escape(alt)}" src="data:image/jpeg;base64,{base64.b64encode(run.stdout).decode()}">'


def framed(lay, plan, path, alt):
    """One picture of the film as an <img>; in an upright film, with what buttons and text will cover drawn over it."""
    over = layout.clear(lay, plan)
    return f'<div class="covered" style="--below:{over["below"]:.0%};--right:{over["right"]:.0%}">{picture(path, 540, alt)}</div>' if over else (
        picture(path, alt=alt))


def first_up(words):
    return words[:1].upper() + words[1:]


def joined(shot, same):
    """How a shot joins the one before it, in words. `same` is whether it starts on that one's last picture."""
    kind = shot.get("transition")
    return ({"flash": "A white flash hides the change."}.get(kind) or (first_up(kind) + "." if kind else None)
            or ("In between: " + shot["gap"] if shot.get("gap") else None)
            or ("Straight on, through the same camera." if same else "Cut: the same moment, seen another way."))


def travels(lay, plan, shot):
    """How a shot's camera moves, in words, or "" if it stays where it is."""
    first, last = (lay["places"][next(b for b in plan["beats"] if b["id"] == shot["beats"][end])["place"]] for end in (0, -1))
    return shot.get("camera_move") or view.travel(first, beats.camera(shot, 0), beats.camera(shot, -1), into=last)


def bears(lay, on):
    """What should show on people, in words: "The hero: dust on his back; the giant: a torn sleeve"."""
    return first_up("; ".join(f"{lay['people'][who]['name']}: {how}" for who, how in on.items()))


def marks(lay, plan):
    """What should show on everyone, and from where on: the top of the pages with the stills and with the takes. Nothing but an eye can check it."""
    now, on, states = {}, {}, beats.on_them(plan)
    for f in beats.frames(plan, middle=True):
        beat = next(b for b in plan["beats"] if b["id"] == f["beat"])
        for who, how in ((who, states[f["beat"]].get(who)) for who, there in beat["who"].items() if beats.seen(there)):
            if how != now.get(who):
                since = "" if f["which"] == "start" else f"the {f['which'].split()[0]} of "  # a shot can have more than one middle
                on.setdefault(who, []).append(f"{how or 'nothing any more'}, from {since}{f['shot']} on")
                now[who] = how
    if not on:
        return ["<p>The plan puts no dust, damage or tiredness on anybody. If somebody falls, runs or fights in it, that is missing.</p>"
                ] if plan.get("fight") else []
    return ["<h2>What should show on them</h2>", '<p class="soft">Dust, damage and tiredness stay on whoever got them, until the story takes them '
            "off again. No check can see them, so look for them in every picture below.</p>", '<ul class="ways">' + "".join(
                f"<li>{key(lay['people'][who])}<b>{escape(first_up(lay['people'][who]['name']))}</b>: {escape('; '.join(some))}.</li>"
                for who, some in on.items()) + "</ul>"]


def shot_cards(lay, plan, frames, file_of, waits=(), on=None):
    """The board: each shot with its pictures, how its camera moves, and how it joins the one before. Those that wait are rough still. `on` gives what
    should show on people in a picture that isn't."""
    by_id, out, last = {b["id"]: b for b in plan["beats"]}, [], None
    for n, shot in enumerate([s for s in plan["shots"] if s.get("beats")], 1):
        mine = [f for f in frames if f["shot"] == shot["id"]]
        if last:
            out.append(f'<p class="join">{escape(joined(shot, mine[0]["same"]))}</p>')
        figures = []
        for f in mine:
            what = beats.says(shot, f["which"], by_id[f["beat"]])
            star = " <b>This picture is the thumbnail.</b>" if plan.get("thumbnail") == keyframes.name_of(f) else ""
            waiting_yet = (f["shot"], f["which"]) in waits
            rough = "<b>Not painted yet: this is its rough frame.</b> " if waiting_yet else ""
            shows = escape(bears(lay, on(f))) if on and not waiting_yet else ""
            figures.append(f'<figure>{framed(lay, plan, file_of(f), what)}<figcaption><b>{first_up(f["which"])}</b> {rough}{escape(what)}{star}'
                           + (f"<br><b>Should show</b> {shows}." if shows else "") + "</figcaption></figure>")
        moves = travels(lay, plan, shot)
        side = (" two" if len(mine) > 1 else "") if not layout.clear(lay, plan) else " tall" + {1: " one", 3: " many"}.get(len(mine), "")
        out.append(f'<section class="shot"><h3>{n}. {escape(shot["picture"])}</h3><div class="soft">{escape(shot["id"])} · '
                   f'{shot["seconds"]:g} s{" · the camera " + escape(moves) if moves else ""}</div>'
                   f'<div class="pair{side}">{"".join(figures)}</div></section>')
        last = shot
    return out


def thumbnail(lay, plan, file_of):
    """The thumbnail, if it is a still of its own: it belongs to no shot."""
    own = beats.poster(plan)
    if not own:
        return []
    what = beats.says(own, "start", next(b for b in plan["beats"] if b["id"] == own["beats"][0]))
    return ["<h2>The thumbnail</h2>", '<p class="soft">The picture people will choose the film by. It is a still of its own, not in the film.</p>',
            f'<section class="shot"><figure style="margin:0">{picture(file_of(beats.stills(plan)[-1]), alt=what)}<figcaption>{escape(what)}'
            '</figcaption></figure></section>']


def cuts(lay, plan, frames, file_of, waits=()):
    """What an upright cut (a Short) from their middle keeps of the pictures, side by side, if one will be made."""
    if not lay.get("upright"):
        return []
    called = [(first_up(layout.called(f["shot"])) if f["shot"] == beats.THUMBNAIL else f"{f['shot']} {f['which']}")
              + (", rough" if (f["shot"], f["which"]) in waits else "") for f in frames]
    return ["<h2>As a Short, 9:16</h2>", '<p class="soft">The middle of every picture, as an upright cut keeps it.</p>',
            '<div class="cuts">' + "".join(
                f"<figure>{picture(file_of(f), 270, name, upright=True)}<figcaption>{escape(name)}</figcaption></figure>"
                for f, name in zip(frames, called)) + "</div>"]


def key(man):
    return f'<span class="key" style="background:{man["colour"]}"></span>'


def listed(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def doing(lay, now, place, on=""):
    """What the continuity sheet says of one person in one beat, in a place of the layout; `on` is what has happened to them."""
    if "hidden" in now:
        says = [f"out of sight: {now['hidden']}"]
    else:
        faces = now.get("faces")
        says = [f"beside {lay['people'][now['with']]['name']}" if "with" in now else setmap.called(place, now["at"]),
                f"faces {lay['people'].get(faces, {}).get('name', faces)}" if faces else "",
                f"face: {now['face']}" if now["face"] != beats.FACELESS else ""]
    return "; ".join(filter(None, says + [f"{thing} {where}" for thing, where in now.get("props", {}).items()] + [f"on them: {on}"] * bool(on)))


def runs(every, some):
    """Some of the beats as a reader counts them: "Beat 4", "Beats 1–3 and 7"."""
    out = []
    for n, beat in enumerate(every):
        if beat["id"] in some:
            if out and out[-1][1] == n - 1:
                out[-1][1] = n
            else:
                out.append([n, n])
    return f"Beat{'s' if len(some) > 1 else ''} " + listed([setmap.numbers(every[a]["id"], every[b]["id"]) for a, b in out])


def lights(lay, plan):
    """The light of all the pictures, in words: a camera can have one of its own."""
    seen, by_id = {}, {b["id"]: b for b in plan["beats"]}
    for f in beats.frames(plan, middle=True):
        beat = by_id[f["beat"]]
        seen.setdefault(view.lit_by(lay["places"][beat["place"]], beat, f["camera"]), set()).add(f["beat"])
    if len(seen) == 1:
        return [f"<p>The light is the same all through: {escape(next(iter(seen)))}.</p>"]
    return ["<p>The light changes:</p>", '<ul class="ways">' + "".join(
        f"<li><b>{runs(plan['beats'], them)}</b>: {escape(light)}</li>" for light, them in seen.items()) + "</ul>"]


def continuity(lay, plan):
    """The light, and one card per beat: the map with everyone in place, and what each one does, holds and shows."""
    out, on = lights(lay, plan), beats.on_them(plan)
    for beat in plan["beats"]:
        same = {}
        for who, now in beat["who"].items():
            same.setdefault(doing(lay, now, lay["places"][beat["place"]], on[beat["id"]].get(who, "")), []).append(lay["people"][who])
        people = [f'<dt>{"".join(map(key, men))}{escape(first_up(listed([m["name"] for m in men])))}</dt><dd>{escape(says)}</dd>'
                  for says, men in same.items()]
        state = ", ".join(f"{k} {v}" for k, v in beats.things(plan, beat).items() if v != "none")
        more = [f"<dt>Also</dt><dd>{escape(state)}</dd>"] if state else []
        out.append(f'<section class="beat"><div>{setmap.svg(lay, plan, beat["place"], beat)}</div><div>'
                   f'<h3>{escape(beat["id"].lstrip("b"))}. {escape(beat["what"])}</h3><dl>{"".join(people + more)}</dl></div></section>')
    return out


def stretches(plan, name):
    """The beats of a place, a few shots at a time, each time as a plan of its own: the steps of a long fight are too many for one map. Each goes on
    from the beat that the last one ended on, as its shots do."""
    here, shots = [b for b in plan["beats"] if b["place"] == name], [s for s in plan["shots"] if s.get("beats")]
    at = {beat["id"]: n for n, beat in enumerate(here)}
    starts, count = {at[s["beats"][0]] for s in shots if at.get(s["beats"][0])}, max(1, round(len(here) / ON_A_MAP))
    edges = sorted({min(starts, key=lambda n: abs(n - part * len(here) / count)) for part in range(1, count)}) if starts else []
    return [{**plan, "beats": here[first:last + 1], "shots": [s for s in shots if first <= at.get(s["beats"][0], -1) < last]}
            for first, last in zip([0, *edges], [*edges, len(here)])]


def journeys(lay, plan, name):
    """Where each person is through the beats of a place, in words: the key to the numbers on the map."""
    out, same = [], {}
    for who, man in lay["people"].items():
        way = "; ".join(f"{s['where']} ({setmap.numbers(s['first'], s['last'])})" for s in setmap.stops(lay["places"][name], plan, name, who))
        if way:
            same.setdefault(way, []).append(man)
    for way, men in same.items():
        out.append(f'<li>{"".join(map(key, men))}<b>{escape(first_up(listed([m["name"] for m in men])))}</b>: {escape(way)}</li>')
    return out


def faces(show, lay, plan, cast):
    """Every face the beats ask for, once each, with the beats that use it."""
    out = []
    for (who, face), where in sorted(beats.faces(plan).items(), key=lambda u: list(lay["people"]).index(u[0][0])):
        sheet = cast.get(who, {}).get("expressions", {}).get(face)
        shown = picture(Path(show) / sheet, 360, face) if sheet and (Path(show) / sheet).is_file() else "<p>not made yet</p>"
        out.append(f'<figure>{shown}<figcaption><b>{escape(first_up(face))}</b> {escape(first_up(lay["people"][who]["name"]))}'
                   f'<br><span class="soft">beat{"s" if len(where) > 1 else ""} {", ".join(bid.lstrip("b") for bid in where)}</span>'
                   '</figcaption></figure>')
    return out


def verdict(found, fine, lay, plan=None):
    if not found:
        also = " An upright cut still shows whoever each picture is about." if lay.get("upright") else (
            " No face and no blow lies where YouTube's buttons and text are." if plan and layout.clear(lay, plan) else "")
        return f'<p class="good">{escape(fine + also)}</p>'
    return f'<p class="bad">The checks found {len(found)} thing{"s" if len(found) > 1 else ""} to fix:</p><ul>' + "".join(
        f"<li>{escape(line)}</li>" for line in found) + "</ul>"


def by_eye(lines):
    """What no check can measure, so that whoever looks at the page knows where to look."""
    return "<p>Judge these by eye: the checks can't measure them.</p><ul>" + "".join(
        f"<li>{escape(line)}</li>" for line in lines) + "</ul>" if lines else ""


def page(title, body):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
            f'initial-scale=1"><title>{escape(title)}</title><style>{STYLE}</style></head><body><main>' + "\n".join(body)
            + "</main></body></html>\n")


def asked(lay):
    """The two boxes at the top: what the person decides, and where to see what they asked for."""
    out = []
    if lay.get("ask"):
        out.append('<div class="ask"><h3>What you decide</h3><ol>' + "".join(f"<li>{escape(q)}</li>" for q in lay["ask"]) + "</ol></div>")
    if lay.get("answers"):
        out.append('<div class="ask calm"><h3>What you asked for, and where to see it</h3><ul>' + "".join(
            f"<li><b>{escape(what)}:</b> {escape(where)}</li>" for what, where in lay["answers"].items()) + "</ul></div>")
    return out


def besides(show, lay):
    """What else a layout has for the person to decide on, such as a logo ("more")."""
    return [part for one in lay.get("more", []) for part in (
        f"<h2>{escape(one['title'])}</h2>", f"<p>{escape(one['says'])}</p>",
        f'<div class="more">{picture(Path(show) / one["file"], 720, one["title"])}</div>')]


def layout_pack(show, ep):
    show, ep = Path(show), Path(ep)
    lay, plan, cast = layout.opened(show, ep)
    frames = beats.stills(plan, middle=True)
    missing = [str(layout.picture(ep, f)) for f in layout.drawn(plan) if not layout.picture(ep, f).is_file()]
    if missing or not (ep / "layout" / "lineup.jpg").is_file():
        raise Refused(f"draw the pictures first (layout.py draw): {', '.join(missing[:3]) or 'no lineup'}")
    title = f"{plan['title']}: the layout"
    body = [f"<h1>{escape(title)}</h1>", '<p class="soft">Where everyone is, how big they are and what each camera sees, before '
            "any picture is painted. The pictures here are rough on purpose: cut-outs pasted in place, to scale.</p>", *asked(lay),
            *(['<p class="soft">Whoever has no sheet yet is a stand-in in plain shapes: judge where they are and how big, not how they look. '
               "Sheets are made once the rough cut is approved.</p>"] if any(map(standins.waits, [
                   pose for man in images.read(ep / "layout.json")["people"].values() for pose in man["poses"].values()])) else []),
            verdict(layout.problems(show, lay, plan, cast), "The automatic checks pass: everyone is placed, in shot, on their own side, "
                    "the same size on every camera, and nobody vanishes.", lay, plan),
            *(["<p class=\"soft\">The film is made upright, 9:16. What is a little darker in the pictures, at the lower and the right edge, is where "
               "buttons and text will lie over them.</p>"] if layout.clear(lay, plan) else []), *besides(show, lay)]
    where = {b["id"]: b["place"] for b in plan["beats"]}
    for name, place in lay["places"].items():
        first = next((f for f in frames if where[f["beat"]] == name), None)
        sun = view.lit(view.light(place, view.camera(place, first["camera"]))) if first else ""
        parts, order = stretches(plan, name), [s["id"] for s in plan["shots"] if s.get("beats")]
        body += [f"<h2>The set map: {escape(place.get('name', name))}</h2>", '<p class="soft">The place from above.</p>',
                 *([f"<p><b>The light.</b> {escape(sun)}</p>"] if sun else []),
                 setmap.svg(lay, plan, name, people=False), '<h3 class="gap">Where they stand, and how they move</h3>',
                 '<p class="soft">Each number is the beat, or beats, someone spends there. An arrow at the edge: further off.</p>']
        for part in parts:
            if len(parts) > 1:
                first, last = (order.index(part["shots"][end]["id"]) + 1 for end in (0, -1))
                body.append(f'<p class="gap"><b>Shot{f"s {first} to {last}" if last > first else f" {first}"}, beats '
                            f'{setmap.numbers(part["beats"][0]["id"], part["beats"][-1]["id"])}</b></p>')
            body += [setmap.svg(lay, part, name, close="close" in place), f'<ul class="ways">{"".join(journeys(lay, part, name))}</ul>']
    tall = ", ".join(f"{m['name']} {m['tall']:g} m" for m in sorted(lay["people"].values(), key=lambda m: m["tall"]))
    body += ["<h2>The sizes</h2>", f'<p>{escape(first_up(tall))}, beside {escape(lay["landmark"]["name"])}, {lay["landmark"]["tall"]:g} m. '
             "Every picture is measured against this one.</p>", picture(ep / "layout" / "lineup.jpg", 1280, "everyone side by side"),
             "<h2>The shots, start and end</h2>", *shot_cards(lay, plan, frames, lambda f: layout.picture(ep, f)),
             *thumbnail(lay, plan, lambda f: layout.picture(ep, f)), *cuts(lay, plan, frames, lambda f: layout.picture(ep, f)),
             "<h2>The faces</h2>", '<p class="soft">Every expression the story needs, drawn before it is needed.</p>',
             '<div class="faces">' + "".join(faces(show, lay, plan, cast)) + "</div>",
             "<h2>The continuity sheet</h2>", '<p class="soft">What must stay the same from one shot to the next.</p>', *continuity(lay, plan)]
    return page(title, body)


def waiting(show, ep, frames, files):
    """{(shot, which): why} for the pictures that can't be painted yet: the ones that were left open when the rest was approved, and an end
    whose start waits, because it is made from that."""
    left, out = stage.still_open(show, ep), {}
    for f in frames:
        why = left.get(keyframes.name_of(f)) or (out.get((f["shot"], "start")) if f["which"] == "end" else None)
        if why and not files[f["shot"], f["which"]]:
            out[f["shot"], f["which"]] = why
    return out


def keyframe_board(show, ep):
    show, ep = Path(show), Path(ep)
    lay, plan, _ = layout.opened(show, ep)
    picks, frames = images.load_takes(ep), beats.stills(plan)
    files = {(f["shot"], f["which"]): images.keyframe(picks, f) for f in frames}
    waits = waiting(show, ep, frames, files)
    missing = [f"{shot} {which}" for (shot, which), file in files.items()
               if (shot, which) not in waits and (not file or not (show / file).is_file())]
    if missing:
        raise Refused(f"no picked still yet for: {', '.join(missing)}")
    files = {at: light.still(show, ep, lay, plan, f, files[at]) if files[at] else
             grade.shown(show, f, layout.picture(ep, f).resolve().relative_to(show.resolve()))
             for f in frames for at in [(f["shot"], f["which"])]}
    file_of, title, (found, unsure) = lambda f: files[f["shot"], f["which"]], f"{plan['title']}: the keyframes", scale.seen(show, ep)
    names = [f"{shot} {which}" for shot, which in waits]
    found = [line for line in found if line not in {f"{name}: no picked still yet" for name in names}] + takes.colours_of_stills(show, ep)
    they = ("picture is", "its rough frame stands in for it") if len(names) == 1 else ("pictures are", "their rough frames stand in for them")
    rough = [f"<p>{len(names)} {they[0]} not painted yet, so {they[1]}: {escape(listed(names))}. {escape(next(iter(waits.values())))}.</p>"
             ] if names else []
    body = [f"<h1>{escape(title)}</h1>", '<p class="soft">The start and end of every shot, in the order you will see them. If the story '
            "doesn't read here, video won't fix it.</p>", *asked(lay),
            verdict(found, "The automatic checks pass: everyone who should be there is, at the size "
                    "the lineup gives them, in the colours of their sheet.", lay), by_eye(unsure), *marks(lay, plan),
            *rough, *shot_cards(lay, plan, beats.frames(plan), file_of, waits, lambda f: takes.should_show(show, lay, plan, f["shot"], f["which"])),
            *thumbnail(lay, plan, file_of),
            *cuts(lay, plan, frames, file_of, waits)]
    return page(title, body)


QUESTIONS = ("Does the story read?", "Does everyone do something in every shot?", "Is anything too long, too short or in the wrong place?")
BOTH_WAYS = "Does the fight go both ways?"
PLAY = """<script>
const film = document.getElementById("film"), text = document.getElementById("data").textContent;
film.src = URL.createObjectURL(new Blob([Uint8Array.from(atob(text), c => c.charCodeAt(0))], {type: "video/mp4"}));
document.querySelectorAll("[data-at]").forEach(b => b.onclick = () => { film.currentTime = +b.dataset.at + 0.02; film.play(); });
film.ontimeupdate = () => document.querySelectorAll("[data-from]").forEach(
  e => e.classList.toggle("now", film.currentTime >= +e.dataset.from && film.currentTime < +e.dataset.to));
</script>"""


def player(path, moments):
    """(a film that plays in the page, small enough for a phone; the pictures in it at some moments, in seconds, one after the other). The page
    makes a file of the film first: a phone doesn't play one out of a text."""
    wanted, (wide, high) = [round(at * assemble.FPS) for at in moments], view.picture_size(path)
    across, still = (854, 480) if wide > high else (540, 240)
    with tempfile.TemporaryDirectory() as tmp:
        small = Path(tmp) / "small.mp4"
        chosen = "+".join(f"eq(n,{n})" for n in sorted(set(wanted)))
        assemble.ffmpeg("-i", str(path), "-vf", f"scale='min({across},iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(small),
                        "-vf", f"select='{chosen}',scale={still}:-2:flags=area", "-fps_mode", "passthrough", "-q:v", "5", str(Path(tmp) / "%04d.jpg"))
        data = base64.b64encode(small.read_bytes()).decode()
        stills = {n: base64.b64encode(file.read_bytes()).decode() for n, file in zip(sorted(set(wanted)), sorted(Path(tmp).glob("*.jpg")))}
    shown = [f'<img alt="" src="data:image/jpeg;base64,{stills[n]}">' if n in stills else "" for n in wanted]
    tall = "" if wide > high else ' class="tall"'
    return f'<video id="film"{tall} controls playsinline preload="auto"></video><script type="text/plain" id="data">{data}</script>', shown


def unpainted(show, ep, plan, cast):
    """What is still drawn in plain shapes, or not at all, in words, one line for each kind. Of more than a few it only says how many."""
    lay = images.read(ep / "layout.json")
    waits = standins.waiting(show, lay, plan, cast)
    names, where = {who: man["name"] for who, man in lay["people"].items()}, {b["id"]: b["place"] for b in plan["beats"]}
    used = {(where[f["beat"]], view.camera(lay["places"][where[f["beat"]]], f["camera"])["from"]) for f in beats.frames(plan, middle=True)}

    def by(pairs):
        out = {}
        for of, what in pairs:
            out.setdefault(of, []).append(what)
        return out

    def few(some, kind):
        return listed([f"'{one}'" for one in some]) if len(some) <= A_FEW else f"{len(some)} {kind}"
    poses = by(waits.get("poses", []))
    whole = [names[who] for who, some in poses.items() if len(some) == len(lay["people"][who]["poses"])]
    out = [f"No sheet yet, so a stand-in: {listed(whole)}."] if whole else []
    out += [f"{first_up(names[who])}, {few(some, 'poses')}: stand-ins." for who, some in poses.items() if names[who] not in whole]
    out += [f"{first_up(lay['places'][place].get('name', place))}, seen from {few(some, 'cameras')}: plain shapes."
            for place, some in by(one for one in waits.get("cameras", []) if tuple(one) in used).items()]
    faces = [f"{names[who]} {', '.join(some)}" for who, some in by(waits.get("faces", [])).items()]
    return out + ([f"Faces that are on no sheet yet: {'; '.join(faces)}."] if faces else [])


def exchange(lay, plan):
    """What each side does in every shot of the fight, side by side. Whoever is ahead of the threat at some time stands on the side of the hero."""
    fight, rows = plan.get("fight"), []
    if not fight:
        return []
    threat, shots = fight["threat"], [beats.shot_of(plan, sid) for sid in episode.fought(plan)]
    other = next((who for shot in shots for who in shot.get("cast", []) if who != threat), threat)
    sides, leads = list(dict.fromkeys(fight.get("sides", {}).get(at, who) for at, who in (("left", other), ("right", threat)))), beats.ahead(plan)
    sides = [[who] if who == threat else list(dict.fromkeys([who, *(one for one in leads.values() if one in lay["people"] and one != threat)]))
             for who in sides]

    def called(who):
        return first_up(lay["people"].get(who, {}).get("name", who))
    for shot in shots:
        does = []
        for side in sides:
            acts = [(who, beats.does(shot, who) or (shot.get("threat_seen", "") if who == threat else "")) for who in side]
            does.append(first_up("; ".join(f"{lay['people'][who]['name']} {what}" for who, what in acts if what)) if len(side) > 1 else acts[0][1])
        does = [what or "–" for what in does]
        if leads:  # a shot begins on the beat that the last one ended on, so what counts is where it goes from there
            now = [leads[b] for b in shot.get("beats", [])[1:] or shot.get("beats", []) if b in leads]
            does.append(", then ".join(called(who) for who in dict.fromkeys(now)) or "–")
        rows.append(f"<tr><td>{escape(shot['id'])}</td>{''.join(f'<td>{escape(what)}</td>' for what in does)}</tr>")
    names = [first_up(listed([lay["people"].get(who, {}).get("name", who) for who in side])) for side in sides]
    heads = "".join(f"<th>{escape(head)}</th>" for head in [*names, *(["Who is ahead"] if leads else [])])
    return ["<h2>The fight, both ways</h2>", '<p class="soft">What each side does, shot by shot. Neither should only stand there and take it.</p>',
            f"<table><tr><th></th>{heads}</tr>{''.join(rows)}</table>"]


def in_pieces(lay, shot):
    """How a shot is cut, in words."""
    return "; ".join(f"{round(p['until'] - p['at'], 2):g} s" + (
        f", closer on {lay['people'][p['on']]['name']}" if "on" in p else ", closer" if beats.close(p) else "") for p in beats.pieces(shot))


def bar(shots, starts):
    """The strip under a film, with a button as long as every shot, and a line in it at every cut inside one."""
    return '<div class="bar">' + "".join(
        f'<button style="flex-grow:{shot["seconds"]:g}" data-at="{at:g}" data-from="{at:g}" data-to="{at + shot["seconds"]:g}" '
        f'title="{escape(shot["id"])}, {shot["seconds"]:g} s">{n}'
        + "".join(f'<i style="left:{p["at"] / shot["seconds"]:.1%}"></i>' for p in beats.pieces(shot)[1:]) + "</button>"
        for n, (shot, at) in enumerate(zip(shots, starts), 1)) + "</div>"


def played(n, shot, at, pictures, says):
    """The card of a shot below its film: what it is, a button that plays it, its pictures, and what is said of it, as HTML."""
    return (f'<section class="shot" data-from="{at:g}" data-to="{at + shot["seconds"]:g}"><h3>{n + 1}. {escape(shot["picture"])}</h3>'
            f'<div class="head"><button data-at="{at:g}">Play it</button>'
            f'<span class="soft">{escape(shot["id"])} · {shot["seconds"]:g} s</span></div>{pictures}<dl>{says}</dl></section>')


def facts(what, *lines):
    """Something that is said of a shot, and the lines of it, as HTML; or nothing."""
    return f"<dt>{escape(what)}</dt>" + "".join(f"<dd>{escape(line)}</dd>" for line in lines) if lines else ""


def things(n):
    return f"{n} thing{'s' if n > 1 else ''} to look at"


def begin(shots):
    """When every shot begins, in seconds, and how long they are together."""
    out = [0]
    for shot in shots:
        out.append(out[-1] + shot["seconds"])
    return out


def rough_page(show, ep, film):
    """The rough cut, to watch and answer: the film, the questions, and what every shot of it is meant to do."""
    show, ep = Path(show), Path(ep)
    lay, plan, cast = layout.opened(show, ep)
    if not Path(film).is_file():
        raise Refused(f"make the film first (tools/roughcut.py): {film}")
    found = [line for lines in stage.checks(show, ep, stage.ROUGH, film).values() for line in lines]
    shots, primary, starts = plan["shots"], episode.languages(plan)[0], begin(plan["shots"])
    plays, stills = player(film, [at + share * shot["seconds"] for shot, at in zip(shots, starts) for share in (0.08, 0.5, 0.92)])
    same, cards = {f["shot"] for f in beats.frames(plan) if f["which"] == "start" and f["same"]}, []
    sounds, music, lines = {}, hear.turns(plan), [episode.narration(shot, primary, primary) for shot in shots]
    for _, shot, beat in hear.heard(plan):  # each where it is first heard
        turn = [f"the music: {music[beat['id']]}"] if music[beat["id"]] else []
        sounds.setdefault(shot["id"], []).extend(turn + beat.get("hear", {}).get("sounds", []))
    for n, (shot, at) in enumerate(zip(shots, starts)):
        if n:
            cards.append(f'<p class="join">{escape(joined(shot, shot["id"] in same))}</p>')
        acts, moves, line = {}, shot.get("beats") and travels(lay, plan, shot), episode.narration(shot, primary, primary).strip()
        for who in shot.get("does", {}):
            acts.setdefault(beats.does(shot, who), []).append(lay["people"][who]["name"] if who in lay["people"] else who)
        says = [(first_up(listed(them)), what) for what, them in acts.items()]
        says += [("The camera", moves + (f"; it reacts to {shot['reacts_to']}" if shot.get("reacts_to") else ""))] if moves else []
        says += [("Cut into", in_pieces(lay, shot))] if shot.get("cuts") else []
        says += [("We hear", "; ".join(sounds[shot["id"]]))] if sounds.get(shot["id"]) else []
        says += [("The line", f"“{line}”")] if line else []
        cards.append(played(n, shot, at, f'<div class="three">{"".join(stills[3 * n:3 * n + 3])}</div>', "".join(facts(*one) for one in says)))
    long, short = (pick(shots, key=lambda s: s["seconds"]) for pick in (max, min))
    waits, limit = unpainted(show, ep, plan, cast), budget.limit(images.read(show / "production.json"), show, ep)
    title, questions = f"{plan['title']}: the rough cut", (*QUESTIONS, *([BOTH_WAYS] if plan.get("fight") else []), *lay.get("ask", []))
    body = [f"<h1>{escape(title)}</h1>", '<p class="soft">The whole episode, moving, at its true length, before anything is paid for. It is rough on '
            "purpose: cut-outs that slide over the set, and a temporary voice. Judge the story, the lengths and the moves, not the looks.</p>",
            f'<div class="film">{plays}{bar(shots, starts)}</div>',
            f'<p class="soft">{len(shots)} shots, {starts[-1]:g} s, {sum(map(episode.words, lines))} words to say. The bar shows how long each '
            f'one is{", with a line at every cut inside one" if any(s.get("cuts") for s in shots) else ""}: tap one to play it. The shortest is '
            f'{escape(short["id"])}, {short["seconds"]:g} s; the longest {escape(long["id"])}, {long["seconds"]:g} s.</p>',
            f'<div class="ask"><h3>What you decide</h3><ol>{"".join(f"<li>{escape(q)}</li>" for q in questions)}</ol>'
            "<p>Your yes lets the first paid picture be made, and the stills and takes will follow this cut. Spent so far: "
            f"${images.spent(images.load_takes(ep)):.2f} of ${limit:.2f}.</p></div>", *asked({"answers": lay.get("answers")}),
            verdict(found, "The automatic checks pass: nobody is in a picture twice, no action is shown twice, sizes hold at every cut, "
                    "everyone in a picture has something to do, every camera that moves says why, and nobody speaks while we see their mouth.", {}),
            *(["<h2>Not painted yet</h2>", '<p class="soft">Whatever has no picture is drawn in plain shapes. This is what gets painted first.</p>',
               "<ul>" + "".join(f"<li>{escape(line)}</li>" for line in waits) + "</ul>"] if waits else []),
            *exchange(lay, plan), "<h2>Shot by shot</h2>", *cards, PLAY]
    return page(title, body)


MOVING = ("Does every shot move as it would in real life, and tell its part of the story?",
          "Is everyone as big beside the others as in the still next to it, in every piece?",
          "Does everyone have on them what the list says: dust, damage, tiredness?")


def moments(shot):
    """When to look at a shot, in seconds from its start: once in every piece that the edit cuts it into, and at its end; or three times in one that it
    doesn't cut."""
    parts, long = beats.pieces(shot), shot["seconds"]
    return [share * long for share in (0.08, 0.5, 0.92)] if len(parts) == 1 else [*((p["at"] + p["until"]) / 2 for p in parts), 0.97 * long]


def take_page(show, ep, film):
    """The picked takes, joined, to watch and answer: beside each shot its start still, what has to show on whom, and what the checks found."""
    show, ep = Path(show), Path(ep)
    lay, plan, _ = layout.opened(show, ep)
    log, prod, shots = images.load_takes(ep), images.read(show / "production.json"), [s for s in plan["shots"] if s.get("beats")]
    picks, starts = log.get("picks", {}).get("shots", {}), begin(plan["shots"])
    missing = [s["id"] for s in shots if not picks.get(s["id"]) or not (show / picks[s["id"]]).is_file()]
    if missing:
        raise Refused(f"no picked take yet for: {', '.join(missing)}")
    if not Path(film).is_file():
        raise Refused(f"put the picked takes together first (tools/assemble.py, with --review): {film}")
    long = assemble.seconds_of(film)
    if abs(long - starts[-1]) > 0.5:
        raise Refused(f"the film is {long:g} s long and the plan {starts[-1]:g} s: put the picked takes together again (tools/assemble.py)")
    found, eyes = [line for lines in takes.picked(show, ep).values() for line in lines], takes.eyes(show, ep)
    looks = [(shot["id"], at, at + t) for shot, at in zip(plan["shots"], starts) if shot in shots for t in moments(shot)]
    plays, stills = player(film, [t for _, _, t in looks])
    first = {f["shot"]: f for f in beats.frames(plan) if f["which"] == "start"}
    cards, sharp = [], int(re.sub(r"\D", "", prod["resolution"]["final"]) or 0)
    for n, (shot, at) in enumerate(zip(plan["shots"], starts)):
        if shot not in shots:
            continue
        sid = shot["id"]
        still = images.keyframe(log, first[sid])
        seen = [("The still", picture(light.still(show, ep, lay, plan, first[sid], still), 480))] if still else []
        seen += [(f"{t - at:.2f} s", img) for (one, _, t), img in zip(looks, stills) if one == sid]
        mine, bad = ([line.partition(": ")[2].removeprefix(f"{Path(picks[sid]).name}: ") for line in lines if line.partition(":")[0] == sid]
                     for lines in (eyes, found))
        on = bears(lay, takes.should_show(show, lay, plan, sid))
        cards.append(played(n, shot, at, '<div class="beside">' + "".join(
            f"<figure>{img}<figcaption>{escape(what)}</figcaption></figure>" for what, img in seen) + "</div>",
            facts("Should show", *([on] if on else [])) + facts("By eye", *mine) + (
                f"<dt>The checks</dt><dd><details><summary>{things(len(bad))}</summary><ul>{''.join(f'<li>{escape(line)}</li>' for line in bad)}</ul>"
                "</details></dd>" if bad else "")))
    small, title = [s for s in shots if view.picture_size(show / picks[s["id"]])[1] < sharp], f"{plan['title']}: the takes"
    body = [f"<h1>{escape(title)}</h1>", '<p class="soft">Every shot as it was filmed, joined as the film will play them. Judge how they move, how big '
            "everyone is and what is on them. The sound is judged later.</p>", f'<div class="film">{plays}{bar(plan["shots"], starts)}</div>',
            f'<p class="soft">{len(plan["shots"])} shots, {starts[-1]:g} s. The bar shows how long each one is: tap one to play it.</p>',
            f'<div class="ask"><h3>What you decide</h3><ol>{"".join(f"<li>{escape(q)}</li>" for q in MOVING)}</ol><p>'
            + (f"{len(small)} of its takes are small ones, to judge the movement by. Your yes lets the sharp ones be made, and as each of those is a new "
               "take, this page comes once more. " if small else "")
            + f"Spent so far: ${images.spent(log):.2f} of ${budget.limit(prod, show, ep):.2f}.</p></div>",
            f'<p class="bad">The checks found {things(len(found))}: {"it stands at its shot" if len(found) == 1 else "they stand at their shots"} below.</p>'
            if found else verdict([], "The automatic checks pass: everyone is there, as big as in the stills and beside whoever they touch, in their own "
                                  "colours, and every shot still moves where it is cut.", {}), *marks(lay, plan),
            "<h2>Shot by shot</h2>", *cards, PLAY]
    return page(title, body)


def main(argv):
    pages = {"layout": layout_pack, "keyframes": keyframe_board, "roughcut": rough_page, "motion": take_page}
    if len(argv) < 2 or argv[1] not in pages or len(argv) != 5 + (argv[1] in ("roughcut", "motion")):
        print("usage: board.py layout|keyframes SHOW_DIR EPISODE_DIR OUT.html | roughcut|motion SHOW_DIR EPISODE_DIR FILM.mp4 OUT.html")
        return 2
    try:
        text = pages[argv[1]](*argv[2:-1])
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    Path(argv[-1]).write_text(text, encoding="utf-8")
    print(f"wrote {argv[-1]} ({len(text) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
