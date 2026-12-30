"""The chain: three pods (self-driving freight wagons, as a train) in a line along the track,
flying straight forward on one line of the wall (slower than the sled, so it is met from the
front): in a tube, no higher up the wall than its difficulty level's max angle (90 degrees:
the lower half of the tube; 0: along the bottom); on a road, anywhere across it.

It comes in two patterns (PACKS): a train (its wagons coupled), or a train that scatters:
met coupled, it uncouples a little ahead of the sled, its wagons fanning out, each turning
its nose into its swerve, to lines of their own spread evenly within the same limits, then
flying straight on. A scattering train is a pack of one-wagon chains, so that once apart
each wagon is shot, crashed into and downed on its own line. A third pattern, "wall", is
what an aggressive train does (a level's `aggressive` chance, for a train): drawn red from
the start, it turns a quarter round its middle wagon a little ahead of the sled, its wagons
ending side by side across the track, a wall to steer round, shoot a hole in, or boost
through. In a tube it flies on the middle of the floor or either side wall
(WALL_LINES), its wall at most WALL_TUBE (3) wagons; on a road, as many as fit across it
(the wagons over leave the track out of sight, as it sets off: trim). Should a road it
meets be narrower than that, it turns in stretches as wide as the road, each round its
own middle: rows, one behind the other. Each wagon of a wall is a one-wagon chain too. Each shot pops the nearest pod: it takes three to down it all. A pod popped by
crashing into it costs speed, like any drone; a boosting sled rams through them."""
import math
import random

import pygame

from ..config import CRASH_BACK, DRONE_SPEED, R, SEG
from ..geometry import FLOOR_Y, floor_limit, lat_angle, lat_pos
from ..palette import mix

ARMOURED = False                # shots down it
UNLOCK = (2, 0.4)               # from gate 2
PODS = 3                        # pods in a chain, unless its difficulty level says (1 to
POD_MAX = 8                     # this many)...
GAP = 4.5                       # ...this far apart along the track, middle to middle (world units)
SPEED = 0.8 * DRONE_SPEED       # flying forward a little slower than a wisp (share of top speed)
MAX_ANGLE = 90                  # in a tube, its line at most this far up the wall either side
ANGLE_TOP = 90                  # (degrees from the bottom, 180 the top), unless its difficulty
                                # level says (0 to this many)
# (its shadow: SHADOW below, the wagon's footprint)
# Its look: each pod a self-driving freight wagon, a plain cargo container: a dark box with
# chamfered edges, plain sides, neon magenta edges, and a throbbing sensor bar on the end
# facing the sled. They fly as the wagons of a train, rocking a little. Sizes in world units; "along" the track (+ ahead),
# "across" it, "up" off the surface, from the wagon's middle.
CENTRE_UP = 1.5                 # a wagon's middle above the surface
# Its shape, level by level from the floor up: (half-length along, half-width across, height
# from the middle): a box, its edges chamfered top and bottom; its ends lean in (see _corners).
WAGON = ((1.87, 0.78, -1.13), (2.09, 0.99, -0.83), (2.09, 0.99, 0.75), (1.87, 0.78, 1.05))
SHADOW = ((WAGON[1][0], -WAGON[1][1]), (WAGON[1][0], WAGON[1][1]),    # each wagon's shadow:
          (-WAGON[1][0], WAGON[1][1]), (-WAGON[1][0], -WAGON[1][1]))  # its footprint
BODY_BAND = 1                   # the band (between two levels) that is its body
DOOR_EASE = 15.0                # in a tube, this far from a road a wagon is back on its own
                                # line on the wall (world units; nearer, within the door's mouth)
ROCK = math.radians(3)          # each wagon rocks side to side round its middle up to this...
ROCK_RATE = 1.8                 # ...this fast (radians a second), each a little behind the last
BODY = (48, 38, 64)             # its dark body...
LIT = (78, 64, 100)             # ...its top and upper chamfers, lit from above...
UNDER = (30, 24, 42)            # ...its lower chamfers and floor
EDGE = (255, 60, 200)           # its neon magenta edges
SENSOR = (255, 235, 250)        # the sensor bar on the end facing the sled, white-hot...
SENSOR_BAR = (0.15, 0.85, 0.5, 0.64)  # ...this much of that end: from-to across, from-to up...
SENSOR_TINT = (200, 60, 150)    # ...tinted with this between its throbs...
SENSOR_PULSE = 5.0              # ...throbbing this fast (radians a second)
EDGE_FULL = 7.0                 # a face at least this thick on screen (pixels) has its edges in full
                                # colour; thinner, they fade into it: else the edges of far
                                # wagons, a pixel apart, flicker as they come
