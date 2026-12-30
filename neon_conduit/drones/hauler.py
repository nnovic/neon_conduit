"""The hauler: a wide wing flying high, in a straight line, out of reach of level shots:
aim up (the Down key) to hit it, one shot. It comes from the front, on one line of the track
it never leaves, whatever the sled does; once near, it keeps just ahead of the sled, closing
in slowly, and drops one mine, close to the sled (drones/mine.py): it falls straight down,
staying right below the hauler until it lands. A difficulty level can give it more
mines (its EXTRAS, up to MINES_MAX): it then keeps its distance and drops them one after the
other, a new one coming down into its clamps each time. The last one landed, it rushes at
the sled, faster and faster, and passes over it. It flies too high to crash into.

It comes in two patterns (PACKS), a lone hauler either way: "ahead" (the main one), met from
the front as above; "behind" (the alternate), overtaking high over the sled from behind,
slowing down ahead of it, dropping its mines there, then going back over it, to where it came
from.

A level can also make haulers aggressive (a chance): its mines, red ones, are thrown at the
sled instead of dropped (mine.throw), each at where the sled is as it leaves the clamps.

It looks like a heavy flying freighter, seen from behind and below: thick gull wings swept
back, an engine glowing under each, two tail fins, and the mine hanging under its belly in two
clamps, in plain sight until they open to drop it."""
import math

import pygame

from ..palette import mix
from . import mine
from .solid import area, paint

ARMOURED = False                # shots down it...
FLYING = True                   # ...if aimed up: straight ones can't touch it
UNLOCK = (4, 0.3)               # from gate 4
HIGH = 6.5                      # how high it flies above the surface (world units; the tube's
                                # middle is at 10): a level shot passes 5.5 under it, out of its
                                # reach; a shot aimed fully up meets it from about 7 to 34 ahead
HALF_W = 2.6                    # its half-width (world units): a wide wing...
NOSE, TAIL = 4.5, 2.0           # ...reaching this far ahead of its middle and behind
FAR_SPEED = 0.3                 # until it is HOLD ahead: flying forward at this share of top speed
HOLD = 78.0                     # then it flies on just ahead of the sled...
CLOSE = 15.0                    # ...closing in on it this slowly (world units a second), whatever
                                # the sled's speed: boosting or slowed down, it sees the hauler
                                # come at the same slow pace...
EASE = 2.0                      # ...easing from its first approach to that (share of the gap per second)
LINE = 0.5                      # ...on a line drawn at most this far either side of the middle of
                                # the floor (radians: its whole wing over a road)...
DROP_AT = 20.0                  # ...and dropping its one mine only once it is this close (world
                                # units ahead of the sled): well within the guns' range, which is
                                # some 25 in the sharpest bends, 50 uphill, more on a straight,
                                # so that it can be shot down first. The mine reaches the sled
                                # some 0.7 s later
FROM = 28.0                     # one from behind sets off this far behind the sled (world units:
                                # out of view) as the sled reaches its place...
PASS_TO = 26.0                  # ...overtaking it towards a point this far ahead...
PASS_EASE = 1.2                 # ...slower as it nears it (share of the gap per second): it drops
                                # its first mine on the way, DROP_AT ahead, some 1.3 s after it
                                # comes into view and 0.9 s after it can be hit
MINES = 1                       # mines it drops, unless its difficulty level says (1 to
MINES_MAX = 5                   # this many)...
MINE_EVERY = 0.6                # ...one every so many seconds...
THROW_EVERY = 0.9               # ...an aggressive one throws them less often: time to swerve...
HOVER_EASE = 6.0                # ...while it stops closing in on the sled, this quickly (share of
                                # its closing speed lost per second), until the last has dropped
RUSH = 160.0                    # its last mine on the ground, it comes at the sled ever faster (world
                                # units a second, gained each second), up to the sled's own speed
                                # (it then hangs still over the track), and passes over it
COL = (255, 205, 40)            # its yellow armour: the faces turned to the sled...
LIT = (255, 236, 130)           # ...those facing the sky...
UNDER = (176, 112, 18)          # ...and those facing the ground
DARK = (44, 38, 48)             # its dark parts: engines, clamps, stripes...
DARK_LIT = (92, 84, 100)        # ...lit from above...
DARK_UNDER = (24, 20, 28)       # ...or facing the ground
LINE_COL = (110, 70, 10)        # the lines between its panels
GLOW = (40, 190, 255)           # its engines' glow, a vivid blue...
GLOW_HOT = (225, 250, 255)      # ...white-hot in the middle...
GLOW_RATE = 9.0                 # ...throbbing this fast (radians a second)
BAY = (255, 60, 40)             # the light in its empty bay, bright as a mine drops
OPEN_TIME = 0.25                # its clamps open in this long (seconds)
RELOAD_TIME = 0.25              # ...and close in this long round the next mine, coming down
MINE_UP = -1.25                 # the mine hangs this far below its middle (world units)
FALL_TIME = (HIGH + MINE_UP - mine.REST) / mine.FALL    # how long its mine falls (seconds)


