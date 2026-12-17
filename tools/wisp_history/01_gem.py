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
from ..palette import mix

ARMOURED = False                # shots down it
UNLOCK = (0, 1.0)               # from the start, and the most common
HALF_W = 1.4                    # half its width (world units): its diamond's half-width, and how
                                # far out it is hit and hits the sled; on a road, it swings no
                                # closer to a kerb than that
COL = (255, 120, 30)            # its orange diamond, lit from above left: facets from light...
FACETS = ((255, 175, 80), (255, 120, 30), (215, 85, 20), (160, 55, 10))   # ...to dark (tl, tr, bl, br)
CORE = (255, 240, 200)          # its pale eye...
PUPIL = (90, 25, 0)             # ...its dark pupil...
SPIKE = (200, 70, 15)           # ...the four spikes turning slowly behind it...
SPIKE_LEN = 1.3                 # ...this many times its half-width long...
SPIN = 1.2                      # ...turning this fast (radians a second)
HALO = 1.45                     # a faint ring round it, this many times its half-width across,
PULSE = 4.0                     # pulsing this fast (radians a second), as its eye does
DETAIL = 5                      # nearer than this many pixels' half-width, the plain diamond only
SHADOW = disc(HALF_W)           # its shadow: as wide as it is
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
        half = FLOOR_Y * math.tan(floor_limit(HALF_W, tr.hw_at(o["z"])))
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
    """A faceted orange gem with a pale eye, four thin spikes turning slowly behind it and a
    faint ring pulsing round it; far off, just the orange diamond."""
    p = r.proj(o["z"], o["a"], 0.0, 1.5, True)
    if not p:
        return
    scr = r.screen
    s = max(2, p[2] * HALF_W)                   # its half-width on screen, in pixels
    x, y = p[0], p[1]
    left, top, right, bottom = (x - s, y), (x, y - s * 0.6), (x + s, y), (x, y + s * 0.6)
    if s < DETAIL:
        pygame.draw.polygon(scr, COL, (left, top, right, bottom))
        return
    t = r.game.t + o.get("ph", 0.0)             # (each wisp at its own point of its pulse)
    beat = 0.5 + 0.5 * math.sin(t * PULSE)
    # The ring, then the spikes, behind the gem.
    pygame.draw.circle(scr, mix(r.fog_col, COL, 0.35 + 0.25 * beat), (x, y),
                       s * HALO * (0.95 + 0.08 * beat), max(1, int(s * 0.08)))
    spin = t * SPIN
    for k in range(4):
        d = spin + k * math.pi / 2
        c, n = math.cos(d), math.sin(d)
        w = s * 0.12                            # half the spike's width at its foot
        tip = (x + c * s * SPIKE_LEN, y + n * s * SPIKE_LEN)
        pygame.draw.polygon(scr, SPIKE, (tip, (x - n * w, y + c * w), (x + n * w, y - c * w)))
    # The gem: four facets meeting at its eye.
    eye = (x, y)
    tl, tr, bl, br = FACETS
    pygame.draw.polygon(scr, tl, (left, top, eye))
    pygame.draw.polygon(scr, tr, (top, right, eye))
    pygame.draw.polygon(scr, bl, (left, bottom, eye))
    pygame.draw.polygon(scr, br, (bottom, right, eye))
    pygame.draw.polygon(scr, mix(COL, (255, 255, 255), 0.4), (left, top, right, bottom), 1)
    # Its eye, glowing with the pulse, and the pupil in it.
    pygame.draw.circle(scr, mix(COL, CORE, 0.6 + 0.4 * beat), eye, max(1, s * 0.3))
    pygame.draw.circle(scr, PUPIL, eye, max(1, s * 0.12))