BAR_THIN = 8.0                  # a sensor bar thinner than this on screen (pixels) is drawn as a
                                # smooth line, so its thickness doesn't jump by a pixel
DETAIL = 5                      # a wagon smaller than this many pixels: a plain block

# Packs: its patterns, and what the player sees of each
PACKS = {"single": "one chain alone, its wagons coupled",
         "train": "its wagons coupled, as a train",
         "scatter": "a train that uncouples ahead, its wagons fanning out",
         "wall": "a red train that turns ahead into a wall across the track"}
MAIN_PACK = "train"             # the pattern a chain comes in...
ALT_PACK = "scatter"            # ...unless it comes in this one, with a level's chance...
ALT_ODDS = 0                    # ...or this one, in percent, where no level says
SPLIT_LEAD = 1.6                # a scattering train uncouples when the sled would reach it in
                                # this many seconds, at the speeds they both go...
SPLIT_TIME = 0.7                # ...its wagons fanning out over this many seconds (so they are
                                # on their own lines well before the sled comes)...
SPLIT_SPREAD = 0.7              # ...the room between them growing by this share of GAP...
YAW_MAX = math.radians(35)      # ...each turning its nose into its swerve, at most this much...
YAW_EASE = 10.0                 # ...easing to it this fast (fraction of the way a second)
WALL_TURN = math.radians(90)    # an aggressive train (a wall) turns this far round its middle
                                # wagon (a road too narrow for it: in stretches, rows)...
WALL_LEAD = 1.3                 # ...starting when the sled would reach that wagon in this many
                                # seconds, at the speeds they both go...
WALL_TIME = 0.7                 # ...over this many seconds (a wall 0.6 s before the sled comes)
WALL_LINES = (0.0, math.pi / 2, -math.pi / 2)   # in a tube, it flies on one of these lines
                                # (radians round the tube): the middle of the floor, or either
                                # side wall, whatever its level's max angle says
WALL_TUBE = 3                   # a wall has at most this many wagons in a tube; on a road, as
                                # many as fit across it side by side. Decided when it sets off
                                # (out of sight, WAKE ahead), from the track it will turn on:
                                # the wagons over leave the track there
WALL_SPAN = 60                  # (that track: this many segments from where it sets off)
WAKE = 320                      # a chain flies once the sled is this near (world units)
MAD_EDGE = (255, 50, 70)        # an aggressive train's red edges, warning it will turn...
MAD_FAR = (130, 25, 35)         # ...its far edges...
MAD_TINT = (220, 40, 50)        # ...and its sensor bar's tint



# Difficulty levels (difficulty.py, edit_drones.py): how many wagons the chain has, how
# high up a tube's wall it may ride, and a train's chance to be aggressive (to turn into a
# wall; a train that scatters never does).
EXTRAS = {"pods": "wagons in the chain", "max_angle": "highest up a tube wall",
          "aggressive": "trains forming walls"}
COUNTS = ("pods", "max_angle")  # numbers (see count_max)...
EXTRA_DEFAULTS = {"pods": PODS, "max_angle": MAX_ANGLE}  # ...a new level's...
EXTRA_MIN = {"pods": 1}         # ...at least one pod
EXTRA_STEP = {"max_angle": 5}   # the drone editor's steps: 5 degrees (50 with Shift)
EXTRA_FMT = {"max_angle": "%d°"}      # ...shown in degrees


def count_max(extra, size):
    """The most a level can set: pods, or degrees up the wall."""
    return ANGLE_TOP if extra == "max_angle" else POD_MAX


def single(rng, pods=PODS, max_angle=MAX_ANGLE, aggressive=0.0):
    """A chain at a difficulty level: that many pods, on a line drawn at random no more than
    max_angle degrees up a tube's wall; `across`, where it goes across a road (-1 .. 1, the
    road's edges), drawn with it: anywhere, whatever max_angle says."""
    across = rng.uniform(-1.0, 1.0)
    return {"pods": list(range(max(1, int(pods)))), "across": across,
            "a0": across * math.radians(max(0, min(ANGLE_TOP, max_angle)))}


def pack_size(pattern, gate):
    """A chain is one pack, whatever its pattern (its wagons are its pods)."""
    return 1


