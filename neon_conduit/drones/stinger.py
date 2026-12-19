"""The stinger: small and fast. It waits until the sled reaches it, then comes from behind and
overtakes. Meanwhile it can't crash into the sled, even touching it: the racer can't see it
coming, so that would not be fair; but the sled's beams can down it as soon as it is in
front of the guns. Once well past, it cuts across onto the sled's line, turning round
as it goes to face the sled, and slows down, to be caught up with: from then on it crashes
the sled; shoot it (one shot) or steer round it.

Stingers usually come in packs (PACKS). A ring is a number of stingers evenly round the tube (one
on the sled's line, as it was when the pack set off), overtaking all at once or one after
the other; each keeps its place in the ring instead of cutting across, turns round there
and slows down: the sled meets a ring of stingers facing it, to shoot or slip between. On
a ground-level run, with no tube to go round, the ring is spread across the floor instead
(still one on the sled's line). A difficulty level sets the room between neighbours (its
spacing, in metres): how many stingers make the ring depends on where it forms, many round
a tube, few across a narrow road (size_for).

Difficulty levels (difficulty.py, edit_drones.py) can leave a gap in a ring, an escape
route (EXTRAS "gap": 0 for none, else how many places from the sled's line one place of
the ring is left empty), and make stingers aggressive ("aggressive"): drawn red, once turned
round to face the sled such a stinger steers for it instead of holding its line, though
slower than the sled can swerve."""
import math
import random

import pygame

from ..config import FLOOR_Y, SEG
from ..geometry import PERIMETER, floor_limit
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
MAD_COL = (255, 50, 70)         # an aggressive one's red dart, warning it will come for the sled...
MAD_CORE = (255, 210, 200)      # ...and its fin
TRAIL = 6                       # ...and the pieces of its trail, 1.5 world units each
# The trail swings gently from side to side, a wave running down it from the dart to its tip
SWING = 0.6                     # how far its tip swings either side (world units)
SWING_RATE = 3.0                # how fast it swings (radians a second)
SWING_LAG = 0.5                 # how far behind each piece swings the one before (radians)
TAIL_LAG = 0.07                 # as it turns round, each piece of the trail follows the one
                                # before this many seconds later: the trail curves like a
                                # ribbon, then straightens out behind it
SHADOW = ((2.2, 0.0), (-1.6, 0.9), (-1.2, 0.0), (-1.6, -0.9))   # its dart's outline, from above

# Packs: the patterns stingers come in, and what the player sees of each
PACKS = {"single": "one stinger alone",
         "ring": "a ring round the tube, overtaking all at once",
         "ring in turn": "the same ring, overtaking one after the other"}
MAIN_PACK = "ring"               # the pattern a pack comes in...
ALT_PACK = "ring in turn"       # ...unless it comes in this one, with a level's chance...
ALT_ODDS = 50                   # ...or this one, in percent, where no level says
RING = 6                        # stingers in a ring without a difficulty level (see pack_size)
RING_GAP = 0.4                  # in turn: seconds between one setting off and the next
HOME_RATE = 1.2                 # an aggressive stinger steers for the sled this fast round the tube
                                # (radians a second; the sled swerves up to about 4.6)
EXTRAS = {"gap": "places away (0: none)", "aggressive": "stingers homing in"}
COUNTS = ("gap",)               # extras that are a number (see count_max); the others, chances in %
# How hard a pack is, for the drone editor's rating (see rate): rough weights, a judgement
# of what the racer has to do, not measured.
RATE_CROWD = 1.3                # a ring's difficulty grows as its size to this power: the more
                                # stingers, the narrower the room between them to slip through
RATE_IN_TURN = 1.25             # one after the other: harder than all at once. The ring is never
                                # seen whole, so its way through can't be picked ahead; each
                                # stinger cuts in where the sled may have just swerved to; and
                                # the pack keeps the racer busy longer (0.4 s more per stinger)
RATE_GAP = 0.4                  # an escape route next to the sled's line takes this share of a
                                # ring's difficulty away (besides the stinger it leaves out); one
                                # n places away, a share n times smaller
RATE_AGGRESSIVE = 0.8           # an aggressive stinger is this much harder than a plain one (it
                                # closes the room left round it, so it has to be shot)


def setup(o, rng):
    # Out of play until the sled reaches its z, then after `delay` seconds; `slot`: its
    # place in a ring (None: a lone stinger)
    # `home`: where it was placed, which decides how its ring is laid out (see ring_angle)
    o.update(v=0.0, phase="wait", delay=0.0, slot=None, aggressive=False, home=o["z"])


