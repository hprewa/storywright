"""A page turn between two pictures, as ffmpeg filters (tools/assemble.py uses it).

The page lifts at its lower right corner, rolls up and goes over to the left, showing its plain back,
and the next picture lies underneath. ffmpeg has no such transition, so this writes one for xfade's
"custom" kind: a formula for every point of the picture. Each colour plane gets its own, which is four
times faster than one formula for all three.
"""

import math

TILT, ROLL = 9, 0.075  # how far the fold leans, in degrees; the roll's radius, as a part of the width
PAPER = {"y": 228, "u": 123, "v": 131}  # the back of the page: a warm off-white


def formula(w, h, paper, dark):
    """What one w x h plane shows. P runs from 1 (the old picture) to 0; `dark` is the plane's black."""
    def n(v):
        return f"{v:.4f}".rstrip("0").rstrip(".")

    def shade(v, k):
        return f"({dark}+({v}-{dark})*({k}))"

    def moved(by):  # the point `by` further along the page, across the fold
        return f"X+({by})*{n(cos)}", f"Y+({by})*{n(sin)}"

    def on_page(x, y):
        return f"between({x},0,{w - 1})*between({y},0,{h - 1})"

    def back(x, y):  # the paper, with the picture just showing through
        return f"({n(0.9 * paper)}+.1*a0({x},{y}))"

    cos, sin, r = math.cos(math.radians(TILT)), math.sin(math.radians(TILT)), ROLL * w
    far = w * cos + h * sin
    past = f"(X*{n(cos)}+Y*{n(sin)}+{n(r)}-{n(far + r)}*P*P*(3-2*P))"  # how far this point is past the fold
    turned = f"asin({past}/{n(r)})"
    over = moved(f"{n(math.pi * r)}-2*{past}")  # what has come over and lies on the flat part
    top = moved(f"{n(r)}*(PI-{turned})-{past}")  # the upper side of the roll
    under = moved(f"{n(r)}*{turned}-{past}")  # and its lower side
    beyond = f"max({over[0]}-{w},{over[1]}-{h})"  # how far outside the turned page this point is
    flat = (f"if({on_page(*over)},{shade(back(*over), f'1-.16*exp({past}/{n(.05 * w)})')},"
            f"if(gt({beyond},{n(.08 * w)}),A,"
            f"{shade('A', f'1-.3*exp(-max({beyond},0)/{n(.018 * w)})')}))")
    roll = (f"if({on_page(*top)},{shade(back(*top), f'.84-.34*pow({past}/{n(r)},2)')},"
            f"if({on_page(*under)},{shade('a0({},{})'.format(*under), f'1-.35*{past}/{n(r)}')},{shade('B', '.55')}))")
    shadow = shade("B", f"1-.45*exp(({n(r)}-{past})/{n(.05 * w)})")
    return (f"if(gt({past},{n(r + .25 * w)}),B,if(gt({past},{n(r)}),{shadow},"
            f"if(gte({past},0),{roll},{flat})))")


def filters(old, new, out, seconds, w, h):
    """Turn from stream `old` to stream `new`, both `seconds` long, into `out` (all three are labels)."""
    tag = out.strip("[]")
    f = [f"{old}format=yuv420p,extractplanes=y+u+v[{tag}ay][{tag}au][{tag}av]",
         f"{new}format=yuv420p,extractplanes=y+u+v[{tag}by][{tag}bu][{tag}bv]"]
    for p, pw, ph, dark in (("y", w, h, 16), ("u", w // 2, h // 2, 128), ("v", w // 2, h // 2, 128)):
        f.append(f"[{tag}a{p}][{tag}b{p}]xfade=transition=custom:duration={seconds:.5f}:offset=0:"
                 f"expr='{formula(pw, ph, PAPER[p], dark)}'[{tag}{p}]")
    return f + [f"[{tag}y][{tag}u][{tag}v]mergeplanes=map1s=1:map2s=2:format=yuv420p{out}"]
