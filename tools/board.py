"""Put a stage's work on one page to approve: one file that opens on a phone, with every picture inside it.

    python3 tools/board.py layout SHOW_DIR EPISODE_DIR OUT.html       # the layout pack
    python3 tools/board.py keyframes SHOW_DIR EPISODE_DIR OUT.html    # every start and end still, in order

The layout pack holds the set map, the scale lineup, a rough picture of the start and end of every shot (and of the moments
on the way through a long one), the continuity sheet (who is where in each beat, what they hold, their face, the light and
the state of things) and every face the story needs. Draw its pictures first (tools/layout.py draw). The keyframe board shows
the picked stills (takes.json, under picks, stills and ends) in the order the viewer sees them, in the light the film shows them
in, and says how each shot joins the one before.

What only the person can decide goes at the top: "ask" in layout.json, a list of questions. So does "answers": what
they asked for, and which shot shows it ({"Same size": "shot 11, after he is thrown out"}). The page also says what the
automatic checks found, and what they can't measure, so nothing is approved over a fault nobody mentioned. If the layout says that
an upright cut will be made ("upright"), both pages show what it keeps of every picture.
"""

import base64
import subprocess
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402
import grade  # noqa: E402
import images  # noqa: E402
import keyframes  # noqa: E402
import layout  # noqa: E402
import scale  # noqa: E402
import setmap  # noqa: E402
import stage  # noqa: E402
import takes  # noqa: E402
import view  # noqa: E402
from images import Refused  # noqa: E402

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
.key{display:inline-block;width:.8em;height:.8em;border-radius:50%;margin-right:.35em;vertical-align:-.05em}
.ways{margin:.8em 0;padding:0;list-style:none}.ways li{margin:.5em 0}.gap{margin-top:1.4em}
.faces{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:12px}
.faces figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px}
.cuts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px 8px}.cuts figure{margin:0}.cuts figcaption{font-size:.8rem;color:var(--soft)}
.good{color:#2f6b34}.bad{color:#a3271d}
@media(min-width:720px){.cuts{grid-template-columns:repeat(6,1fr)}.pair.two{grid-template-columns:1fr 1fr}.beat{grid-template-columns:320px 1fr}}
"""


def picture(path, wide=960, alt="", upright=False):
    """A picture as an <img> that carries its own data, no wider than `wide`; or, `upright`, what a 9:16 cut from its middle keeps."""
    cut = "crop=ih*9/16:ih," if upright else ""
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-vf", f"{cut}scale='min({wide},iw)':-2:flags=area",
                          "-q:v", "5", "-f", "image2", "-c:v", "mjpeg", "-"], capture_output=True)
    if run.returncode:
        raise Refused(f"can't read {path}: {run.stderr.decode()[-200:]}")
    return f'<img alt="{escape(alt)}" src="data:image/jpeg;base64,{base64.b64encode(run.stdout).decode()}">'


def first_up(words):
    return words[:1].upper() + words[1:]


def shot_cards(lay, plan, frames, file_of, waits=()):
    """The board: each shot with its pictures, how its camera moves, and how it joins the one before. Those that wait are rough still."""
    by_id, out, last = {b["id"]: b for b in plan["beats"]}, [], None
    for n, shot in enumerate([s for s in plan["shots"] if s.get("beats")], 1):
        mine = [f for f in frames if f["shot"] == shot["id"]]
        kind = shot.get("transition")
        if last:
            out.append('<p class="join">' + (
                {"flash": "A white flash hides the change."}.get(kind) or (first_up(kind) + "." if kind else None)
                or ("In between: " + escape(shot["gap"]) if shot.get("gap") else None)
                or ("Straight on, through the same camera." if mine[0]["same"] else "Cut: the same moment, seen another way."))
                + "</p>")
        figures = []
        for f in mine:
            what = beats.says(shot, f["which"], by_id[f["beat"]])
            star = " <b>This picture is the thumbnail.</b>" if plan.get("thumbnail") == keyframes.name_of(f) else ""
            rough = "<b>Not painted yet: this is its rough frame.</b> " if (f["shot"], f["which"]) in waits else ""
            figures.append(f'<figure>{picture(file_of(f), alt=what)}<figcaption><b>{first_up(f["which"])}</b> '
                           f'{rough}{escape(what)}{star}</figcaption></figure>')
        moves = shot.get("camera_move") or view.travel(*(lay["places"][by_id[mine[0]["beat"]]["place"]], mine[0]["camera"], mine[-1]["camera"]),
                                                          into=lay["places"][by_id[mine[-1]["beat"]]["place"]])
        out.append(f'<section class="shot"><h3>{n}. {escape(shot["picture"])}</h3><div class="soft">{escape(shot["id"])} · '
                   f'{shot["seconds"]:g} s{" · the camera " + escape(moves) if moves else ""}</div>'
                   f'<div class="pair{" two" if len(mine) > 1 else ""}">{"".join(figures)}</div></section>')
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


def doing(lay, now):
    """What the continuity sheet says of one person in one beat."""
    if "hidden" in now:
        says = [f"out of sight: {now['hidden']}"]
    else:
        faces = now.get("faces")
        says = [f"beside {lay['people'][now['with']]['name']}" if "with" in now else now["at"] if isinstance(now["at"], str) else "",
                f"faces {lay['people'].get(faces, {}).get('name', faces)}" if faces else "", f"face: {now['face']}"]
    return "; ".join(filter(None, says + [f"{thing} {place}" for thing, place in now.get("props", {}).items()]))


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
    out = lights(lay, plan)
    for beat in plan["beats"]:
        same = {}
        for who, now in beat["who"].items():
            same.setdefault(doing(lay, now), []).append(lay["people"][who])
        people = [f'<dt>{"".join(map(key, men))}{escape(first_up(listed([m["name"] for m in men])))}</dt><dd>{escape(says)}</dd>'
                  for says, men in same.items()]
        state = ", ".join(f"{k} {v}" for k, v in beat.get("state", {}).items() if v != "none")
        more = [f"<dt>Also</dt><dd>{escape(state)}</dd>"] if state else []
        out.append(f'<section class="beat"><div>{setmap.svg(lay, plan, beat["place"], beat)}</div><div>'
                   f'<h3>{escape(beat["id"].lstrip("b"))}. {escape(beat["what"])}</h3><dl>{"".join(people + more)}</dl></div></section>')
    return out


def journeys(lay, plan, name):
    """Where each person is through the beats of a place, in words: the key to the numbers on the map."""
    out, same = [], {}
    for who, man in lay["people"].items():
        way = "; ".join(f"{s['where']} ({setmap.numbers(s['first'], s['last'])})" for s in setmap.stops(plan, name, who))
        if way:
            same.setdefault(way, []).append(man)
    for way, men in same.items():
        out.append(f'<li>{"".join(map(key, men))}<b>{escape(first_up(listed([m["name"] for m in men])))}</b>: {escape(way)}</li>')
    return out


def faces(show, lay, plan, cast):
    """Every face the beats ask for, once each, with the beats that use it."""
    used = {}
    for beat in plan["beats"]:
        for who, now in beat["who"].items():
            if "hidden" not in now:
                used.setdefault((who, now["face"]), []).append(beat["id"].lstrip("b"))
    out = []
    for (who, face), where in sorted(used.items(), key=lambda u: list(lay["people"]).index(u[0][0])):
        sheet = cast.get(who, {}).get("expressions", {}).get(face)
        shown = picture(Path(show) / sheet, 360, face) if sheet and (Path(show) / sheet).is_file() else "<p>not made yet</p>"
        out.append(f'<figure>{shown}<figcaption><b>{escape(first_up(face))}</b> {escape(first_up(lay["people"][who]["name"]))}'
                   f'<br><span class="soft">beat{"s" if len(where) > 1 else ""} {", ".join(where)}</span></figcaption></figure>')
    return out


def verdict(found, fine, lay):
    if not found:
        return f'<p class="good">{escape(fine + (" An upright cut still shows whoever each picture is about." if lay.get("upright") else ""))}</p>'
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
            verdict(layout.problems(show, lay, plan, cast), "The automatic checks pass: everyone is placed, in shot, on their own side, "
                    "the same size on every camera, and nobody vanishes.", lay)]
    where = {b["id"]: b["place"] for b in plan["beats"]}
    for name, place in lay["places"].items():
        first = next((f for f in frames if where[f["beat"]] == name), None)
        sun = view.lit(view.light(place, view.camera(place, first["camera"]))) if first else ""
        body += [f"<h2>The set map: {escape(place.get('name', name))}</h2>", '<p class="soft">The place from above.</p>',
                 *([f"<p><b>The light.</b> {escape(sun)}</p>"] if sun else []),
                 setmap.svg(lay, plan, name, people=False), '<h3 class="gap">Where they stand, and how they move</h3>',
                 '<p class="soft">Each number is the beat, or beats, someone spends there. An arrow at the edge: further off.</p>',
                 setmap.svg(lay, plan, name, close="close" in place), f'<ul class="ways">{"".join(journeys(lay, plan, name))}</ul>']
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
    files = {at: grade.shown(show, f, files[at] or layout.picture(ep, f).resolve().relative_to(show.resolve()))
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
                    "the lineup gives them, in the colours of their sheet.", lay), by_eye(unsure),
            *rough, *shot_cards(lay, plan, beats.frames(plan), file_of, waits), *thumbnail(lay, plan, file_of),
            *cuts(lay, plan, frames, file_of, waits)]
    return page(title, body)


def main(argv):
    if len(argv) != 5 or argv[1] not in ("layout", "keyframes"):
        print("usage: board.py layout|keyframes SHOW_DIR EPISODE_DIR OUT.html")
        return 2
    try:
        text = (layout_pack if argv[1] == "layout" else keyframe_board)(argv[2], argv[3])
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}")
        return 1
    Path(argv[4]).write_text(text, encoding="utf-8")
    print(f"wrote {argv[4]} ({len(text) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