def size_for(spacing, track=None, z=0.0):
    """How many places a ring has with `spacing` metres between neighbours, where it forms:
    at depth z of track (None: in a tube). Round a tube, its whole wall; on a ground-level
    run, across its floor (see ring_angle)."""
    if track is not None and track.open[int(z // SEG)]:
        length = 2 * _half_floor(track.hw_at(z))
    else:
        length = PERIMETER
    return max(1, int(round(length / max(1e-6, spacing))))


def _half_floor(hw):
    """Half the width of a floor of half-width hw that a ring is spread across (metres)."""
    return FLOOR_Y * math.tan(floor_limit(1.0, hw))


def pack_size(pattern, gate):
    """How many stingers come in a pack of that pattern, gate: the gates passed so far
    (0 in a level), when no difficulty level says (a hand-made level's packs): RING."""
    return RING


def count_max(extra, size):
    """The most a count extra can be for a ring of `size` places (round a tube): a gap at
    most half the ring away from the sled's line (beyond, it comes back round the other
    side). A smaller ring (on a road) has its gap brought that much nearer."""
    return size // 2


def pack(pattern, size, rng=random, gap=0, aggressive=0.0):
    """The members of a pack: a ring of `size` places, their places in it and, in turn, when
    each sets off (going round the ring). gap: 0, or one place left empty, that many places
    from the one on the sled's line, either side at random (an escape route; the ring has
    one stinger less); aggressive: each stinger's chance to be aggressive (0 .. 1)."""
    places = size
    empty = ()
    gap = min(gap, places // 2) if places >= 3 else 0   # too small a ring for it: as far as it
                                                        # goes; under 3 places, none
    if gap >= 1:
        empty = (gap * rng.choice((-1, 1))) % places,
    wait = RING_GAP if pattern == "ring in turn" else 0.0
    slots = [i for i in range(places) if i not in empty]
    hole = empty[0] if empty else None
    return [{"slot": s, "ring": places, "hole": hole, "delay": k * wait, "aggressive": rng.random() < aggressive}
            for k, s in enumerate(slots)]


def rate(pattern, size, gap=0, aggressive=0.0):
    """How hard a pack is (no unit: only compared with others): a ring of size places, with
    a gap that many places from the sled's line (0: none), each stinger aggressive with that
    chance (0 .. 1)."""
    gap = min(gap, size // 2) if size >= 3 else 0   # as pack() has it
    r = (size - 1 if gap else size) ** RATE_CROWD * (1 + RATE_AGGRESSIVE * aggressive)
    if pattern == "ring in turn":
        r *= RATE_IN_TURN
    if gap:
        r *= 1 - RATE_GAP / gap                 # the farther the gap, the bigger the swerve to it
    return r


def ring_angle(o, base, game):
    """Where round the tube ring member o flies: its place in the ring, the first one at
    angle base. On a ground-level run (where the pack was placed), its place among n spread
    evenly across the floor, the first one the nearest to angle base, the others counted
    out from it either side (as round a tube: places past an edge come in at the other),
    the ring turned over if that keeps its gap on the road, as far from the sled as asked."""
    i, n = o["slot"], o["ring"]
    home = o.get("home", o["z"])
    if game.track.open[int(home // SEG)]:
        w = _half_floor(game.track.hw_at(home))
        xs = [w * (2 * (k + 0.5) / n - 1) for k in range(n)]
        sled = FLOOR_Y * math.tan(max(-1.4, min(1.4, base)))
        first = min(range(n), key=lambda k: abs(xs[k] - sled))
        def off(slot):
            return slot if slot <= n // 2 else slot - n
        side = 1
        hole = o.get("hole")
        if hole is not None and not 0 <= first + off(hole) < n:
            side = -1
        return math.atan(xs[(first + side * off(i)) % n] / FLOOR_Y)
    return math.remainder(base + 2 * math.pi * i / n, 2 * math.pi)


def move(o, game, dt, pz):
    phase = o["phase"]
    if phase == "wait":
        if pz < o["z"]:
            return True
        if "base" not in o:                     # the sled's line as the pack sets off
            o["base"] = game.theta
        if o["delay"] > 0:                      # in turn: its time to come is not yet
            o["delay"] -= dt
            o["z"] = pz                         # (kept up with the sled, not left behind)
            return True
        # In play: behind the sled, a little way round the tube (or at its place in the
        # ring), and closing in.
        o.update(phase="pass", z=pz - FROM)
        if o["slot"] is None:
            o["a0"] = game.theta + random.choice((-1, 1)) * LANE
        else:
            o["a0"] = ring_angle(o, o["base"], game)
        o["a"] = o["a0"]
    if o["phase"] == "pass":
        o["vel"] = game.speed + OVERTAKE
        if o["z"] - pz > CUT_AT:
            # A lone one cuts across onto the sled's line; a ring member keeps its place.
            to = game.theta if o["slot"] is None else o["a"]
            d = math.remainder(to - o["a"], 2 * math.pi)
            if abs(d) < 1e-6:                   # turning round on the spot: towards the sled
                d = math.remainder(game.theta - o["a"], 2 * math.pi) or 1.0
            o.update(phase="cut", cut_t=0.0, cut_from=o["a"], cut_to=to, turn=d)
    else:                                       # cutting across, then cruising
        o["cut_t"] += dt
        if o.get("aggressive") and o["cut_t"] - dt >= CUT_TIME:
            # Turned round: an aggressive one steers for the sled (no faster than HOME_RATE).
            d = math.remainder(game.theta - o["a"], 2 * math.pi)
            o["a"] = o["a0"] = o["a"] + max(-HOME_RATE * dt, min(HOME_RATE * dt, d))
        else:
            k = _ease(o["cut_t"] / CUT_TIME)
            d = math.remainder(o["cut_to"] - o["cut_from"], 2 * math.pi)
            o["a"] = o["a0"] = o["cut_from"] + d * k
        o["head"] = heading(o)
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


def _ease(k):
    """0 to 1 as k goes from 0 to 1, slow at both ends (0 before, 1 after)."""
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def heading(o, lag=0.0):
    """Which way the stinger points (radians from straight ahead along the track): 0 until
    it cuts across, then swinging round to half a turn, facing the sled, with its nose leading
    towards where it goes. lag: as it was that many seconds ago (for its trail)."""
    if "cut_t" not in o:
        return o.get("head", 0.0)
    return math.copysign(math.pi * _ease((o["cut_t"] - lag) / CUT_TIME), o["turn"])


def _rotate(along, across, h):
    """Point (along the track, across) turned by heading h."""
    c, s = math.cos(h), math.sin(h)
    return along * c - across * s, along * s + across * c


def turned(o):
    """A function turning a point (along the track, across) of the dart by its heading: none
    until it cuts across, half a turn once it faces the sled."""
    h = o.get("head", 0.0)
    return lambda along, across: _rotate(along, across, h)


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
    col, core = (MAD_COL, MAD_CORE) if o.get("aggressive") else (COL, CORE)
    turn = turned(o)

    def proj(along, a, across, h, rigid):
        """The screen point of a point of the dart (along, across its middle), turned."""
        along, across = turn(along - z, across)
        return r.proj(z + along, a, across, h, rigid)

    nose, tail = proj(z + 2.2, a, 0.0, 1.5, True), proj(z - 1.6, a, 0.0, 1.5, True)
    if not (nose and tail):
        return
    t = r.game.t

    # The trail: a chain of pieces from the dart's tail, each pointing the way the dart did a
    # little earlier (so it curves as the dart turns round), swinging from side to side.
    along, across = turn(-1.6, 0.0)
    points = [r.proj(z + along, a, across, 1.5, True)]
    for k in range(1, TRAIL + 1):
        h = heading(o, k * TAIL_LAG)
        d_along, d_across = _rotate(-1.5, 0.0, h)
        along, across = along + d_along, across + d_across
        s_along, s_across = _rotate(0.0, SWING * (k / TRAIL) * math.sin(t * SWING_RATE - k * SWING_LAG), h)
        points.append(r.proj(z + along + s_along, a, across + s_across, 1.5, True))
    for k in range(1, TRAIL + 1):
        p0, p1 = points[k - 1], points[k]
        if not (p0 and p1):
            break
        fade = 1.0 - k / (TRAIL + 1)
        pygame.draw.line(scr, mix(r.fog_col, col, fade), p0[:2], p1[:2], max(1, int(p0[2] * 0.35 * fade)))
    left, right = proj(z - 1.6, a, -0.9, 1.5, True), proj(z - 1.6, a, 0.9, 1.5, True)
    fin = proj(z - 1.2, a, 0.0, 2.3, True)
    if left and right and fin:
        pygame.draw.polygon(scr, col, (nose[:2], left[:2], tail[:2], right[:2]))
        pygame.draw.polygon(scr, core, (nose[:2], fin[:2], tail[:2]))
