"""The chain: three pods (self-driving freight wagons, as a train) in a line along the track,
flying straight forward on one line of the wall (slower than the sled, so it is met from the
front). Each shot pops the nearest pod: it takes three to down it all. A pod popped by
crashing into it costs speed, like any drone; a boosting sled rams through them."""
import math

import pygame

from ..config import CRASH_BACK, DRONE_SPEED, SEG
from ..geometry import disc, floor_limit
from ..palette import mix

ARMOURED = False                # shots down it
UNLOCK = (2, 0.4)               # from gate 2
PODS = 3                        # pods in a chain...
GAP = 4.5                       # ...this far apart along the track, middle to middle (world units)
SPEED = 0.8 * DRONE_SPEED       # flying forward a little slower than a wisp (share of top speed)
SHADOW = disc(0.85)             # each pod's shadow: as wide as it is (POD_R)
# Its look: each pod a self-driving freight wagon, a plain cargo container: a dark box with
# chamfered edges, ribbed sides, neon magenta edges, and a glowing sensor bar on the end
# facing the sled. They fly as the wagons of a train, each tied to the next by twisting
# tethers of light, rocking a little. Sizes in world units; "along" the track (+ ahead),
# "across" it, "up" off the surface, from the wagon's middle.
CENTRE_UP = 1.5                 # a wagon's middle above the surface
# Its shape, level by level from the floor up: (half-length along, half-width across, height
# from the middle): a box, its edges chamfered top and bottom.
WAGON = ((1.25, 0.52, -0.75), (1.4, 0.66, -0.55), (1.4, 0.66, 0.5), (1.25, 0.52, 0.7))
BODY_BAND = 1                   # the band (between two levels) that is its body, ribbed
RIBS = 7                        # ribs down each long side...
END_RIBS = 3                    # ...and down its far end
ROCK = math.radians(3)          # each wagon rocks side to side round its middle up to this...
ROCK_RATE = 1.8                 # ...this fast (radians a second), each a little behind the last
BODY = (48, 38, 64)             # its dark body...
LIT = (78, 64, 100)             # ...its top and upper chamfers, lit from above, and its ribs...
UNDER = (30, 24, 42)            # ...its lower chamfers and floor
EDGE = (255, 60, 200)           # its neon magenta edges
SENSOR = (255, 235, 250)        # the sensor bar on the end facing the sled, white-hot...
SENSOR_BAR = (0.15, 0.85, 0.5, 0.64)  # ...this much of that end: from-to across, from-to up...
SENSOR_GLOW = (200, 60, 150)    # ...in a glow added to what is behind...
SENSOR_PULSE = 5.0              # ...throbbing this fast (radians a second)
LINK = (255, 150, 235)          # the tethers of light between two wagons...
LINK_HAZE = (150, 30, 120)      # ...each strand in a haze...
LINK_TWIST = 0.35               # ...the two strands this far from the line between wagons...
LINK_TURNS = 1.5                # ...twisting round each other this many times between two...
LINK_SPIN = 3.0                 # ...turning this fast (radians a second)...
LINK_STEPS = 12                 # ...drawn in this many pieces...
PULSE_SPEED = 0.7               # ...a bright pulse running along each this many times a second
DETAIL = 5                      # a wagon smaller than this many pixels: a plain block



def setup(o, rng):
    # cur: the nearest pod, kept by move; the first until then (a beam can reach a chain
    # the frame it is made, before it has moved).
    o.update(a0=rng.uniform(-1.2, 1.2), v=SPEED, pods=list(range(PODS)), zb=o["z"], cur=0)


def pods(o, game):
    """(index, z, angle) of each pod left, nearest first; kept on an open section's floor."""
    tr = game.track
    out = []
    for i in o["pods"]:
        z = o["zb"] + i * GAP
        a = o["a0"]
        if tr.open[int(z // SEG)]:
            lim = floor_limit(1.0, tr.hw_at(z))
            a = max(-lim, min(lim, a))
        out.append((i, z, a))
    return out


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


def shadow(r, o):
    for _, z, a in pods(o, r.game):
        r.shadow(z, a, SHADOW)


_glows = {}                     # glows (sensor bars, tether pulses) by radius in pixels, made once each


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

        if band == BODY_BAND and what != "near":          # its ribs
            n = RIBS if what == "side" else END_RIBS
            for k in range(n):
                u = (k + 1) / (n + 1)
                p0, p1 = at(u, 0.04), at(u, 0.96)
                if p0 and p1:
                    pygame.draw.line(scr, LIT, p0[:2], p1[:2], max(1, edge * 2))
        elif band == BODY_BAND:                           # the sensor bar, facing the sled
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


def _tether(r, scr, near, far, t, i):
    """The tether between two wagons ((z, a) each), from the end of one to the end of the
    other: two strands of light twisting round the line between them, and a bright pulse
    running along it."""
    (z0, a0), (z1, a1) = near, far
    z0, z1 = z0 + WAGON[1][0], z1 - WAGON[1][0]
    strands = ([], [])
    for j in range(LINK_STEPS + 1):
        f = j / LINK_STEPS
        z, a = z0 + (z1 - z0) * f, a0 + (a1 - a0) * f
        reach = LINK_TWIST * math.sin(math.pi * f)          # tied in at both wagons
        for k, pts in enumerate(strands):
            d = 2 * math.pi * LINK_TURNS * f + t * LINK_SPIN + k * math.pi
            pts.append(r.proj(z, a, reach * math.cos(d), CENTRE_UP + reach * math.sin(d), True))
    for pts in strands:
        if all(pts):
            line = [p[:2] for p in pts]
            w = max(1, int(pts[0][2] * 0.09))
            pygame.draw.lines(scr, LINK_HAZE, False, line, w * 3)
            pygame.draw.lines(scr, LINK, False, line, w)
    f = (t * PULSE_SPEED + i * 0.37) % 1.0                    # the pulse, from far wagon to near
    c = r.proj(z1 + (z0 - z1) * f, a1 + (a0 - a1) * f, 0.0, CENTRE_UP, True)
    if c:
        glow = _glow(c[2] * 0.45)
        gw = glow.get_width() // 2
        scr.blit(glow, (int(c[0]) - gw, int(c[1]) - gw), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(scr, SENSOR, c[:2], max(1, c[2] * 0.08))


def draw(r, o):
    """The wagons, far to near, each after the tether to the one beyond it."""
    scr, t = r.screen, r.game.t
    left = {i: (z, a) for i, z, a in pods(o, r.game)}
    for i in sorted(left, reverse=True):
        if i + 1 in left:
            _tether(r, scr, left[i], left[i + 1], t, i)
        _wagon(r, scr, left[i][0], left[i][1], i, t)
