"""Estimate what an episode costs, step by step, on the routes the show has chosen.

    python3 tools/budget.py PATH/production.json PATH/episode.json [PATH/launch.json]

Every model step runs on one of two routes (SPEC.md, "Two routes"):
  api   the agent calls the model directly and pays per use, from prices.json;
  hand  the agent writes the cards, the person runs them on their own subscription and
        brings the files back; no extra money, but the person's time: the estimate says how
        many generations they will have to run.

The steps are cast (new reference sheets), stills, shots (video), narration and music.
Narration is counted for every language the episode carries, or, with launch.json, every
language that is live. Exit 1 when the API spend is over the show's budget per episode,
with the API steps listed most costly first, so it is clear which to move to the hand route.
Prices are data in prices.json, dated: refresh them before relying on an estimate.

An episode may have a limit of its own, higher or lower than the show's "budget_per_episode", by its folder in production.json:

    "budgets": {"episodes/04-the-wolf": 20}

Every tool that pays for something stops there. A limit for a folder that doesn't exist is refused, since a slip of the pen would leave the
episode with the show's.

An episode made in stages needs a start and an end still for each shot, less the ones that repeat the picture before
them, and "tries_per_still" of each (production.json; 1.5 if it doesn't say). Its clips run a second longer than the shot
at both ends. What has been spent so far is in the episode's takes.json, not here.
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import beats  # noqa: E402
import episode  # noqa: E402

STEPS = ("cast", "stills", "shots", "narration", "music")
ROUTES = {"api", "hand"}
PRICES = ROOT.parent / "prices.json"


def live_languages(plan, launch=None):
    if not launch:
        return episode.languages(plan)
    langs = []
    for phase in launch["phases"][:launch["active_phase"]]:
        langs += phase["languages"]
    return list(dict.fromkeys(langs))


def limit(prod, show, ep):
    """What may be spent on an episode: its own limit, or else the show's budget per episode."""
    import stage  # here, because it needs this file first
    return prod.get("budgets", {}).get(stage.name_of(show, ep), prod["budget_per_episode"])


def problems(prod, prices, show=None):
    """What is wrong with production.json, as lines of text. With the show's folder, every episode that has a limit of its own is looked for."""
    out = []
    for key in ("budget_per_episode", "routes"):
        if key not in prod:
            out.append(f"production: missing '{key}'")
    for ep, most in prod.get("budgets", {}).items():
        if not isinstance(most, (int, float)) or isinstance(most, bool) or most < 0:
            out.append(f"production: the limit for '{ep}' in 'budgets' must be a number, not {json.dumps(most)}")
        if show is not None and not (Path(show) / ep / "episode.json").is_file():
            out.append(f"production: 'budgets' has a limit for '{ep}', and there is no such episode")
    for step in STEPS:
        route = prod.get("routes", {}).get(step)
        if route not in ROUTES:
            out.append(f"production: the route for '{step}' must be 'api' or 'hand', not {route!r}")
    res = prod.get("resolution", {})
    for which in ("try", "final"):
        if res.get(which) not in prices["video"]["per_second"]:
            out.append(f"production: resolution '{which}' must be one of {sorted(prices['video']['per_second'])}")
    if prod.get("image_size", "2k") not in prices["image"]["per_image"]:
        out.append(f"production: image_size must be one of {sorted(prices['image']['per_image'])}")
    return out


def filmed(shot, prices, spare=(1, 1)):
    """How many seconds of video are made for a shot: a staged one runs a second longer at both ends, but not at a continuous
    join (`spare`: beats.spare). What the edit cuts out of it is filmed too."""
    long = shot.get("film_seconds", beats.action(shot) + (sum(spare) if shot.get("beats") else 0))
    return max(math.ceil(long), prices["video"].get("min_seconds", 0))


