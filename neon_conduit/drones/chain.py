"""The chain: three pods (self-driving freight wagons, as a train) in a line along the track,
flying straight forward on one line of the wall (slower than the sled, so it is met from the
front): in a tube, no higher up the wall than its difficulty level's max angle (90 degrees:
the lower half of the tube; 0: along the bottom); on a road, anywhere across it. Each shot pops the nearest pod: it takes three to down it all. A pod popped by
crashing into it costs speed, like any drone; a boosting sled rams through them."""
import math

import pygame

from ..config import CRASH_BACK, DRONE_SPEED, SEG
from ..geometry import floor_limit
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
# chamfered edges, plain sides, neon magenta edges, and a glowing sensor bar on the end
# facing the sled. They fly as the wagons of a train, rocking a little. Sizes in world units; "along" the track (+ ahead),
# "across" it, "up" off the surface, from the wagon's middle.
CENTRE_UP = 1.5                 # a wagon's middle above the surface
# Its shape, level by level from the floor up: (half-length along, half-width across, height
# from the middle): a box, its edges chamfered top and bottom.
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
SENSOR_GLOW = (200, 60, 150)    # ...in a glow added to what is behind...
SENSOR_PULSE = 5.0              # ...throbbing this fast (radians a second)
DETAIL = 5                      # a wagon smaller than this many pixels: a plain block



# Difficulty levels (difficulty.py, edit_drones.py): how many wagons the chain has, and how
# high up a tube's wall it may ride.
EXTRAS = {"pods": "wagons in the chain", "max_angle": "highest up a tube wall"}
COUNTS = ("pods", "max_angle")  # numbers (see count_max)...
EXTRA_DEFAULTS = {"pods": PODS, "max_angle": MAX_ANGLE}  # ...a new level's...
EXTRA_MIN = {"pods": 1}         # ...at least one pod
EXTRA_STEP = {"max_angle": 5}   # the drone editor's steps: 5 degrees (50 with Shift)
EXTRA_FMT = {"max_angle": "%d°"}      # ...shown in degrees


def count_max(extra, size):
    """The most a level can set: pods, or degrees up the wall."""
    return ANGLE_TOP if extra == "max_angle" else POD_MAX


def single(rng, pods=PODS, max_angle=MAX_ANGLE):
    """A chain at a difficulty level: that many pods, on a line drawn at random no more than
    max_angle degrees up a tube's wall; `across`, where it goes across a road (-1 .. 1, the
    road's edges), drawn with it: anywhere, whatever max_angle says."""
    across = rng.uniform(-1.0, 1.0)
    return {"pods": list(range(max(1, int(pods)))), "across": across,
            "a0": across * math.radians(max(0, min(ANGLE_TOP, max_angle)))}


def setup(o, rng):
    # cur: the nearest pod, kept by move; the first until then (a beam can reach a chain
    # the frame it is made, before it has moved). Without `across` (a chain placed by hand
    # in a level, at its angle) it keeps to that angle on a road too, as far as the road goes.
    o.update(a0=rng.uniform(-1.0, 1.0) * math.radians(MAX_ANGLE), v=SPEED, pods=list(range(PODS)),
             zb=o["z"], cur=0)


