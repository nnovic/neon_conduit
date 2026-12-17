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
SHADOW = disc(0.85)             # each pod's shadow: as wide as it is
COL = (255, 60, 200)            # the pods' magenta...
CORE = (255, 220, 250)          # ...their bright middle...
LINK = (255, 150, 235)          # ...and the links between them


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


def draw(r, o):
    """Magenta pods, far to near, with glowing links between neighbours still there."""
    scr = r.screen
    pts = {i: r.proj(z, a, 0.0, 1.5, True) for i, z, a in pods(o, r.game)}
    for i in sorted(pts, reverse=True):
        p, q = pts[i], pts.get(i + 1)
        if p and q:
            pygame.draw.line(scr, mix(LINK, CORE, 0.5 + 0.5 * math.sin(r.game.t * 8 - i)),
                             p[:2], q[:2], max(1, int(p[2] * 0.25)))
    for i in sorted(pts, reverse=True):
        p = pts[i]
        if p:
            s = max(2, p[2] * 0.85)
            pygame.draw.circle(scr, COL, p[:2], s)
            pygame.draw.circle(scr, CORE, p[:2], max(1, s * 0.4))
