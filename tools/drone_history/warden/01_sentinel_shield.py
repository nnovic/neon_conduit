"""The warden: can't be shot down, shots glance off it in a spark. It patrols a strip of
wall, swaying slowly from side to side as it creeps forward: steer round it. A boosting sled
goes through it unharmed; otherwise, crashing into it costs speed like any drone. Either
way it stays, harmless once met, until it is left behind.

It looks like a sentinel's shield: a thick hexagonal slab of dark armour standing across
the track, its white rim pulsing, an inset plate on its face and a single cyan eye in the
middle that slides across to watch the sled. A shot sends a hexagonal ripple of light over
the plate (the game sets o["struck"] to the moment it glanced off). Once met it is dead:
the eye shuts and the rim goes dull grey, so it is plain it can do no more harm."""
import math

import pygame

from ..config import SEG
from ..geometry import lat_pos, PERIMETER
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
SLAB = 0.3                      # half its thickness, front face to back (world units)
MIDDLE = 1.5                    # how high its middle stands above the surface (world units)
FILL = (18, 20, 38)             # its dark armour, the face...
SIDE = (40, 44, 70)             # ...the slab's edges, catching a little more light...
PLATE = (30, 34, 58)            # ...and the plate inset in its face
PLATE_SIZE = 0.68               # the plate's size, as a share of the face's
RIM = (235, 240, 255)           # its white rim...
RIM_DIM = (110, 120, 160)       # ...dimming to this and back as it pulses...
PULSE = 3.0                     # ...this many radians a second
DEAD = (70, 72, 84)             # its rim once met: dull grey, no pulse
EYE = (60, 230, 255)            # its eye: a cyan lens...
EYE_GLOW = (20, 70, 100)        # ...in a dim halo...
EYE_R = 0.32                    # ...this big (radius, world units)...
EYE_TRAVEL = 0.75               # ...sliding at most this far either side of the middle...
EYE_SPAN = 6.0                  # ...all the way once the sled is this far to that side...
EYE_EASE = 4.0                  # ...following it this quickly (per second)
SHUT_TIME = 0.25                # the eye closing once it is met (seconds)
RIPPLE = (190, 250, 255)        # a shot's ripple: a hexagon of light...
RIPPLE_TIME = 0.4               # ...spreading from the middle to the rim in this many seconds
HEX = ((-1, 0), (-0.55, 1), (0.55, 1), (1, 0), (0.55, -1), (-0.55, -1))   # its outline, unit


def setup(o, rng):
    o.update(a0=rng.uniform(-1.0, 1.0), amp=rng.uniform(0.4, 0.9), w=rng.uniform(0.5, 0.9),
             ph=rng.uniform(0, 2 * math.pi), v=SPEED)


def move(o, game, dt, pz):
    """Its eye follows the sled; once met, it shuts. The rest: the moves all drones share."""
    if o.get("met"):
        o.setdefault("shut", game.t)
    else:
        flat = game.track.open[int(o["z"] // SEG)]
        d = lat_pos(game.theta, flat) - lat_pos(o["a"], flat)
        if not flat:
            d = math.remainder(d, PERIMETER)
        aim = max(-1.0, min(1.0, d / EYE_SPAN))
        eye = o.get("eye", 0.0)
        o["eye"] = eye + (aim - eye) * min(1.0, EYE_EASE * dt)
    return False


def harmless(o):
    return o.get("met", False)


def hit(o):
    o["met"] = True             # crashed into or boosted through: not to be met twice
    return False


def _area(pts):
    """Twice the signed area of a screen polygon: its sign says which way round it goes."""
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))


def draw(r, o):
    """A thick hexagonal slab lying along the wall it patrols, flat sides parallel to the
    wall: its edges, its face with the plate and the rim, the eye, and any shot's ripple."""
    z, a = o["z"], o["a"]
    p = r.proj(z - SLAB, a, 0.0, MIDDLE, True)
    if not p:
        return
    face, back = [], []
    for dz, out in ((-SLAB, face), (SLAB, back)):
        for lat, up in HEX:
            q = r.proj(z + dz, a, lat * HALF_W, MIDDLE + up * HALF_H, True)
            if not q:
                return
            out.append(q[:2])
    k = p[2]
    t = r.game.t
    met = o.get("met", False)
    rim = DEAD if met else mix(RIM_DIM, RIM, 0.5 + 0.5 * math.sin(t * PULSE + o["ph"]))
    edge = mix(SIDE, rim, 0.25)
    # The slab's edges: only those turned towards the camera (they go round the other way
    # from the face on screen); the face then covers the rest.
    turn = _area(face)
    for i in range(6):
        j = (i + 1) % 6
        quad = [face[i], face[j], back[j], back[i]]
        if _area(quad) * turn < 0:
            pygame.draw.polygon(r.screen, SIDE, quad)
            pygame.draw.polygon(r.screen, edge, quad, 1)
    pygame.draw.polygon(r.screen, FILL, face)
    # The plate, inset in the face, its corners bevelled out to the rim's.
    plate = [r.proj(z - SLAB, a, lat * HALF_W * PLATE_SIZE, MIDDLE + up * HALF_H * PLATE_SIZE,
                    True) for lat, up in HEX]
    if all(plate):
        plate = [q[:2] for q in plate]
        pygame.draw.polygon(r.screen, PLATE, plate)
        bevel = mix(PLATE, rim, 0.35)
        line = max(1, int(k * 0.08))
        for q0, q1 in zip(plate, face):
            pygame.draw.line(r.screen, bevel, q0, q1, line)
        pygame.draw.polygon(r.screen, bevel, plate, line)
        # A shot's ripple: a hexagon of light spreading from the middle out to the rim.
        u = (t - o["struck"]) / RIPPLE_TIME if "struck" in o else 1.0
        if 0.0 <= u < 1.0:
            ring = [r.proj(z - SLAB, a, lat * HALF_W * (0.15 + 0.85 * u),
                           MIDDLE + up * HALF_H * (0.15 + 0.85 * u), True) for lat, up in HEX]
            if all(ring):
                pygame.draw.polygon(r.screen, mix(RIPPLE, PLATE, u), [q[:2] for q in ring],
                                    max(1, int(k * 0.3 * (1.0 - u))))
    pygame.draw.polygon(r.screen, rim, face, max(2, int(k * 0.25)))
    _eye(r, o, z - SLAB, a, k, met, t)


def _eye(r, o, z, a, k, met, t):
    """The eye: a cyan lens in a dim halo, slid towards the sled; shutting to a slit, then
    a dark line, once it is met."""
    c = r.proj(z, a, o.get("eye", 0.0) * EYE_TRAVEL, MIDDLE, True)
    if not c:
        return
    rad = EYE_R * k
    if rad < 1.0:
        return
    open_ = 1.0 - min(1.0, (t - o.get("shut", t)) / SHUT_TIME) if met else 1.0
    x, y = c[0], c[1]
    if open_ <= 0.0:
        pygame.draw.line(r.screen, DEAD, (x - rad, y), (x + rad, y), max(1, int(k * 0.08)))
        return
    halo = rad * 1.6
    pygame.draw.ellipse(r.screen, EYE_GLOW, (x - halo, y - halo * open_, 2 * halo, 2 * halo * open_ + 1))
    pygame.draw.ellipse(r.screen, EYE, (x - rad, y - rad * open_, 2 * rad, 2 * rad * open_ + 1))
    dot = rad * 0.4
    pygame.draw.ellipse(r.screen, (235, 255, 255),
                        (x - dot, y - dot * open_, 2 * dot, 2 * dot * open_ + 1))