def pods(o, game):
    """(index, z, angle) of each pod left, nearest first. A wagon on a road, or reaching
    one, is kept on its floor (where `across` says, else as near its angle as the road
    goes); in a tube near a road (going through the door between them) it stays within the
    door's mouth, easing out to its own line on the wall over DOOR_EASE once in."""
    tr = game.track
    half = WAGON[1][0]
    out = []
    for i in o["pods"]:
        z = o["zb"] + i * GAP
        a = o["a0"]
        # The nearest road: how far the wagon is from it (0: on it, in part), and its width.
        near, hw = None, None
        for si in range(int((z - half - DOOR_EASE) // SEG), int((z + half + DOOR_EASE) // SEG) + 1):
            if 0 <= si < len(tr.open) and tr.open[si]:
                d = max(0.0, si * SEG - (z + half), (z - half) - (si + 1) * SEG)
                if near is None or d < near:
                    near, hw = d, tr.hw_at((si + 0.5) * SEG)
        if near is not None:
            lim = floor_limit(1.0, hw)
            if "across" in o:                   # its place across the road, evenly spread
                kept = math.atan(o["across"] * math.tan(lim))
            else:
                kept = max(-lim, min(lim, a))
            f = min(1.0, near / DOOR_EASE)
            a = kept + (a - kept) * f * f * (3 - 2 * f)      # eased in and out
        out.append((i, z, a))
    return out


def pieces(o, game):
    """Each wagon drawn on its own, in the segment of its near end (see drones.pieces);
    farthest first, so that of two wagons in one segment the nearer is drawn on top."""
    return [(z - WAGON[1][0], i) for i, z, a in reversed(pods(o, game))]


def move(o, game, dt, pz):
    if o["zb"] - pz < 320:
        o["zb"] += o["v"] * game.max_speed * dt
    # The pod the shots and the crash test go by: the nearest not yet passed (the last one
    # once all are, until it is left behind).
    left = pods(o, game)
    cur = next((p for p in left if p[1] > pz - CRASH_BACK - 0.5), left[-1])
    o["cur"], o["z"], o["a"] = cur
    return True


def harmless(o):
    return False


def hit(o):
    o["pods"].remove(o["cur"])
    # On to the next pod at once (move only updates it next frame, after the shots): a pod
    # rammed or crashed into must not be the one the next frame's beam hits again.
    if o["pods"]:
        o["cur"] = next((i for i in o["pods"] if i > o["cur"]), o["pods"][-1])
        o["z"] = o["zb"] + o["cur"] * GAP
    return not o["pods"]


def shadow(r, o, piece=None):
    for i, z, a in pods(o, r.game):
        if piece is None or i == piece:
            r.shadow(z, a, SHADOW)


_glows = {}                     # sensor bar glows by radius in pixels, made once each


def _glow(rad):
    """A round glow fading to nothing at rad pixels, to add to the screen; kept."""
    rad = max(2, int(rad))
    pic = _glows.get(rad)
    if pic is None:
        pic = pygame.Surface((2 * rad, 2 * rad))
        for k in range(rad, 0, -1):
            f = 2.0 * (1 - k / rad) ** 1.5
            pygame.draw.circle(pic, [min(255, int(c * f)) for c in SENSOR_GLOW], (rad, rad), k)
        _glows[rad] = pic
    return pic


def _corners():
    """The wagon's corners (along, across, up), level by level from the floor, each level's
    four: near-left, near-right, far-left, far-right."""
    return [(sa * l, sc * w, h) for l, w, h in WAGON for sa in (-1, 1) for sc in (-1, 1)]


# Its faces: (corner numbers bottom-left, bottom-right, top-right, top-left; what it is: a
# band's "near" / "far" end or "side", or "floor" / "roof"; the band's number).
_FACES = []
for _b in range(len(WAGON) - 1):
    _lo, _hi = _b * 4, _b * 4 + 4
    _FACES += [((_lo + 0, _lo + 1, _hi + 1, _hi + 0), "near", _b),
               ((_lo + 3, _lo + 2, _hi + 2, _hi + 3), "far", _b),
               ((_lo + 2, _lo + 0, _hi + 0, _hi + 2), "side", _b),
               ((_lo + 1, _lo + 3, _hi + 3, _hi + 1), "side", _b)]
_FACES += [((0, 1, 3, 2), "floor", -1), ((_hi + 0, _hi + 1, _hi + 3, _hi + 2), "roof", -1)]


FACING = -1                     # the sign of a face's winding on screen when it faces the camera


def _wagon(r, scr, z, a, i, t):
    """One wagon, rocking a little."""
    mid = r.proj(z, a, 0.0, CENTRE_UP, True)
    if not mid:
        return
    size = mid[2] * WAGON[1][1]                 # its half-width on screen, in pixels
    if size < DETAIL:
        s = max(2, size)
        pygame.draw.rect(scr, BODY, (mid[0] - s, mid[1] - s, 2 * s, 2 * s))
        pygame.draw.rect(scr, EDGE, (mid[0] - s, mid[1] - s, 2 * s, 2 * s), 1)
        return
    roll = ROCK * math.sin(t * ROCK_RATE - i * 0.7)
    cr, sr = math.cos(roll), math.sin(roll)

    def pt(along, across, up):
        """A point of the wagon, rocked round its middle, on screen."""
        across, up = across * cr - up * sr, across * sr + up * cr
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
        pygame.draw.polygon(scr, EDGE if what != "far" else (120, 30, 95), q, edge)
    if sensor and all(sensor):
        beat = 0.5 + 0.5 * math.sin(t * SENSOR_PULSE + i)
        cx = sum(p[0] for p in sensor) / 4
        cy = sum(p[1] for p in sensor) / 4
        glow = _glow(mid[2] * (0.6 + 0.2 * beat))
        gw = glow.get_width() // 2
        scr.blit(glow, (int(cx) - gw, int(cy) - gw), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.polygon(scr, mix(SENSOR_GLOW, SENSOR, 0.6 + 0.4 * beat), [p[:2] for p in sensor])


def draw(r, o, piece=None):
    """The wagons, far to near; only wagon piece if given (the race draws each in its own
    segment, see pieces)."""
    scr, t = r.screen, r.game.t
    left = {i: (z, a) for i, z, a in pods(o, r.game)}
    for i in sorted(left, reverse=True):
        if piece is None or i == piece:
            _wagon(r, scr, left[i][0], left[i][1], i, t)