def estimate(prod, plan, prices, launch=None):
    """One row per step: (step, route, api_cost, what_the_work_is)."""
    image = prices["image"]["per_image"][prod.get("image_size", "2k")]
    video = prices["video"]["per_second"]
    shortest = prices["video"].get("min_seconds", 0)
    shots = [s for s in plan["shots"] if s.get("made_in", "video") == "video"]
    takes = prod.get("takes_per_shot", 2)
    gen = [filmed(s, prices, beats.spare(plan, s["id"])) if s.get("beats") else max(s["seconds"], shortest) for s in shots]
    langs = live_languages(plan, launch)
    primary = episode.languages(plan)[0]
    spoken = sum(s["seconds"] for s in plan["shots"]
                 if any(episode.narration(s, lang, primary) for lang in episode.languages(plan)))
    sp = prices["speech"]

    sheets = prod.get("new_sheets", 0) * prod.get("tries_per_sheet", 2)
    stills, per = len(shots) * prod.get("stills_per_shot", 2), f"{prod.get('stills_per_shot', 2)} per shot"
    if "beats" in plan:
        frames, each = [f for f in beats.stills(plan) if not f["same"]], prod.get("tries_per_still", 1.5)
        stills, per = math.ceil(len(frames) * each), f"{len(frames)} keyframes, {each:g} tries each"
    tries = takes * sum(gen)
    rows = [
        ("cast", sheets * image, f"{sheets} sheet images"),
        ("stills", stills * image, f"{stills} still images ({per})"),
        ("shots", tries * video[prod["resolution"]["try"]] + sum(gen) * video[prod["resolution"]["final"]],
         f"{takes * len(shots)} takes at {prod['resolution']['try']}, "
         f"then {len(shots)} finals at {prod['resolution']['final']} ({sum(gen):g} s of video)"),
        ("narration", len(langs) * spoken * prod.get("narration_takes", 2) * sp["tokens_per_second"]
         * sp["per_million_audio_tokens"] / 1e6,
         f"{len(langs)} language(s) x {spoken:g} s, {prod.get('narration_takes', 2)} takes"),
        ("music", prod.get("music_requests", 3) * prices["music"]["per_request"],
         f"{prod.get('music_requests', 3)} music requests"),
    ]
    return [(step, prod["routes"][step], cost, work) for step, cost, work in rows]


def report(prod, plan, prices, launch=None, most=None):
    """(the estimate as lines to print, is it over the budget): the show's, or the most that this episode may cost."""
    rows = estimate(prod, plan, prices, launch)
    spend = sum(cost for _, route, cost, _ in rows if route == "api")
    budget = prod["budget_per_episode"] if most is None else most
    lines = [f"{plan['show']} episode {plan['episode']}: {plan['title']} "
             f"(prices as of {prices['as_of']}, {prices['currency']})"]
    for step, route, cost, work in rows:
        if route == "api":
            lines.append(f"  {step:9} api   ${cost:6.2f}   {work}")
        else:
            lines.append(f"  {step:9} hand  $  0.00   {work} to run by hand (by API: ${cost:.2f})")
    lines.append(f"  API spend ${spend:.2f} of a ${budget:.2f} budget; "
                 f"everything by API would be ${sum(c for _, _, c, _ in rows):.2f}")
    over = spend > budget
    if over:
        lines.append(f"  over budget by ${spend - budget:.2f}; API steps, most costly first:")
        for step, route, cost, _ in sorted(rows, key=lambda r: -r[2]):
            if route == "api":
                lines.append(f"    {step}: ${cost:.2f} (move it to the hand route to save this)")
    return lines, over


def main(argv):
    if len(argv) not in (3, 4):
        print("usage: budget.py production.json episode.json [launch.json]")
        return 2
    try:
        prod = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        plan = episode.load(argv[2])
        launch = json.loads(Path(argv[3]).read_text(encoding="utf-8")) if len(argv) == 4 else None
        prices = json.loads(PRICES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read: {e}")
        return 1
    show, ep = Path(argv[1]).parent, Path(argv[2]).parent
    found = problems(prod, prices, show) + episode.problems(plan)
    if found:
        for line in found:
            print(line)
        return 1
    lines, over = report(prod, plan, prices, launch, limit(prod, show, ep))
    print("\n".join(lines))
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
