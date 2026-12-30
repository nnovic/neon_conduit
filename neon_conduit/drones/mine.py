"""The mine: dropped by a hauler (drones/hauler.py), or set on a level's track. It falls
straight down below the hauler, going along at its speed, then slides to a stop: one shot downs it, crashing into it costs speed like any drone.
The random track doesn't place mines of its own."""
import math

import pygame

from ..geometry import disc

ARMOURED = False                # shots down it
UNLOCK = None                   # only haulers drop them
REST = 1.0                      # its middle's height above the surface, once landed (world units)
FALL = 14.0                     # how fast it falls there (world units a second)
SLIDE_TIME = 0.7                # once down, it slides on, braking to a stop in this many seconds
BALL = 0.92                     # its ball's radius (world units)...
PINS = 1.12                     # ...and how far out its spikes reach, from its middle
COL = (12, 12, 16)              # its black ball...
RIM = (105, 108, 124)           # ...lit round its edge, to stand out from a dark road...
SPIKE = (150, 153, 168)         # ...its steel spikes...
CORE = (255, 50, 35)            # ...and its red light, blinking...
CORE_DIM = (110, 18, 16)        # ...down to this
SPIKES = 6
SPIN = 2.0                      # radians a second its spikes turn
SHADOW = disc(BALL)             # its shadow: its ball's


def setup(o, rng):
    o.update(v=0.0, h=REST)


def height(o):
    return o["h"]


def move(o, game, dt, pz):
    """Falling, it goes as fast forward as its hauler (`carry`: else, seen from the sled, it
    would fly back at it). Landed, it slides on, braking smoothly to a stop over SLIDE_TIME: seen
    from the sled, it starts coming slowly, then faster. Then it lies still, as one a level sets."""
    if o["h"] > REST:
        o["h"] = max(REST, o["h"] - FALL * dt)
        o["slide"], o["landed_v"] = 0.0, o.get("carry", 0.0)    # (its speed if this lands it)
        o["z"] += o["landed_v"] * dt
        return True
    if o.get("slide", 1.0) < 1.0:
        k = o["slide"] = min(1.0, o["slide"] + dt / SLIDE_TIME)
        o["z"] += o["landed_v"] * (1 - k * k * (3 - 2 * k)) * dt
        return True
    return False                # still (speed 0, no sway)


def harmless(o):
    return False


def hit(o):
    return True


def draw(r, o):
    p = r.proj(o["z"], o["a"], 0.0, o["h"], True)
    if p:
        look(r, p, o.setdefault("blink", o["z"]))


def look(r, p, blink=0.0):
    """The mine at screen point p (x, y, scale), its light blinking from phase blink: on the
    track, or still hanging under its hauler."""
    x, y, k = p
    s = max(2, k * BALL)
    far = s * PINS / BALL
    spin = r.game.t * SPIN
    for j in range(SPIKES):
        c = spin + j * 2 * math.pi / SPIKES
        pygame.draw.line(r.screen, SPIKE, (x, y), (x + math.cos(c) * far, y + math.sin(c) * far),
                         max(1, int(s * 0.22)))
    pygame.draw.circle(r.screen, RIM, (x, y), s)
    pygame.draw.circle(r.screen, COL, (x, y), s - max(1, s * 0.08))
    lit = int(r.game.t * 4 + blink) % 2
    pygame.draw.circle(r.screen, CORE if lit else CORE_DIM, (x, y), max(1, s * 0.35))