def pack(pattern, size, rng=None, pods=PODS, max_angle=MAX_ANGLE, aggressive=0.0):
    """A chain in that pattern (size: unused): a train, one chain (as single), unless it is
    aggressive (with that chance, 0 .. 1): then a wall; or a train that scatters, one chain
    a wagon, coupled at first (one behind the other on one line), each with the line it
    fans out to: `fan` in a tube, `fan_across` on a road, spread evenly within the level's
    max angle or across the road, shuffled so they go every way. A wall: one chain a wagon
    too, coupled at first, each knowing how many wagons the train has (`train`) and which
    way it turns (`wall`: +1, its near end swinging towards +across; -1 the other way)."""
    rng = rng or random.Random()
    one = single(rng, pods, max_angle)
    n = len(one["pods"])
    if pattern == "train" and aggressive and rng.random() < aggressive:
        pattern = "wall"
    if pattern == "wall":
        turn = rng.choice((-1, 1))
        line = rng.choice(WALL_LINES)
        return [{"pods": [k], "a0": line, "across": one["across"], "wall": turn, "train": n,
                 "turn": 0.0, "aggressive": True} for k in range(n)]
    if pattern != "scatter":
        return [one]
    top = math.radians(max(0, min(ANGLE_TOP, max_angle)))
    places = list(range(n))
    rng.shuffle(places)
    return [{"pods": [k], "a0": one["a0"], "across": one["across"], "split": 0.0,
             "fan": top * (2 * (places[k] + 0.5) / n - 1), "fan_across": 2 * (places[k] + 0.5) / n - 1}
            for k in range(n)]


def describe(pack):
    """What a chain pack is, in words (the drone editor's preview)."""
    n = sum(len(o["pods"]) for o in pack)
    if "fan" in pack[0]:
        return "%d wagons, scattering ahead" % n
    if "wall" in pack[0]:
        return "%d wagons, aggressive: turning into a wall" % n
    return "a train of %d wagon%s" % (n, "s" if n > 1 else "")


def setup(o, rng):
    # cur: the nearest pod, kept by move; the first until then (a beam can reach a chain
    # the frame it is made, before it has moved). Without `across` (a chain placed by hand
    # in a level, at its angle) it keeps to that angle on a road too, as far as the road goes.
    o.update(a0=rng.uniform(-1.0, 1.0) * math.radians(MAX_ANGLE), v=SPEED, pods=list(range(PODS)),
             zb=o["z"], cur=0)


def pods(o, game):
    """(index, z, angle) of each pod left, nearest first (see _place)."""
    return [(i,) + place(o, game, i)[:2] for i in o["pods"]]


