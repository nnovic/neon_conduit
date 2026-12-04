"""The wisp: the basic drone. Flying forward slower than the sled, so it is met from the
front, swaying from side to side on the wall. One shot downs it."""
import math

import pygame

from ..geometry import disc

ARMOURED = False                # shots down it
UNLOCK = (0, 1.0)               # from the start, and the most common
COL = (255, 120, 30)            # its orange diamond...
CORE = (255, 240, 200)          # ...and pale eye
SHADOW = disc(1.0)              # its shadow: as wide as it is


def setup(o, rng):
    o.update(a0=rng.uniform(-0.9, 0.9), amp=rng.uniform(0.2, 0.7),
             w=rng.uniform(1.0, 2.5), ph=rng.uniform(0, 2 * math.pi))


def move(o, game, dt, pz):
    return False                # the moves all drones share


def harmless(o):
    return False


def hit(o):
    return True                 # one shot


def draw(r, o):
    p = r.proj(o["z"], o["a"], 0.0, 1.5, True)
    if p:
        s = max(2, p[2] * 1.0)
        x, y = p[0], p[1]
        pygame.draw.polygon(r.screen, COL, ((x - s, y), (x, y - s * 0.6), (x + s, y), (x, y + s * 0.6)))
        pygame.draw.circle(r.screen, CORE, (x, y), max(1, s * 0.3))