# Packs: its patterns (each a lone hauler), and what the player sees of each
PACKS = {"single": "one hauler alone, met from the front",
         "ahead": "met from the front, passing over the sled at last",
         "behind": "overtaking from behind, then going back there"}
MAIN_PACK = "ahead"             # the pattern a hauler comes in...
ALT_PACK = "behind"             # ...unless it comes in this one, with a level's chance...
ALT_ODDS = 0                    # ...or this one, in percent, where no level says
# Difficulty levels (difficulty.py, edit_drones.py): how many mines it drops, and the
# chance that it is aggressive.
EXTRAS = {"mines": "dropped, one by one", "aggressive": "mines thrown at the sled"}
COUNTS = ("mines",)             # a number (see count_max)...
EXTRA_DEFAULTS = {"mines": MINES}   # ...a new level's...
EXTRA_MIN = {"mines": 1}        # ...and the least


def count_max(extra, size):
    """The most mines a level can set."""
    return MINES_MAX


def single(rng, mines=MINES, aggressive=0.0):
    """A hauler at a difficulty level: that many mines to drop; aggressive with that chance
    (0 .. 1)."""
    out = {"mines": max(1, min(MINES_MAX, int(mines)))}
    if aggressive and rng.random() < aggressive:
        out["aggressive"] = True
    return out


def pack_size(pattern, gate):
    """A hauler comes alone, whatever its pattern."""
    return 1


def pack(pattern, size, rng, mines=MINES, aggressive=0.0):
    """A lone hauler in that pattern (size: unused), as single() says."""
    o = single(rng, mines, aggressive)
    if pattern == "behind":
        o["phase"] = "wait"                     # out of play until the sled reaches its place
    return [o]


def describe(pack):
    """What a hauler is, in words (the drone editor's preview)."""
    n = pack[0]["mines"]
    return "%s, %s" % (
        "one hauler from behind" if pack[0]["phase"] == "wait" else "one hauler",
        ("aggressive, throwing %d red mine%s" if pack[0].get("aggressive") else "dropping %d mine%s")
        % (n, "s" if n > 1 else ""))


def setup(o, rng):
    # mines: how many are left to drop, the one in the clamps included; bay: how far down into
    # the clamps that one has come (1: there); open: how far open the clamps are.
    o.update(a0=rng.uniform(-LINE, LINE), phase="far", open=0.0, bay=1.0, mines=MINES, falling=[])
    o["a"] = o["a0"]


def height(o):
    return HIGH


def move(o, game, dt, pz):
    from . import new                           # (drones/__init__.py imports this module)
    dz = o["z"] - pz
    if o["phase"] == "wait":
        if dz > 0:
            return True
        o["phase"] = "pass"                     # its turn: from behind the sled
        o["z"], dz = pz - FROM, -FROM
    if o["phase"] == "pass":
        o["closing"] = -PASS_EASE * (PASS_TO - dz)      # (it is the one catching up)
        if dz >= DROP_AT - 1.0:
            o["phase"] = "hold"
    if o["phase"] == "pass":
        vel = game.speed - o["closing"]
    elif o["phase"] == "far":
        vel = FAR_SPEED * game.max_speed if dz < 320 else 0.0
        o["closing"] = game.speed - vel         # how fast the sled is catching up with it
        if dz < HOLD:
            o["phase"] = "hold"
    else:
        every = THROW_EVERY if o.get("aggressive") else MINE_EVERY
        since = o.get("since")                  # seconds since its last drop (None: none yet)
        if since is not None and not o["mines"] and since > FALL_TIME:
            o["phase"] = "rush"                 # its last mine has landed (or been shot)
            o["closing"] += RUSH * dt
        elif since is not None and o["mines"]:  # more to drop: it keeps its distance
            o["closing"] -= o["closing"] * min(1.0, HOVER_EASE * dt)
        else:
            o["closing"] += (CLOSE - o["closing"]) * min(1.0, EASE * dt)
        vel = max(0.0, game.speed - o["closing"])
        if dz < -5 and o["phase"] != "rush":    # passed under: left behind
            vel = FAR_SPEED * game.max_speed
        if o["mines"] and dz > 0 and (dz < DROP_AT if since is None else since >= every):
            o["mines"] -= 1
            o["since"] = 0.0
            dropped = new("mine", o["z"] + vel * dt, None, a0=o["a"], a=o["a"], h=HIGH + MINE_UP)
            if o.get("aggressive"):
                mine.throw(dropped, game, dz)
            else:
                o["falling"].append(dropped)
            game.spawned.append(dropped)
    if "since" in o:
        # The clamps open as a mine drops, then close again round the next, if there is one.
        o["since"] += dt
        o["bay"] = max(0.0, min(1.0, (o["since"] - OPEN_TIME) / RELOAD_TIME)) if o["mines"] else 0.0
        o["open"] = min(1.0, o["since"] / OPEN_TIME) - o["bay"]
    elif not o["mines"]:                        # (the tutorial's: empty from the start)
        o["open"], o["bay"] = 1.0, 0.0
    o["z"] += vel * dt
    o["a"] = o["a0"]                            # a straight line
    for m in o["falling"]:
        m["carry"] = vel                        # its mines go along with it until they land
    return True


