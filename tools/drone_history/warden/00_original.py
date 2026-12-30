"""The warden: can't be shot down, shots glance off it in a spark. It patrols a strip of
wall, swaying slowly from side to side as it creeps forward: steer round it. A boosting sled
goes through it unharmed; otherwise, crashing into it costs speed like any drone. Either
way it stays, harmless once met, until it is left behind."""
import math

import pygame

from ..palette import mix

ARMOURED = True                 # shots glance off it
UNLOCK = (3, 0.3)               # from gate 3
SPEED = 0.25                    # creeping forward, as a fraction of top speed
HALF_W = 2.2                    # its half-width along the wall, in world units (a wisp's: 1)...
HALF_H = 1.2                    # ...and its half-height
DEPTH = 0.4                     # standing up across the track, it is thin: its shadow reaches this
                                # far ahead and behind its middle (world units)
SHADOW = ((0.0, -HALF_W), (DEPTH, -0.55 * HALF_W), (DEPTH, 0.55 * HALF_W), (0.0, HALF_W),
          (-DEPTH, 0.55 * HALF_W), (-DEPTH, -0.55 * HALF_W))
FILL = (18, 20, 38)             # its dark hexagon...
RIM = (235, 240, 255)           # ...its white rim...
RIM_DIM = (110, 120, 160)       # ...dimming to this and back as it pulses...
PULSE = 3.0                     # ...this many radians a second


def setup(o, rng):
    o.update(a0=rng.uniform(-1.0, 1.0), amp=rng.uniform(0.4, 0.9), w=rng.uniform(0.5, 0.9),
             ph=rng.uniform(0, 2 * math.pi), v=SPEED)


def move(o, game, dt, pz):
    return False                # the moves all drones share, slowly


def harmless(o):
    return o.get("met", False)


def hit(o):
    o["met"] = True             # crashed into or boosted through: not to be met twice
    return False


def draw(r, o):
    """A wide hexagon lying along the wall it patrols, flat sides parallel to the wall."""
    z, a = o["z"], o["a"]
    p = r.proj(z, a, 0.0, 1.5, True)
    if not p:
        return
    pts = [r.proj(z, a, lat * HALF_W, 1.5 + up * HALF_H, True)
           for lat, up in ((-1, 0), (-0.55, 1), (0.55, 1), (1, 0), (0.55, -1), (-0.55, -1))]
    if not all(pts):
        return
    hexa = [q[:2] for q in pts]
    k = p[2]
    pygame.draw.polygon(r.screen, FILL, hexa)
    rim = mix(RIM_DIM, RIM, 0.5 + 0.5 * math.sin(r.game.t * PULSE + o["ph"]))
    pygame.draw.polygon(r.screen, rim, hexa, max(2, int(k * 0.25)))
    bar = [r.proj(z, a, lat * HALF_W * 0.45, 1.5, True) for lat in (-1, 1)]
    if all(bar):
        pygame.draw.line(r.screen, rim, bar[0][:2], bar[1][:2], max(1, int(k * 0.2)))
