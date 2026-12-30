"""The hauler: a wide wing flying high, in a straight line, out of reach of level shots:
aim up (the Down key) to hit it, one shot. It comes from the front, on one line of the track
it never leaves, whatever the sled does; once near, it keeps just ahead of the sled, closing
in slowly, and drops one mine, close to the sled (drones/mine.py): it falls straight down,
staying right below the hauler until it lands. It flies too high to crash into."""
import math

import pygame

from ..palette import mix

ARMOURED = False                # shots down it...
FLYING = True                   # ...if aimed up: straight ones can't touch it
UNLOCK = (4, 0.3)               # from gate 4
HIGH = 6.5                      # how high it flies above the surface (world units; the tube's
                                # middle is at 10): a level shot passes 5.5 under it, out of its
                                # reach; a shot aimed fully up meets it from about 7 to 34 ahead
HALF_W = 2.6                    # its half-width (world units): a wide wing...
NOSE, TAIL = 4.5, 2.0           # ...reaching this far ahead of its middle and behind
FAR_SPEED = 0.3                 # until it is HOLD ahead: flying forward at this share of top speed
HOLD = 78.0                     # then it flies on just ahead of the sled...
CLOSE = 15.0                    # ...closing in on it this slowly (world units a second), whatever
                                # the sled's speed: boosting or slowed down, it sees the hauler
                                # come at the same slow pace...
EASE = 2.0                      # ...easing from its first approach to that (share of the gap per second)
LINE = 0.5                      # ...on a line drawn at most this far either side of the middle of
                                # the floor (radians: its whole wing over a road)...
DROP_AT = 68.0                  # ...and dropping its one mine once it is this close (world
                                # units ahead of the sled): it lands some 0.4 s later, about 50
                                # ahead, and slides to a stop there
COL = (255, 210, 40)            # its yellow wing...
DARK = (120, 80, 10)            # ...its dark spine...
BAY = (255, 60, 40)             # ...and the bay light, flashing as a mine drops


def setup(o, rng):
    o.update(a0=rng.uniform(-LINE, LINE), phase="far", flash=0.0, mine=True)
    o["a"] = o["a0"]


def height(o):
    return HIGH


def move(o, game, dt, pz):
    from . import new                           # (drones/__init__.py imports this module)
    dz = o["z"] - pz
    if o["phase"] == "far":
        vel = FAR_SPEED * game.max_speed if dz < 320 else 0.0
        o["closing"] = game.speed - vel         # how fast the sled is catching up with it
        if dz < HOLD:
            o["phase"] = "hold"
    else:
        o["closing"] += (CLOSE - o["closing"]) * min(1.0, EASE * dt)
        vel = max(0.0, game.speed - o["closing"])
        if dz < -5:                             # passed under: left behind
            vel = FAR_SPEED * game.max_speed
        if o["mine"] and 0 < dz < DROP_AT:
            o["mine"] = False
            o["flash"] = 0.25
            o["falling"] = new("mine", o["z"] + vel * dt, None, a0=o["a"], a=o["a"], h=HIGH)
            game.spawned.append(o["falling"])
    o["flash"] = max(0.0, o["flash"] - dt)
    o["z"] += vel * dt
    o["a"] = o["a0"]                            # a straight line
    if "falling" in o:
        o["falling"]["carry"] = vel             # its mine goes along with it until it lands
    return True


def harmless(o):
    return False


def hit(o):
    return True                 # one shot


# Its silhouette, facing the sled: (along the wall, up), in half-widths. Wide wings, swept
# up, and a belly hanging under the middle, where the mines drop from.
SHAPE = ((-1.0, 0.15), (-0.55, 0.45), (-0.15, 0.3), (0.0, 0.42), (0.15, 0.3), (0.55, 0.45),
         (1.0, 0.15), (0.6, -0.12), (0.25, -0.08), (0.12, -0.5), (-0.12, -0.5), (-0.25, -0.08),
         (-0.6, -0.12))
# Its shadow on the surface below: a delta, nose ahead (along the track, across the wall).
SHADOW = ((NOSE, 0.0), (-TAIL, HALF_W), (-TAIL * 0.4, 0.0), (-TAIL, -HALF_W))


def draw(r, o):
    z, a = o["z"], o["a"]
    body = [r.proj(z, a, lat * HALF_W, HIGH + up * HALF_W, True) for lat, up in SHAPE]
    if not all(body):
        return
    pts = [p[:2] for p in body]
    k = body[0][2]
    pygame.draw.polygon(r.screen, COL, pts)
    pygame.draw.polygon(r.screen, DARK, pts, max(1, int(k * 0.15)))
    p = r.proj(z, a, 0.0, HIGH - 0.32 * HALF_W, True)
    if p:
        bay = mix(DARK, BAY, min(1.0, o["flash"] / 0.25) if o["flash"] else 0.5 + 0.5 * math.sin(r.game.t * 6))
        pygame.draw.circle(r.screen, bay, p[:2], max(1, p[2] * 0.4))