def harmless(o):
    return o["phase"] == "wait"


def shootable(o):
    """Not while it waits to come from behind: it is not there yet."""
    return o["phase"] != "wait"


def hit(o):
    return True                 # one shot


# Its shape: solid pieces, each between an outline at its near end (towards the sled) and one
# at its far end, corner to corner. Points: (along the track, + ahead; across; up), in world
# units from its middle.
def _round(along, across, up, rad, n=8):
    """A round outline (n corners) of that radius."""
    return [(along, across + rad * math.sin(2 * math.pi * (k + 0.5) / n),
             up + rad * math.cos(2 * math.pi * (k + 0.5) / n)) for k in range(n)]


def _hull(along, half, top, bottom, up=0.0):
    """The body's six-sided outline: half as wide as `half`, from bottom to top."""
    return [(along, -half * 0.55, up + top), (along, half * 0.55, up + top), (along, half, up),
            (along, half * 0.5, up + bottom), (along, -half * 0.5, up + bottom), (along, -half, up)]


def _panel(root, tip):
    """A stretch of right wing between two sections, each (near along, far along, across, up,
    thickness): its near and far outlines."""
    (n0, f0, x0, u0, t0), (n1, f1, x1, u1, t1) = root, tip
    return ([(n0, x0, u0 + t0 / 2), (n1, x1, u1 + t1 / 2), (n1, x1, u1 - t1 / 2), (n0, x0, u0 - t0 / 2)],
            [(f0, x0, u0 + t0 / 8), (f1, x1, u1 + t1 / 8), (f1, x1, u1 - t1 / 8), (f0, x0, u0 - t0 / 8)])


def _at(a, b, k):
    """The wing section a share k of the way from section a to section b."""
    return tuple(p + (q - p) * k for p, q in zip(a, b))


ROOT = (-1.0, 2.4, 0.5, 0.1, 0.72)          # the wing at the body...
KNEE = (-1.2, 1.3, 1.45, 0.72, 0.56)        # ...at its knee, the highest, over the engine...
TIP = (-TAIL, -0.9, HALF_W, 0.02, 0.16)     # ...and at its tip, swept back and down
STRIPE = (0.5, 0.72)                        # a dark stripe across the outer wing (shares of it)
ENGINE_AT = (1.45, 0.3)                     # an engine's middle: across, up...
ENGINE_R = 0.46                             # ...its radius...
ENGINE_NEAR, ENGINE_FAR = -1.9, 1.2         # ...and its ends


def _solid(near, far, dark=False):
    """A piece ready to draw: its outlines, the colour of each of its sides, lit from above, and
    of its near end."""
    lit, mid, under = (DARK_LIT, DARK, DARK_UNDER) if dark else (LIT, COL, UNDER)
    turn = area([p[1:] for p in near])
    sides = []
    for (_, x0, u0), (_, x1, u1) in zip(near, near[1:] + near[:1]):
        up = (x0 - x1) * math.copysign(1.0, turn) / max(1e-6, math.hypot(x1 - x0, u1 - u0))
        sides.append(mix(mid, lit, up) if up > 0 else mix(mid, under, -up))
    return near, far, sides, mid


def _mirror(outline):
    return [(along, -across, up) for along, across, up in outline]


def _wing():
    """The right wing's pieces, the farthest from the body first."""
    a, b = (_at(KNEE, TIP, k) for k in STRIPE)
    return [(_panel(b, TIP), False), (_panel(a, b), True), (_panel(KNEE, a), False),
            (_panel(ROOT, KNEE), False)]


ENGINE = (_round(ENGINE_NEAR, *ENGINE_AT, ENGINE_R), _round(ENGINE_FAR, *ENGINE_AT, ENGINE_R * 0.7))
FIN = ([(-1.9, 0.86, 1.02), (-1.9, 1.02, 1.0), (-1.7, 0.56, 0.3), (-1.7, 0.26, 0.42)],
       [(-1.1, 0.86, 1.02), (-1.1, 1.02, 1.0), (0.4, 0.56, 0.3), (0.4, 0.26, 0.42)])
