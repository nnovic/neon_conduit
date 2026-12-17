"""The chain: three linked pods in a line along the track, flying straight forward on one
line of the wall (slower than the sled, so it is met from the front). Each shot pops the
nearest pod: it takes three to down it all. A pod popped by crashing into it costs speed, like any
drone; a boosting sled rams through them."""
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
# Its look: each pod a glossy magenta orb, a ring round its middle (as a planet's) turning
# with lights on it, and a glowing core facing the sled; the pods tied by twisted tethers of
# light, bright pulses running along them. Sizes in world units.
POD_R = 0.85                    # a pod's radius (as its shadow)
CENTRE_UP = 1.5                 # its middle above the surface
COL = (255, 60, 200)            # the pods' magenta: lit...
DARK = (90, 10, 70)             # ...in shade, round its edge...
SHINE = (255, 225, 250)         # ...and its glint, up on one side
RING = (60, 20, 70)             # the ring round its middle, dark metal...
RING_EDGE = (255, 120, 220)     # ...its lit edge...
RING_R = 1.3                    # ...this wide (radius)...
RING_TILT = math.radians(20)    # ...tilted from level this much, rolled to one side...
RING_SPIN = 1.6                 # ...turning this fast (radians a second)...
RING_LIGHTS = 4                 # ...with this many lights round it...
RING_LIGHT = (255, 240, 120)    # ...this colour
RING_STEPS = 16                 # points round the ring (fewer far off)
CORE = (255, 235, 250)          # the core facing the sled: its white-hot middle...
CORE_GLOW = (200, 40, 160)      # ...in a glow added to what is behind
CORE_PULSE = 5.0                # it throbs this fast (radians a second)
LINK = (255, 150, 235)          # the tethers between pods...
LINK_HAZE = (150, 30, 120)      # ...each strand in a haze...
LINK_TWIST = 0.35               # ...their two strands this far from the line between pods...
LINK_TURNS = 1.5                # ...twisting round each other this many times between two...
LINK_STEPS = 12                 # ...drawn in this many pieces...
PULSE_SPEED = 0.7               # ...a bright pulse running along each this many times a second
DETAIL = 5                      # a pod smaller than this many pixels' radius: a plain dot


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


_orbs = {}                      # shaded orb pictures by radius in pixels, made once each
_glows = {}                     # core glows, the same


def _orb(rad):
    """A glossy magenta ball rad pixels in radius: dark at its edge, lit towards its upper
    left, a glint there; made once for each radius and kept."""
    rad = max(2, int(rad))
    pic = _orbs.get(rad)
    if pic is None:
        pic = pygame.Surface((2 * rad, 2 * rad), pygame.SRCALPHA)
        for k in range(rad, 0, -1):             # discs from the edge in, each lighter, moving up-left
            f = 1 - k / rad
            col = mix(DARK, COL, min(1.0, f * 2.2)) if f < 0.45 else mix(COL, SHINE, (f - 0.45) / 0.55 * 0.7)
            off = rad * 0.32 * f
            pygame.draw.circle(pic, col, (rad - off, rad - off), k)
        pygame.draw.circle(pic, SHINE, (rad * 0.62, rad * 0.58), max(1, rad * 0.13))
        _orbs[rad] = pic
    return pic


def _glow(rad):
    """A round glow fading to nothing at rad pixels, to add to the screen; kept."""
    rad = max(2, int(rad))
    pic = _glows.get(rad)
    if pic is None:
        pic = pygame.Surface((2 * rad, 2 * rad))
        for k in range(rad, 0, -1):
            f = 2.0 * (1 - k / rad) ** 1.5
            pygame.draw.circle(pic, [min(255, int(c * f)) for c in CORE_GLOW], (rad, rad), k)
        _glows[rad] = pic
    return pic


def _ring(r, z, a, turn, steps):
    """The points round a pod's ring (None for any off screen), and their depth (> 0: the
    far side, behind the orb): tilted RING_TILT, turned by turn."""
    ct, st = math.cos(RING_TILT), math.sin(RING_TILT)
    out = []
    for k in range(steps):
        d = turn + 2 * math.pi * k / steps
        along, across = RING_R * math.cos(d), RING_R * math.sin(d)
        out.append((r.proj(z + along, a, across, CENTRE_UP + across * st, True), along))
    return out


