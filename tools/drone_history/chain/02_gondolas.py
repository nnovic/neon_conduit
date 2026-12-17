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
# Its look: each pod a gondola lift cabin, magenta, its windows lit warm inside and a
# headlamp facing the sled, hanging from a grip on one cable running through the chain, and
# swinging a little on it. Sizes in world units; "along" the track (+ ahead), "across" it,
# "up" off the surface, from the cabin's middle.
CENTRE_UP = 1.5                 # a cabin's middle above the surface
# Its shape: three levels, each (half-length along, half-width across, height from middle):
# its narrower floor, its widest at the windows' top, the top of its roof.
CABIN = ((0.6, 0.5, -0.8), (0.75, 0.65, 0.3), (0.45, 0.4, 0.75))
WINDOWS = (0.12, 0.88, 0.45, 0.95)  # the windows on each side: from-to across the side, and
                                # from-to up it (shares of the body, floor to roof)
CABLE_UP = 1.35                 # the cable this far above a cabin's middle...
CABLE_OUT = 2.0                 # ...reaching this far beyond the end cabins...
CABLE_SAG = 0.25                # ...sagging this much between two
SWING = math.radians(7)         # cabins swing on their hangers up to this, side to side...
SWING_RATE = 1.8                # ...this fast (radians a second), each a little behind the last
COL = (255, 60, 200)            # its magenta paint: the side facing the sled...
SIDE = (200, 35, 150)           # ...its sides...
BACK = (130, 20, 100)           # ...its far end and floor...
ROOF = (255, 130, 220)          # ...its roof, lit from above
TRIM = (255, 190, 240)          # the light lines along its edges
GLASS = (255, 205, 140)         # its windows, lit warm inside...
GLASS_DIM = (150, 90, 80)       # ...dimmer on the far side
METAL = (170, 175, 205)         # the hanger, grip and cable, bright steel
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
    """The cabin's 12 corners (along, across, up): level by level, then far / near end
    (along > 0 first is the far end), then left / right."""
    return [(sa * l, sc * w, h) for l, w, h in CABIN for sa in (-1, 1) for sc in (-1, 1)]


# Its faces, corner numbers going round (as _corners numbers them), with their paint and
# whether they have windows: the body's four sides and floor, the roof's four slopes.
_FACES = []
for _lv, _roof in ((0, False), (1, True)):
    _b, _t = _lv * 4, _lv * 4 + 4
    _FACES += [((_b + 0, _b + 1, _t + 1, _t + 0), ROOF if _roof else COL, not _roof),      # near end
               ((_b + 2, _b + 3, _t + 3, _t + 2), ROOF if _roof else BACK, not _roof),     # far end
               ((_b + 0, _b + 2, _t + 2, _t + 0), ROOF if _roof else SIDE, not _roof),     # left
               ((_b + 1, _b + 3, _t + 3, _t + 1), ROOF if _roof else SIDE, not _roof)]     # right
_FACES += [((0, 1, 3, 2), BACK, False), ((8, 9, 11, 10), ROOF, False)]                    # floor, roof top


def _cabin(r, scr, z, a, i, t):
    """One cabin and its hanger, swinging from its grip on the cable."""
    mid = r.proj(z, a, 0.0, CENTRE_UP, True)
    if not mid:
        return
    size = mid[2] * CABIN[1][1]                 # its half-width on screen, in pixels
    if size < DETAIL:
        s = max(2, size)
        pygame.draw.rect(scr, COL, (mid[0] - s, mid[1] - s, 2 * s, 2 * s))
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
    # The hanger, from the roof to the grip, behind the cabin.
    top, grip = pt(0.0, 0.0, CABIN[2][2]), pt(0.0, 0.0, CABLE_UP)
    if top and grip:
        pygame.draw.line(scr, METAL, top[:2], grip[:2], max(2, int(mid[2] * 0.12)))
        g = max(2, mid[2] * 0.1)
        pygame.draw.rect(scr, METAL, (grip[0] - g * 1.5, grip[1] - g, g * 3, g * 2), border_radius=int(g * 0.5))
    # Its faces, farthest first (a convex shape: those nearer the camera end on top).
    order = sorted(_FACES, key=lambda f: sum(corners[k][2] for k in f[0]))
    trim = max(1, int(mid[2] * 0.04))
    for idx, col, windows in order:
        q = [corners[k][:2] for k in idx]
        far = col == BACK
        pygame.draw.polygon(scr, col, q)
        pygame.draw.polygon(scr, TRIM if not far else SIDE, q, trim)
        if windows:
            u0, u1, v0, v1 = WINDOWS
            c = [local[k] for k in idx]         # bottom-left, bottom-right, top-right, top-left

            def at(u, v):
                lo = [c[0][j] + (c[1][j] - c[0][j]) * u for j in range(3)]
                hi = [c[3][j] + (c[2][j] - c[3][j]) * u for j in range(3)]
                return pt(*[lo[j] + (hi[j] - lo[j]) * v for j in range(3)])

            w = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
            if all(w):
                pygame.draw.polygon(scr, GLASS_DIM if far else GLASS, [p[:2] for p in w])
                lo, hi = at((u0 + u1) / 2, v0), at((u0 + u1) / 2, v1)  # the frame down its middle
                if lo and hi:
                    pygame.draw.line(scr, col, lo[:2], hi[:2], max(1, trim * 2))
                pygame.draw.line(scr, (255, 245, 225), w[3][:2], w[2][:2], max(1, trim))
    # Its headlamp, under the window facing the sled, throbbing in its glow.
    lamp = pt(-CABIN[0][0] * 1.08, 0.0, -0.45)
    if lamp:
        beat = 0.5 + 0.5 * math.sin(t * LAMP_PULSE + i)
        glow = _glow(mid[2] * (0.5 + 0.2 * beat))
        gw = glow.get_width() // 2
        scr.blit(glow, (int(lamp[0]) - gw, int(lamp[1]) - gw), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(scr, LAMP, lamp[:2], max(1, mid[2] * 0.1))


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
    """The cable, then the cabins hanging from it, far to near."""
    scr, t = r.screen, r.game.t
    left = {i: (z, a) for i, z, a in pods(o, r.game)}
    _cable(r, scr, left)
    for i in sorted(left, reverse=True):
        _cabin(r, scr, left[i][0], left[i][1], i, t)
