"""The mine: dropped by a hauler (drones/hauler.py), or set on a level's track. It falls
straight down below the hauler, going along at its speed, then slides to a stop: one shot downs it, crashing into it costs speed like any drone.
An aggressive hauler's is red, and thrown: it flies straight at where the sled is as it leaves
the hauler (it doesn't steer after it: swerve out of its way).
The random track doesn't place mines of its own."""
import math

import pygame

from ..geometry import disc, wrap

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
MAD_COL = (225, 25, 30)         # a thrown one's red ball...
MAD_RIM = (255, 150, 120)       # ...its edge...
MAD_SPIKE = (255, 190, 170)     # ...its spikes...
MAD_CORE = (255, 235, 130)      # ...and its light, yellow
THROW_TIME = 0.78               # a thrown one reaches the sled in this many seconds, whatever
                                # the sled's speed
SPIKES = 6
SPIN = 2.0                      # radians a second its spikes turn
SHADOW = disc(BALL)             # its shadow: its ball's


def setup(o, rng):
    o.update(v=0.0, h=REST)


def throw(o, game, gap):
    """Throw mine o, just let go gap world units ahead of the sled, at where the sled is now."""
    o["aggressive"] = True
    o["throw"] = {"t": 0.0, "a": o["a"], "turn": wrap(game.theta - o["a"]), "h": o["h"],
                  "closing": gap / THROW_TIME}


def height(o):
    return o["h"]


def move(o, game, dt, pz):
    """Falling, it goes as fast forward as its hauler (`carry`: else, seen from the sled, it
    would fly back at it). Landed, it slides on, braking smoothly to a stop over SLIDE_TIME: seen
    from the sled, it starts coming slowly, then faster. Then it lies still, as one a level sets."""
    fly = o.get("throw")
    if fly and fly["t"] < THROW_TIME:
        # Thrown: straight, on screen, from its hauler to the sled's line, at a steady pace.
        fly["t"] += dt
        k = min(1.0, fly["t"] / THROW_TIME)
        o["a"] = o["a0"] = wrap(fly["a"] + fly["turn"] * k)
        o["h"] = fly["h"] + (REST - fly["h"]) * k
        o["z"] += (game.speed - fly["closing"]) * dt
        return True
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
        look(r, p, o.setdefault("blink", o["z"]), o.get("aggressive", False))


def look(r, p, blink=0.0, mad=False):
    """The mine at screen point p (x, y, scale), its light blinking from phase blink: on the
    track, or still hanging under its hauler. mad: an aggressive hauler's, red."""
    ball, rim, spike, light = (MAD_COL, MAD_RIM, MAD_SPIKE, MAD_CORE) if mad else (COL, RIM, SPIKE, CORE)
    x, y, k = p
    s = max(2, k * BALL)
    far = s * PINS / BALL
    spin = r.game.t * SPIN
    for j in range(SPIKES):
        c = spin + j * 2 * math.pi / SPIKES
        pygame.draw.line(r.screen, spike, (x, y), (x + math.cos(c) * far, y + math.sin(c) * far),
                         max(1, int(s * 0.22)))
    pygame.draw.circle(r.screen, rim, (x, y), s)
    pygame.draw.circle(r.screen, ball, (x, y), s - max(1, s * 0.08))
    lit = int(r.game.t * 4 + blink) % 2
    pygame.draw.circle(r.screen, light if lit else CORE_DIM, (x, y), max(1, s * 0.35))