def _tether(r, scr, p, q, t, i):
    """The tether between pods p and q ((z, a) each): two strands of light twisting round
    the line between them, and a bright pulse running along it."""
    (z0, a0), (z1, a1) = p, q
    strands = ([], [])
    for j in range(LINK_STEPS + 1):
        f = j / LINK_STEPS
        z, a = z0 + (z1 - z0) * f, a0 + (a1 - a0) * f
        reach = LINK_TWIST * math.sin(math.pi * f)          # tied in at both pods
        for s, pts in enumerate(strands):
            d = 2 * math.pi * LINK_TURNS * f + t * 3.0 + s * math.pi
            pts.append(r.proj(z, a, reach * math.cos(d), CENTRE_UP + reach * math.sin(d), True))
    for pts in strands:
        if all(pts):
            line = [x[:2] for x in pts]
            w = max(1, int(pts[0][2] * 0.09))
            pygame.draw.lines(scr, LINK_HAZE, False, line, w * 3)
            pygame.draw.lines(scr, LINK, False, line, w)
    f = (t * PULSE_SPEED + i * 0.37) % 1.0                    # the pulse, from far pod to near
    c = r.proj(z1 + (z0 - z1) * f, a1 + (a0 - a1) * f, 0.0, CENTRE_UP, True)
    if c:
        glow = _glow(c[2] * 0.45)
        w = glow.get_width() // 2
        scr.blit(glow, (int(c[0]) - w, int(c[1]) - w), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(scr, CORE, c[:2], max(1, c[2] * 0.08))


def _pod(r, scr, z, a, i, t):
    """One pod: the ring's far side, the orb, the ring's near side and its lights, the core."""
    mid = r.proj(z, a, 0.0, CENTRE_UP, True)
    if not mid:
        return
    rad = mid[2] * POD_R
    if rad < DETAIL:
        pygame.draw.circle(scr, COL, mid[:2], max(2, rad))
        return
    ring = _ring(r, z, a, t * RING_SPIN + i * 1.1, RING_STEPS if rad > 12 else 10)
    width = max(2, int(mid[2] * 0.14))
    n = len(ring)

    def arcs(far):
        for k in range(n):
            (p, dp), (q, dq) = ring[k], ring[(k + 1) % n]
            if p and q and ((dp + dq) > 0) == far:
                pygame.draw.line(scr, RING, p[:2], q[:2], width)
                pygame.draw.line(scr, RING_EDGE if not far else mix(RING, RING_EDGE, 0.5), p[:2], q[:2],
                                 max(1, width // 3))

    arcs(True)                                  # behind the orb
    orb = _orb(rad)
    scr.blit(orb, (int(mid[0] - rad), int(mid[1] - rad)))
    arcs(False)                                 # in front of it
    for k in range(RING_LIGHTS):                # its lights, on the near side only
        p, dp = ring[k * n // RING_LIGHTS]
        if p and dp <= 0:
            pygame.draw.circle(scr, RING_LIGHT, p[:2], max(1, mid[2] * 0.09))
    # The core, on the side facing the sled, throbbing in its glow.
    c = r.proj(z - POD_R * 0.9, a, 0.0, CENTRE_UP, True)
    if c:
        beat = 0.5 + 0.5 * math.sin(t * CORE_PULSE + i)
        glow = _glow(rad * (0.8 + 0.3 * beat))
        w = glow.get_width() // 2
        scr.blit(glow, (int(c[0]) - w, int(c[1]) - w), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(scr, CORE, c[:2], max(1, rad * (0.2 + 0.06 * beat)))


def draw(r, o):
    """The pods and their tethers, far to near: each pod, then the tether to the next nearer."""
    scr, t = r.screen, r.game.t
    left = {i: (z, a) for i, z, a in pods(o, r.game)}
    for i in sorted(left, reverse=True):
        z, a = left[i]
        if i + 1 in left:
            _tether(r, scr, (z, a), left[i + 1], t, i)
        _pod(r, scr, z, a, i, t)
