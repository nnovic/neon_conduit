"""The mine: dropped by a hauler (drones/hauler.py), or set on a level's track. It falls to
the surface and lies there: one shot downs it, crashing into it costs speed like any drone.
The random track doesn't place mines of its own."""
import math

import pygame

from ..geometry import disc

ARMOURED = False                # shots down it
UNLOCK = None                   # only haulers drop them
REST = 1.0                      # its middle's height above the surface, once landed (world units)
FALL = 14.0                     # how fast it falls there (world units a second)
COL = (230, 30, 40)             # its red ball...
SPIKE = (255, 170, 150)         # ...its spikes...
CORE = (255, 230, 120)          # ...and its blinking light
SPIKES = 6
SPIN = 2.0                      # radians a second its spikes turn
SHADOW = disc(0.8)              # its shadow: its ball's


def setup(o, rng):
    o.update(v=0.0, h=REST)


def height(o):
    return o["h"]


def move(o, game, dt, pz):
    o["h"] = max(REST, o["h"] - FALL * dt)
    return False                # otherwise it lies still (speed 0, no sway)


def harmless(o):
    return False


def hit(o):
    return True


def draw(r, o):
    p = r.proj(o["z"], o["a"], 0.0, o["h"], True)
    if not p:
        return
    x, y, k = p
    s = max(2, k * 0.7)
    spin = r.game.t * SPIN
    for j in range(SPIKES):
        c = spin + j * 2 * math.pi / SPIKES
        pygame.draw.line(r.screen, SPIKE, (x, y), (x + math.cos(c) * s * 1.6, y + math.sin(c) * s * 1.6),
                         max(1, int(s * 0.25)))
    pygame.draw.circle(r.screen, COL, (x, y), s)
    if int(r.game.t * 4 + o["z"]) % 2:
        pygame.draw.circle(r.screen, CORE, (x, y), max(1, s * 0.35))
