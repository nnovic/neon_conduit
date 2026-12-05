"""The stinger: small and fast. It waits until the sled reaches it, then comes from behind and
overtakes. Meanwhile it can't crash into the sled, even touching it: the racer can't see it
coming, so that would not be fair; but the sled's beams can down it as soon as it is in
front of the guns. Once well past, it cuts across onto the sled's line, turning round
as it goes to face the sled, and slows down, to be caught up with: from then on it crashes the sled; shoot it (one shot) or steer round it."""
import math
import random

import pygame

from ..palette import mix

ARMOURED = False                # shots down it
UNLOCK = (1, 0.5)               # from gate 1, about one for every two wisps
FROM = 30.0                     # it shows up this far behind the sled (behind the camera too)...
LANE = 1.3                      # ...this far round the tube from it (radians), out of its way...
OVERTAKE = 45.0                 # ...and overtakes it this much faster (world units a second)
CUT_AT = 40.0                   # once this far ahead of the sled, it cuts across...
CUT_TIME = 0.6                  # ...onto the sled's line, taking this many seconds, turning
                                # round meanwhile to face the sled...
SLOW = 0.35                     # ...and slows down to this fraction of top speed, to be caught
EASE = 1.5                      # how fast its speed eases to that (fraction of the gap per second)
COL = (40, 220, 255)            # its cyan dart...
CORE = (220, 250, 255)          # ...its pale fin...
TRAIL = 6                       # ...and the pieces of its trail, 1.5 world units each
# The trail swings gently from side to side, a wave running down it from the dart to its tip
SWING = 0.6                     # how far its tip swings either side (world units)
SWING_RATE = 3.0                # how fast it swings (radians a second)
SWING_LAG = 0.5                 # how far behind each piece swings the one before (radians)
SHADOW = ((2.2, 0.0), (-1.6, 0.9), (-1.2, 0.0), (-1.6, -0.9))   # its dart's outline, from above


def setup(o, rng):
    o.update(v=0.0, phase="wait")       # out of play until the sled reaches its z


def move(o, game, dt, pz):
    phase = o["phase"]
    if phase == "wait":
        if pz < o["z"]:
            return True
        # In play: behind the sled, a little way round the tube, and closing in.
        o.update(phase="pass", z=pz - FROM, a0=game.theta + random.choice((-1, 1)) * LANE)
        o["a"] = o["a0"]
    if o["phase"] == "pass":
        o["vel"] = game.speed + OVERTAKE
        if o["z"] - pz > CUT_AT:
            o.update(phase="cut", cut_t=0.0, cut_from=o["a"], cut_to=game.theta)
    else:                                       # cutting across, then cruising
        o["cut_t"] += dt
        k = min(1.0, o["cut_t"] / CUT_TIME)
        k = k * k * (3 - 2 * k)
        d = math.remainder(o["cut_to"] - o["cut_from"], 2 * math.pi)
        o["a"] = o["a0"] = o["cut_from"] + d * k
        o["head"] = math.copysign(math.pi * k, d)   # nose swinging round towards where it goes
        o["vel"] += (SLOW * game.max_speed - o["vel"]) * min(1.0, EASE * dt)
    o["z"] += o["vel"] * dt
    return True


def harmless(o):
    """No crash with the sled until it has gone past and cuts across."""
    return o["phase"] in ("wait", "pass")


def shootable(o):
    """Beams hit it as soon as it is in play, overtaking included (not while it waits)."""
    return o["phase"] != "wait"


def hit(o):
    return True                 # one shot


def turned(o):
    """A function turning a point (along the track, across) of the dart by its heading: none
    until it cuts across, half a turn once it faces the sled."""
    h = o.get("head", 0.0)
    c, s = math.cos(h), math.sin(h)
    return lambda along, across: (along * c - across * s, along * s + across * c)


def shadow(r, o):
    if o["phase"] != "wait":                    # waiting, it is not there yet
        turn = turned(o)
        r.shadow(o["z"], o["a"], [turn(*p) for p in SHADOW])


def draw(r, o):
    """A thin dart with a fading trail behind it, swinging gently from side to side (more
    towards its tip). It points ahead along the track, then turns round to face the sled."""
    if o["phase"] == "wait":
        return
    scr, z, a = r.screen, o["z"], o["a"]
    turn = turned(o)

    def proj(along, a, across, h, rigid):
        """The screen point of a point of the dart (along, across its middle), turned."""
        along, across = turn(along - z, across)
        return r.proj(z + along, a, across, h, rigid)

    nose, tail = proj(z + 2.2, a, 0.0, 1.5, True), proj(z - 1.6, a, 0.0, 1.5, True)
    if not (nose and tail):
        return
    t = r.game.t

    def swing(k):
        """How far piece k's end of the trail is off to the side (0: the dart's tail)."""
        return SWING * (k / TRAIL) * math.sin(t * SWING_RATE - k * SWING_LAG)

    for k in range(1, TRAIL + 1):
        p0 = proj(z - 1.6 - (k - 1) * 1.5, a, swing(k - 1), 1.5, True)
        p1 = proj(z - 1.6 - k * 1.5, a, swing(k), 1.5, True)
        if not (p0 and p1):
            break
        fade = 1.0 - k / (TRAIL + 1)
        pygame.draw.line(scr, mix(r.fog_col, COL, fade), p0[:2], p1[:2], max(1, int(p0[2] * 0.35 * fade)))
    left, right = proj(z - 1.6, a, -0.9, 1.5, True), proj(z - 1.6, a, 0.9, 1.5, True)
    fin = proj(z - 1.2, a, 0.0, 2.3, True)
    if left and right and fin:
        pygame.draw.polygon(scr, COL, (nose[:2], left[:2], tail[:2], right[:2]))
        pygame.draw.polygon(scr, CORE, (nose[:2], fin[:2], tail[:2]))
