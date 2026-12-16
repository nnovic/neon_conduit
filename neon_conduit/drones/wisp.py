"""The wisp: the basic drone. Flying forward slower than the sled, so it is met from the
front, swaying from side to side on the wall. One shot downs it.

On the random track, its difficulty level sets how widely and how fast it may swing (its
EXTRAS): each wisp draws its own swing and speed up to those (see single). Its swing is
measured along the surface, as a share of the section's width: the road's, between its
kerbs, on an outdoor run; the whole way round in a tube. A wisp placed by hand (a level,
the tutorial) swings as it is given, in radians either side (the moves all drones share)."""
import math

import pygame

from ..config import DRONE_SPEED, FLOOR_Y, SEG
from ..geometry import disc, floor_limit, lat_angle, lat_pos, PERIMETER

ARMOURED = False                # shots down it
UNLOCK = (0, 1.0)               # from the start, and the most common
COL = (255, 120, 30)            # its orange diamond...
CORE = (255, 240, 200)          # ...and pale eye
SHADOW = disc(1.0)              # its shadow: as wide as it is
HALF_WIDTH = 1.0                # half its width (world units): on a road, it swings no closer
                                # to a kerb than that
# Difficulty levels (difficulty.py, edit_drones.py): the widest swing and the fastest, each
# wisp drawing its own up to them.
EXTRAS = {"swing": "widest, of the width", "swing_speed": "a minute, at most"}
COUNTS = ("swing_speed",)       # a number (see count_max); "swing" is in percent: of the road's
                                # width outdoors, of the way round in a tube, end to end
EXTRA_DEFAULTS = {"swing": 15, "swing_speed": 24}   # a new level's, close to wisps before levels
SPEED_TOP = 60                  # the fastest a level can set (whole swings, there and back, a minute)
SWING_LOW = 0.3                 # each wisp swings at least this share of the level's widest...
SPEED_LOW = 0.4                 # ...and at least this share of its fastest


def setup(o, rng):
    o.update(a0=rng.uniform(-0.9, 0.9), amp=rng.uniform(0.2, 0.7),
             w=rng.uniform(1.0, 2.5), ph=rng.uniform(0, 2 * math.pi))


def count_max(extra, size):
    """The most swing_speed a level can set."""
    return SPEED_TOP


def single(rng, swing=EXTRA_DEFAULTS["swing"] / 100, swing_speed=EXTRA_DEFAULTS["swing_speed"]):
    """A lone wisp at a difficulty level: its own swing (a share of the width, end to end)
    and speed (radians a second of its sine), drawn up to the level's widest swing (0 .. 1)
    and fastest (swings a minute)."""
    return {"swing": rng.uniform(SWING_LOW, 1.0) * swing,
            "w": rng.uniform(SPEED_LOW, 1.0) * swing_speed * 2 * math.pi / 60}


def move(o, game, dt, pz):
    """Forward like any drone; a wisp of a difficulty level (with a "swing") sways by its
    share of the width of the section it is over. Others: the moves all drones share."""
    if "swing" not in o:
        return False
    tr = game.track
    if o["z"] - pz < 320:
        o["z"] += o.get("v", DRONE_SPEED) * game.max_speed * dt
    s = math.sin(game.t * o["w"] + o["ph"])
    if tr.open[int(o["z"] // SEG)]:
        # A road: swung across it, end to end that share of its width between the kerbs,
        # its middle moved in from a kerb as far as it takes to stay on the road.
        half = FLOOR_Y * math.tan(floor_limit(HALF_WIDTH, tr.hw_at(o["z"])))
        amp = o["swing"] * half
        mid = max(-(half - amp), min(half - amp, lat_pos(o["a0"], True)))
        o["a"] = lat_angle(mid + amp * s, True)
    else:
        # A tube: round its wall, end to end that share of the way round.
        o["a"] = lat_angle(lat_pos(o["a0"]) + o["swing"] * PERIMETER / 2 * s)
    return True


def harmless(o):
    return False


def hit(o):
    return True                 # one shot


def draw(r, o):
    p = r.proj(o["z"], o["a"], 0.0, 1.5, True)
    if p:
        s = max(2, p[2] * 1.0)
        x, y = p[0], p[1]
        pygame.draw.polygon(r.screen, COL, ((x - s, y), (x, y - s * 0.6), (x + s, y), (x, y + s * 0.6)))
        pygame.draw.circle(r.screen, CORE, (x, y), max(1, s * 0.3))
