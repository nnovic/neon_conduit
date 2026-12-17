"""The chain: three pods (gondola cabins hanging from one cable) in a line along the track,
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
GAP = 6.0                       # ...this far apart along the track (world units)
SPEED = 0.8 * DRONE_SPEED       # flying forward a little slower than a wisp (share of top speed)
SHADOW = disc(0.85)             # each pod's shadow: as wide as it is (POD_R)
# Its look: each pod a gondola lift cabin, as on a ski lift: a dark frame with tinted glass
# almost all round, its sides flaring out below the middle and rising straight to a flat
# roof, slats under the roof, doors on its long sides, neon magenta edges, and a headlamp
# facing the sled; hanging from a curved arm, gripping one cable running through the chain,
# and swinging a little on it. Sizes in world units; "along" the track (+ ahead), "across"
# it, "up" off the surface, from the cabin's middle.
CENTRE_UP = 1.5                 # a cabin's middle above the surface
# Its shape, level by level from the floor up: (half-length along, half-width across, height
# from the middle). Narrow floor, flaring out, straight up, in a little to the roof.
CABIN = ((0.58, 0.48, -0.85), (0.78, 0.66, -0.35), (0.78, 0.66, 0.42), (0.68, 0.56, 0.75))
GLASS_BANDS = (0, 1)            # the bands (between two levels) that are glass; the top one
                                # is frame, with slats
SLATS = 2                       # slats across the top band
PANE = (0.1, 0.9, 0.09, 0.91)   # a pane within its band: from-to across, from-to up
CABLE_UP = 1.95                 # the cable this far above a cabin's middle...
CABLE_OUT = 2.0                 # ...reaching this far beyond the end cabins...
CABLE_SAG = 0.25                # ...sagging this much between two
# The hanger: from the roof's middle, out to one side and back over to the grip, as points
# (across, up) from the cabin's middle.
ARM = ((0.0, 0.75), (0.3, 0.95), (0.42, 1.25), (0.36, 1.6), (0.12, 1.85), (0.0, CABLE_UP))
SWING = math.radians(7)         # cabins swing on their hangers up to this, side to side...
SWING_RATE = 1.8                # ...this fast (radians a second), each a little behind the last
FRAME = (48, 38, 64)            # its dark frame...
FRAME_LIT = (78, 64, 100)       # ...its roof, lit from above...
EDGE = (255, 60, 200)           # ...its neon magenta edges
GLASS = (95, 70, 170)           # its tinted glass, catching the light...
GLASS_LOW = (60, 40, 110)       # ...darker on the flare below...
GLASS_FAR = (40, 28, 62)        # ...dark on the far side...
SHEEN = (225, 200, 255)         # ...the sky's reflection, lightening it towards its top...
SHEEN_AT = 0.55                 # ...from this share of its height up
METAL = (170, 175, 205)         # the hanger, grip and cable, bright steel
LINK = (255, 150, 235)          # the tethers of light between two cabins...
LINK_HAZE = (150, 30, 120)      # ...each strand in a haze...
LINK_TWIST = 0.35               # ...the two strands this far from the line between cabins...
LINK_TURNS = 1.5                # ...twisting round each other this many times between two...
LINK_SPIN = 3.0                 # ...turning this fast (radians a second)...
LINK_STEPS = 12                 # ...drawn in this many pieces...
PULSE_SPEED = 0.7               # ...a bright pulse running along each this many times a second
LAMP = (255, 240, 220)          # its headlamp, white-hot...
LAMP_GLOW = (200, 60, 150)      # ...in a glow added to what is behind...
LAMP_PULSE = 5.0                # ...throbbing this fast (radians a second)
DETAIL = 5                      # a cabin smaller than this many pixels: a plain block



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


_glows = {}                     # headlamp glows by radius in pixels, made once each


def _glow(rad):
    """A round glow fading to nothing at rad pixels, to add to the screen; kept."""
    rad = max(2, int(rad))
    pic = _glows.get(rad)
    if pic is None:
        pic = pygame.Surface((2 * rad, 2 * rad))
        for k in range(rad, 0, -1):
            f = 2.0 * (1 - k / rad) ** 1.5
            pygame.draw.circle(pic, [min(255, int(c * f)) for c in LAMP_GLOW], (rad, rad), k)
        _glows[rad] = pic
    return pic


def _corners():
    """The cabin's corners (along, across, up), level by level from the floor, each level's
    four: near-left, near-right, far-left, far-right."""
    return [(sa * l, sc * w, h) for l, w, h in CABIN for sa in (-1, 1) for sc in (-1, 1)]


# Its faces: (corner numbers bottom-left, bottom-right, top-right, top-left; what it is: a
# band's "near" / "far" end or "side", or "floor" / "roof"; the band's number).
_FACES = []
for _b in range(len(CABIN) - 1):
    _lo, _hi = _b * 4, _b * 4 + 4
    _FACES += [((_lo + 0, _lo + 1, _hi + 1, _hi + 0), "near", _b),
               ((_lo + 3, _lo + 2, _hi + 2, _hi + 3), "far", _b),
               ((_lo + 2, _lo + 0, _hi + 0, _hi + 2), "side", _b),
               ((_lo + 1, _lo + 3, _hi + 3, _hi + 1), "side", _b)]
_FACES += [((0, 1, 3, 2), "floor", -1), ((_hi + 0, _hi + 1, _hi + 3, _hi + 2), "roof", -1)]


FACING = -1                     # the sign of a face's winding on screen when it faces the camera


def _cabin(r, scr, z, a, i, t):
    """One cabin and its hanger, swinging from its grip on the cable."""
    mid = r.proj(z, a, 0.0, CENTRE_UP, True)
    if not mid:
        return
    size = mid[2] * CABIN[1][1]                 # its half-width on screen, in pixels
    if size < DETAIL:
        s = max(2, size)
        pygame.draw.rect(scr, FRAME, (mid[0] - s, mid[1] - s, 2 * s, 2 * s))
        pygame.draw.rect(scr, EDGE, (mid[0] - s, mid[1] - s, 2 * s, 2 * s), 1)
        return
    roll = SWING * math.sin(t * SWING_RATE - i * 0.7)
    cr, sr = math.cos(roll), math.sin(roll)

    def pt(along, across, up):
        """A point of the cabin, swung round its grip on the cable, on screen."""
        up -= CABLE_UP
        across, up = across * cr - up * sr, across * sr + up * cr
        return r.proj(z + along, a, across, CENTRE_UP + CABLE_UP + up, True)

    local = _corners()
    corners = [pt(*c) for c in local]
    if not all(corners):
        return
    # The hanger, curving from the roof out to one side and back over to the grip.
    arm = [pt(0.0, across, up) for across, up in ARM]
    if all(arm):
        pygame.draw.lines(scr, METAL, False, [p[:2] for p in arm], max(2, int(mid[2] * 0.12)))
        g = max(2, mid[2] * 0.09)
        grip = arm[-1]
        pygame.draw.rect(scr, METAL, (grip[0] - g * 2, grip[1] - g, g * 4, g * 2), border_radius=int(g * 0.5))
    edge = max(1, int(mid[2] * 0.035))
    # Its faces, farthest first (a convex shape: those nearer the camera end on top).
    for idx, what, band in sorted(_FACES, key=lambda f: sum(corners[k][2] for k in f[0])):
        q = [corners[k][:2] for k in idx]
        if sum(q[k - 1][0] * q[k][1] - q[k][0] * q[k - 1][1] for k in range(4)) * FACING < 0:
            continue                            # turned away: hidden behind the others
        far = what == "far"
        pygame.draw.polygon(scr, FRAME_LIT if what == "roof" else FRAME, q)
        c = [local[k] for k in idx]

        def at(u, v):
            lo = [c[0][j] + (c[1][j] - c[0][j]) * u for j in range(3)]
            hi = [c[3][j] + (c[2][j] - c[3][j]) * u for j in range(3)]
            return pt(*[lo[j] + (hi[j] - lo[j]) * v for j in range(3)])

        if band in GLASS_BANDS:
            u0, u1, v0, v1 = PANE
            panes = [(u0, 0.5 - 0.02, v0, v1), (0.5 + 0.02, u1, v0, v1)] if what == "side" else [PANE]
            for pu0, pu1, pv0, pv1 in panes:    # the long sides: two doors
                w = [at(pu0, pv0), at(pu1, pv0), at(pu1, pv1), at(pu0, pv1)]
                if all(w):
                    col = GLASS_FAR if far else (GLASS_LOW if band == 0 else GLASS)
                    pygame.draw.polygon(scr, col, [p[:2] for p in w])
                    if not far:                 # the reflection over its upper part
                        v = pv0 + (pv1 - pv0) * SHEEN_AT
                        m = [at(pu0, v), at(pu1, v)]
                        if all(m):
                            pygame.draw.polygon(scr, mix(col, SHEEN, 0.3 if band else 0.15),
                                                [m[0][:2], m[1][:2], w[2][:2], w[3][:2]])
                            pygame.draw.line(scr, SHEEN, w[3][:2], w[2][:2], edge)
        elif what in ("near", "far", "side"):   # the top band's slats
            for k in range(SLATS):
                v = (k + 1) / (SLATS + 1)
                p0, p1 = at(0.06, v), at(0.94, v)
                if p0 and p1:
                    pygame.draw.line(scr, FRAME_LIT, p0[:2], p1[:2], edge)
        pygame.draw.polygon(scr, EDGE if not far else (120, 30, 95), q, edge)
    # Its headlamp, low on the end facing the sled, throbbing in its glow.
    lamp = pt(-CABIN[0][0] - 0.12, 0.0, -0.6)
    if lamp:
        beat = 0.5 + 0.5 * math.sin(t * LAMP_PULSE + i)
        glow = _glow(mid[2] * (0.45 + 0.15 * beat))
        gw = glow.get_width() // 2
        scr.blit(glow, (int(lamp[0]) - gw, int(lamp[1]) - gw), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(scr, LAMP, lamp[:2], max(1, mid[2] * 0.08))


def _tether(r, scr, near, far, t, i):
    """The tether between two cabins ((z, a) each), from the end of one to the end of the
    other: two strands of light twisting round the line between them, and a bright pulse
    running along it."""
    (z0, a0), (z1, a1) = near, far
    z0, z1 = z0 + CABIN[1][0], z1 - CABIN[1][0]
    strands = ([], [])
    for j in range(LINK_STEPS + 1):
        f = j / LINK_STEPS
        z, a = z0 + (z1 - z0) * f, a0 + (a1 - a0) * f
        reach = LINK_TWIST * math.sin(math.pi * f)          # tied in at both cabins
        for k, pts in enumerate(strands):
            d = 2 * math.pi * LINK_TURNS * f + t * LINK_SPIN + k * math.pi
            pts.append(r.proj(z, a, reach * math.cos(d), CENTRE_UP + reach * math.sin(d), True))
    for pts in strands:
        if all(pts):
            line = [p[:2] for p in pts]
            w = max(1, int(pts[0][2] * 0.09))
            pygame.draw.lines(scr, LINK_HAZE, False, line, w * 3)
            pygame.draw.lines(scr, LINK, False, line, w)
    f = (t * PULSE_SPEED + i * 0.37) % 1.0                    # the pulse, from far cabin to near
    c = r.proj(z1 + (z0 - z1) * f, a1 + (a0 - a1) * f, 0.0, CENTRE_UP, True)
    if c:
        glow = _glow(c[2] * 0.45)
        gw = glow.get_width() // 2
        scr.blit(glow, (int(c[0]) - gw, int(c[1]) - gw), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(scr, LAMP, c[:2], max(1, c[2] * 0.08))


def _cable(r, scr, left):
    """The cable through the grips of the cabins left, sagging between them, reaching past
    the end ones."""
    keys = sorted(left)
    if not keys:
        return
    (z0, a0), (z1, a1) = left[keys[0]], left[keys[-1]]
    stops = [(z0 - CABLE_OUT, a0)] + [left[k] for k in keys] + [(z1 + CABLE_OUT, a1)]
    pts = []
    for (za, aa), (zb, ab) in zip(stops, stops[1:]):
        for j in range(6):
            f = j / 6
            sag = CABLE_SAG * math.sin(math.pi * f)
            pts.append(r.proj(za + (zb - za) * f, aa + (ab - aa) * f, 0.0, CENTRE_UP + CABLE_UP - sag, True))
    pts.append(r.proj(stops[-1][0], stops[-1][1], 0.0, CENTRE_UP + CABLE_UP, True))
    pts = [p for p in pts if p]
    if len(pts) > 1:
        pygame.draw.lines(scr, METAL, False, [p[:2] for p in pts], max(1, int(pts[-1][2] * 0.08)))


def draw(r, o):
    """The cable, then the cabins hanging from it, far to near, each after the tether to the
    one beyond it."""
    scr, t = r.screen, r.game.t
    left = {i: (z, a) for i, z, a in pods(o, r.game)}
    _cable(r, scr, left)
    for i in sorted(left, reverse=True):
        if i + 1 in left:
            _tether(r, scr, left[i], left[i + 1], t, i)
        _cabin(r, scr, left[i][0], left[i][1], i, t)