def place(o, game, i):
    """(z, angle, yaw) of pod i. A wagon on a road, or reaching one, is kept on its floor
    (where `across` says, else as near its angle as the road goes); in a tube near a road
    (going through the door between them) it stays within the door's mouth, easing out to
    its own line on the wall over DOOR_EASE once in. A scattering wagon fans out to its own
    line; a wall's wagon swings round the train's middle, sideways along the surface. On a
    road too narrow for the whole wall, the train turns in stretches of as many wagons as
    the road has room for, each round its own middle: rows, one behind the other."""
    tr = game.track
    half = WAGON[1][0]
    apart = _ease(o.get("split", 0.0))         # a scattering wagon: how far it has fanned out
    z = o["zb"] + i * GAP * (1 + SPLIT_SPREAD * apart)
    a = o["a0"]
    yaw = o.get("yaw", 0.0)
    if "fan" in o:
        a += (o["fan"] - a) * apart
    if "wall" in o:                             # a wall's wagon, round the train's middle
        mid = (o["train"] - 1) / 2 * GAP
        off = i * GAP - mid                     # along the train from its middle
        turn = WALL_TURN * _ease(o["turn"])
        z = o["zb"] + mid + off * math.cos(turn)
        a = lat_angle(lat_pos(a) + o["wall"] * off * math.sin(turn))
        yaw = o["wall"] * turn
    # The nearest road: how far the wagon is from it (0: on it, in part), and its width.
    near, hw = None, None
    for si in range(int((z - half - DOOR_EASE) // SEG), int((z + half + DOOR_EASE) // SEG) + 1):
        if 0 <= si < len(tr.open) - 1 and tr.open[si]:    # (and its width there known)
            d = max(0.0, si * SEG - (z + half), (z - half) - (si + 1) * SEG)
            if near is None or d < near:
                near, hw = d, tr.hw_at((si + 0.5) * SEG)
    if near is not None:
        lim = floor_limit(1.0, hw)
        if "across" in o:                       # its place across the road, evenly spread...
            kept = math.atan(o["across"] * math.tan(lim))
        else:                                   # ...or as near its angle as the road goes
            kept = max(-lim, min(lim, o["a0"]))
        if "fan" in o:                          # a scattering wagon, fanning out across it
            kept += (math.atan(o["fan_across"] * math.tan(lim)) - kept) * apart
        road_z, road_yaw = z, yaw
        if "wall" in o:                         # a wall's wagon, its row on the road
            room = FLOOR_Y * math.tan(floor_limit(WAGON[1][0], hw))   # its middles' half-room
            fit = max(1, int(2 * max(0.0, room) // GAP) + 1)          # wagons in a row
            first = i // fit * fit              # its row: this stretch of the train...
            count = min(fit, o["train"] - first)
            row_mid = (first + (count - 1) / 2) * GAP                 # ...turning round its middle
            row_off = i * GAP - row_mid
            turn = WALL_TURN * _ease(o["turn"])
            side = (count - 1) / 2 * GAP * math.sin(turn)            # the row's half-length
            middle = max(-max(0.0, room - side), min(max(0.0, room - side), FLOOR_Y * math.tan(kept)))
            road_z = o["zb"] + row_mid + row_off * math.cos(turn)
            kept = math.atan((middle + o["wall"] * row_off * math.sin(turn)) / FLOOR_Y)
            road_yaw = o["wall"] * turn
        f = min(1.0, near / DOOR_EASE)
        f = f * f * (3 - 2 * f)                 # eased in and out
        a = kept + (a - kept) * f
        z = road_z + (z - road_z) * f
        yaw = road_yaw + (yaw - road_yaw) * f
    return z, a, yaw


def pieces(o, game):
    """Each wagon drawn on its own, in the segment of its near end (see drones.pieces);
    farthest first, so that of two wagons in one segment the nearer is drawn on top."""
    return [(z - WAGON[1][0], i) for i, z, a in reversed(pods(o, game))]


def _ease(k):
    """0 to 1 as k goes from 0 to 1, slow at both ends."""
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def _lat(game, z, a):
    """How far across the surface angle a is at depth z (world units)."""
    return lat_pos(a, game.track.open[int(z // SEG)])


def move(o, game, dt, pz):
    before = pods(o, game) if "fan" in o else None
    if "wall" in o and o["turn"] < 1.0:
        # An aggressive train: turning into a wall once the sled is WALL_LEAD seconds from
        # its middle, over WALL_TIME (all its wagons alike: they all go by the same middle).
        closing = max(1.0, game.speed - o["v"] * game.max_speed)
        if o["zb"] + (o["train"] - 1) / 2 * GAP - pz < WALL_LEAD * closing:
            o["turn"] = min(1.0, o["turn"] + dt / WALL_TIME)
    if "wall" in o and "cap" not in o and o["zb"] - pz < WAKE:
        trim(o, game)                           # an aggressive train setting off: its size
        if o.get("gone"):
            return True
    if o["zb"] - pz < WAKE:
        o["zb"] += o["v"] * game.max_speed * dt
    if before and o["split"] < 1.0:
        # A scattering wagon: uncoupled once the sled is SPLIT_LEAD seconds away, fanning out
        # over SPLIT_TIME, its nose turned into its swerve.
        closing = max(1.0, game.speed - o["v"] * game.max_speed)
        if o["zb"] - pz < SPLIT_LEAD * closing:
            o["split"] = min(1.0, o["split"] + dt / SPLIT_TIME)
    if before:
        (_, z0, a0), (_, z1, a1) = before[0], pods(o, game)[0]
        side = _lat(game, z1, a1) - _lat(game, z0, a0)
        yaw = max(-YAW_MAX, min(YAW_MAX, math.atan2(side, max(1e-6, z1 - z0))))
        o["yaw"] = o.get("yaw", 0.0) + (yaw - o.get("yaw", 0.0)) * min(1.0, YAW_EASE * dt)
    # The pod the shots and the crash test go by: the nearest not yet passed (the last one
    # once all are, until it is left behind).
    left = pods(o, game)
    if "wall" in o and left:
        o["yaw"] = place(o, game, left[0][0])[2]
    cur = next((p for p in left if p[1] > pz - CRASH_BACK - 0.5), left[-1])
    o["cur"], o["z"], o["a"] = cur
    return True


def trim(o, game):
    """A wall's wagon, as its train sets off: the train keeps no more wagons than its wall
    may have where it will turn (WALL_TUBE in a tube, as many as fit across a road: see
    WALL_SPAN); this wagon leaves the track (o["gone"]) if it is one too many."""
    tr = game.track
    first = max(0, int(o["zb"] // SEG))
    span = range(first, min(len(tr.open) - 1, first + WALL_SPAN))
    if all(tr.open[i] for i in span):
        room = FLOOR_Y * math.tan(floor_limit(WAGON[1][0], min(tr.width[i] for i in span)))
        cap = max(1, int(2 * max(0.0, room) // GAP) + 1)
    else:
        cap = WALL_TUBE
    o["cap"] = o["train"] = min(o["train"], cap)
    if o["pods"] and o["pods"][0] >= cap:
        o["gone"] = True


def harmless(o):
    return False


def half_w(o):
    """Its half-width along the wall (world units): its wagon's, turned as far as it is (a
    wall's wagon, end on to the sled, is twice as wide as a train's)."""
    yaw = abs(o.get("yaw", 0.0))
    return WAGON[1][1] * math.cos(yaw) + WAGON[1][0] * math.sin(yaw)


def hit(o):
    o["pods"].remove(o["cur"])
    # On to the next pod at once (move only updates it next frame, after the shots): a pod
    # rammed or crashed into must not be the one the next frame's beam hits again.
    if o["pods"]:
        o["cur"] = next((i for i in o["pods"] if i > o["cur"]), o["pods"][-1])
        o["z"] = o["zb"] + o["cur"] * GAP
    return not o["pods"]


def _turn(along, across, yaw):
    """Point (along the track, across it) of a wagon turned by yaw (nose towards +across)."""
    c, s = math.cos(yaw), math.sin(yaw)
    return along * c - across * s, along * s + across * c


def shadow(r, o, piece=None):
    yaw = o.get("yaw", 0.0)
    for i, z, a in pods(o, r.game):
        if piece is None or i == piece:
            r.shadow(z, a, [_turn(along, across, yaw) for along, across in SHADOW] if yaw else SHADOW)


def _corners():
    """The wagon's corners (along, across, up), level by level from the floor, each level's
    four: near-left, near-right, far-left, far-right. Seen from its side a wagon is a
    trapezoid, always the same, wherever it flies: each end leans in, shorter by 1 / R per
    unit up from the surface, so that it points at the middle of the tube when the wagon is
    turned across the curved wall. The wagons of a wall there, side by side, then fit
    together instead of cutting into each other."""
    return [(sa * l * (1 - (CENTRE_UP + h) / R), sc * w, h)
            for l, w, h in WAGON for sa in (-1, 1) for sc in (-1, 1)]


# Its faces: (corner numbers bottom-left, bottom-right, top-right, top-left; what it is: a
# band's "near" / "far" end or "side", or "floor" / "roof"; the band's number).
_FACES = []
for _b in range(len(WAGON) - 1):
    _lo, _hi = _b * 4, _b * 4 + 4
    _FACES += [((_lo + 0, _lo + 1, _hi + 1, _hi + 0), "near", _b),
               ((_lo + 3, _lo + 2, _hi + 2, _hi + 3), "far", _b),
               ((_lo + 2, _lo + 0, _hi + 0, _hi + 2), "side", _b),
               ((_lo + 1, _lo + 3, _hi + 3, _hi + 1), "side", _b)]
_FACES += [((2, 3, 1, 0), "floor", -1), ((_hi + 0, _hi + 1, _hi + 3, _hi + 2), "roof", -1)]   # (the floor as seen from below)


FACING = -1                     # the sign of a face's winding on screen when it faces the camera


def _thick(q):
    """How thick a four-cornered face is on screen, in pixels: its area over its longest side."""
    area = abs(sum(q[k - 1][0] * q[k][1] - q[k][0] * q[k - 1][1] for k in range(4))) / 2
    return area / max(1e-6, max(math.dist(q[k - 1], q[k]) for k in range(4)))


def _edges(scr, face, col, q, width):
    """A face's edges, in col, faded into the face's own colour where it is thin on screen
    (EDGE_FULL); smooth when a pixel wide, so that they glide instead of jumping."""
    col = mix(face, col, min(1.0, _thick(q) / EDGE_FULL))
    if width > 1:
        pygame.draw.polygon(scr, col, q, width)
    else:
        pygame.draw.aalines(scr, col, True, q)


def _wagon(r, scr, z, a, i, t, yaw=0.0, mad=False):
    """One wagon, rocking a little, its nose turned by yaw (towards +across); red if mad
    (an aggressive train's)."""
    edge_col, far_col, tint = (MAD_EDGE, MAD_FAR, MAD_TINT) if mad else (EDGE, (120, 30, 95), SENSOR_TINT)
    mid = r.proj(z, a, 0.0, CENTRE_UP, True)
    if not mid:
        return
    size = mid[2] * WAGON[1][1]                 # its half-width on screen, in pixels
    if size < DETAIL:
        s = max(2, size)
        pygame.draw.rect(scr, BODY, (mid[0] - s, mid[1] - s, 2 * s, 2 * s))
        pygame.draw.rect(scr, edge_col, (mid[0] - s, mid[1] - s, 2 * s, 2 * s), 1)
        return
    roll = ROCK * math.sin(t * ROCK_RATE - i * 0.7)
    cr, sr = math.cos(roll), math.sin(roll)

    def pt(along, across, up):
        """A point of the wagon, rocked round its middle and turned, on screen."""
        across, up = across * cr - up * sr, across * sr + up * cr
        if yaw:
            along, across = _turn(along, across, yaw)
        return r.proj(z + along, a, across, CENTRE_UP + up, True)

    local = _corners()
    corners = [pt(*c) for c in local]
    if not all(corners):
        return
    edge = max(1, int(mid[2] * 0.035))
    sensor = None
    # Its faces, farthest first (a convex shape: those nearer the camera end on top).
    for idx, what, band in sorted(_FACES, key=lambda f: sum(corners[k][2] for k in f[0])):
        q = [corners[k][:2] for k in idx]
        if sum(q[k - 1][0] * q[k][1] - q[k][0] * q[k - 1][1] for k in range(4)) * FACING < 0:
            continue                            # turned away: hidden behind the others
        if what == "roof" or band > BODY_BAND:
            col = LIT
        elif what == "floor" or band < BODY_BAND:
            col = UNDER
        else:
            col = BODY
        pygame.draw.polygon(scr, col, q)
        c = [local[k] for k in idx]

        def at(u, v):
            lo = [c[0][j] + (c[1][j] - c[0][j]) * u for j in range(3)]
            hi = [c[3][j] + (c[2][j] - c[3][j]) * u for j in range(3)]
            return pt(*[lo[j] + (hi[j] - lo[j]) * v for j in range(3)])

        if band == BODY_BAND and what == "near":          # the sensor bar, facing the sled
            u0, u1, v0, v1 = SENSOR_BAR
            sensor = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
        _edges(scr, col, edge_col if what != "far" else far_col, q, edge)
    if sensor and all(sensor):
        beat = 0.5 + 0.5 * math.sin(t * SENSOR_PULSE + i)
        col = mix(tint, SENSOR, 0.6 + 0.4 * beat)
        bar = [p[:2] for p in sensor]
        thick = _thick(bar)
        if thick >= BAR_THIN:
            pygame.draw.polygon(scr, col, bar)
        else:
            # Lines come in whole pixels: one of the whole pixels of its thickness, over one
            # a pixel wider each side, as faint as the fraction left: it grows without a jump.
            ends = [((bar[j][0] + bar[k][0]) / 2, (bar[j][1] + bar[k][1]) / 2) for j, k in ((0, 3), (1, 2))]
            whole = int(thick)
            if whole:
                pygame.draw.aaline(scr, mix(BODY, col, (thick - whole) / 2), *ends, whole + 2)
                pygame.draw.aaline(scr, col, *ends, whole)
            else:
                pygame.draw.aaline(scr, mix(BODY, col, thick), *ends)


def draw(r, o, piece=None):
    """The wagons, far to near; only wagon piece if given (the race draws each in its own
    segment, see pieces)."""
    scr, t = r.screen, r.game.t
    left = {i: (z, a) for i, z, a in pods(o, r.game)}
    for i in sorted(left, reverse=True):
        if piece is None or i == piece:
            _wagon(r, scr, left[i][0], left[i][1], i, t, o.get("yaw", 0.0), o.get("aggressive", False))
