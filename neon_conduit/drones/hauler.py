"""The hauler: a wide wing flying high, in a straight line, out of reach of level shots:
aim up (the Down key) to hit it, one shot. It comes from the front, on one line of the track
it never leaves, whatever the sled does; once near, it keeps just ahead of the sled, closing
in slowly, and drops one mine, close to the sled (drones/mine.py): it falls straight down,
staying right below the hauler until it lands. Its mine landed, it speeds up
and flies off ahead, out of sight. It flies too high to crash into.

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
FLEE = 160.0                    # its mine on the ground, it speeds up, pulling away from the sled
                                # ever faster (world units a second, gained each second)...
FLEE_MAX = 220.0                # ...up to this fast, seen from the sled...
FLEE_GONE = 270.0               # ...and is gone this far ahead (about as far as is drawn)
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
BAY = (255, 60, 40)             # the light in its empty bay, bright as the mine drops
OPEN_TIME = 0.25                # its clamps open in this long (seconds)
MINE_UP = -1.25                 # the mine hangs this far below its middle (world units)
FALL_TIME = (HIGH + MINE_UP - mine.REST) / mine.FALL    # how long its mine falls (seconds)


def setup(o, rng):
    o.update(a0=rng.uniform(-LINE, LINE), phase="far", open=0.0, mine=True)
    o["a"] = o["a0"]


def height(o):
    return HIGH


def move(o, game, dt, pz):
    from . import new                           # (drones/__init__.py imports this module)
    dz = o["z"] - pz
    if o["phase"] == "far":
        vel = FAR_SPEED * game.max_speed if dz < 320 else 0.0
        o["closing"] = game.speed - vel         # how fast the sled is catching up with it
        if dz < HOLD:
            o["phase"] = "hold"
    else:
        if o.get("dropped", 0.0) > FALL_TIME:       # its mine has landed (or been shot): off it goes
            o["phase"] = "flee"
            o["closing"] = max(-FLEE_MAX, o["closing"] - FLEE * dt)
            if dz > FLEE_GONE:
                o["gone"] = True
        else:
            o["closing"] += (CLOSE - o["closing"]) * min(1.0, EASE * dt)
        vel = max(0.0, game.speed - o["closing"])
        if dz < -5:                             # passed under: left behind
            vel = FAR_SPEED * game.max_speed
        if o["mine"] and 0 < dz < DROP_AT:
            o["mine"] = False
            o["falling"] = new("mine", o["z"] + vel * dt, None, a0=o["a"], a=o["a"], h=HIGH + MINE_UP)
            game.spawned.append(o["falling"])
    if not o["mine"]:
        o["open"] = min(1.0, o["open"] + dt / OPEN_TIME)
    o["z"] += vel * dt
    o["a"] = o["a0"]                            # a straight line
    if "falling" in o:
        o["dropped"] = o.get("dropped", 0.0) + dt
        o["falling"]["carry"] = vel             # its mine goes along with it until it lands
    return True


def harmless(o):
    return False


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


def draw(r, o):
    """Its pieces, farthest first: the nose, the fins, the wing away from the sled, the body,
    the wing on the sled's side, the clamps, then the mine they hold."""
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
        full = o["phase"] == "flee"                             # ...bigger and steady at full power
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
    # The bay under its belly: a light, dim while the mine hangs there, bright as it drops.
    shapes.append((mix(DARK, BAY, 0.3 if o["mine"] else 1.0 - 0.6 * o["open"]),
                   on_screen(_round(-0.9, 0.0, -0.5, 0.26, 6)), 0))
    # Two clamps round the mine, swinging out once it is gone.
    swing = 0.75 * o["open"]
    c, n = math.cos(swing), math.sin(swing)
    for side in (1, -1):
        arm = [(0.36, -0.4), (0.62, -0.4), (1.0, -1.15), (0.62, -1.75), (0.74, -1.15)]
        arm = [(0.5 + (x - 0.5) * c - (u + 0.4) * n, -0.4 + (x - 0.5) * n + (u + 0.4) * c) for x, u in arm]
        shapes.append((DARK, on_screen([(-0.2, side * x, u) for x, u in arm]), 0))
    paint(r.screen, shapes)
    if o["mine"]:
        mine.look(r, r.proj(z - 0.2, a, 0.0, HIGH + MINE_UP, True))