NOSE_CONE = _solid(_hull(2.2, 0.72, 0.6, -0.5), _hull(NOSE, 0.16, 0.12, -0.12, -0.1))
HULL = _solid(_hull(-1.7, 0.6, 0.5, -0.45), _hull(2.2, 0.72, 0.6, -0.5))
# Each side's wing (with its engine) and fin: the left ones the right ones' mirror images.
WINGS = {side: [_solid(*(outline if side > 0 else _mirror(outline) for outline in ends), dark)
                for ends, dark in _wing() + [(ENGINE, True)]] for side in (1, -1)}
FINS = [_solid(*(flip(outline) for outline in FIN)) for flip in (list, _mirror)]
# Its shadow on the surface below: a delta, nose ahead (along the track, across the wall).
SHADOW = ((NOSE, 0.0), (-TAIL, HALF_W), (-TAIL * 0.4, 0.0), (-TAIL, -HALF_W))


def shadow(r, o):
    if o["phase"] != "wait":
        r.shadow(o["z"], o["a"], SHADOW)


def draw(r, o):
    """Its pieces, farthest first: the nose, the fins, the wing away from the sled, the body,
    the wing on the sled's side, the clamps, then the mine they hold."""
    if o["phase"] == "wait":
        return
    z, a, t = o["z"], o["a"], r.game.t
    if not r.proj(z - TAIL, a, 0.0, HIGH, True):
        return                                  # (partly behind the camera)

    def on_screen(outline):
        return [r.proj(z + along, a, across, HIGH + up, True)[:2] for along, across, up in outline]

    shapes = []

    def solid(piece):
        """The faces of a piece turned towards the camera."""
        near, far, sides, end = piece
        near, far = on_screen(near), on_screen(far)
        turn = area(near)
        for i, col in enumerate(sides):
            j = (i + 1) % len(sides)
            quad = [near[i], near[j], far[j], far[i]]
            if area(quad) * turn < 0:
                shapes.extend(((col, quad, 0), (mix(col, LINE_COL, 0.35), quad, 1)))
        shapes.extend(((end, near, 0), (mix(end, LINE_COL, 0.6), near, 1)))

    def wing(side):
        for piece in WINGS[side]:
            solid(piece)
        heat = 0.75 + 0.25 * math.sin(t * GLOW_RATE + side)     # the engine's glow...
        full = o["phase"] in ("pass", "rush")                   # ...bigger and steady at full power
        heat, big = (1.0, 1.3) if full else (heat, 1.0)
        for size, col in ((0.78 * big, mix(DARK, GLOW, heat)), (0.45 * big, mix(GLOW, GLOW_HOT, heat))):
            shapes.append((col, on_screen(_round(ENGINE_NEAR, side * ENGINE_AT[0], ENGINE_AT[1],
                                                 ENGINE_R * size)), 0))

    # Which wing is nearer: the one on the side of the body that shows.
    back, front = on_screen([(-1.7, 0.0, 0.0), (NOSE, 0.0, 0.0)])
    top = on_screen([(-1.7, 0.0, 1.0)])[0]
    nearer = -1 if area([back, front, top]) > 0 else 1
    solid(NOSE_CONE)
    wing(-nearer)
    for fin in FINS:
        solid(fin)
    solid(HULL)
    wing(nearer)
    # The bay under its belly: a light, dim while a mine hangs there, bright as it drops.
    shapes.append((mix(DARK, BAY, 1.0 - 0.6 * o["open"] if o["bay"] < 1.0 else 0.3),
                   on_screen(_round(-0.9, 0.0, -0.5, 0.26, 6)), 0))
    # Two clamps round the mine, swinging out once it is gone, back round the next.
    swing = 0.75 * o["open"]
    c, n = math.cos(swing), math.sin(swing)
    for side in (1, -1):
        arm = [(0.36, -0.4), (0.62, -0.4), (1.0, -1.15), (0.62, -1.75), (0.74, -1.15)]
        arm = [(0.5 + (x - 0.5) * c - (u + 0.4) * n, -0.4 + (x - 0.5) * n + (u + 0.4) * c) for x, u in arm]
        shapes.append((DARK, on_screen([(-0.2, side * x, u) for x, u in arm]), 0))
    paint(r.screen, shapes)
    if o["bay"] > 0.0:                          # (the next one comes down out of the belly)
        x, y, k = r.proj(z - 0.2, a, 0.0, HIGH + MINE_UP * (0.5 + 0.5 * o["bay"]), True)
        mine.look(r, (x, y, k * o["bay"]), mad=o.get("aggressive", False))
