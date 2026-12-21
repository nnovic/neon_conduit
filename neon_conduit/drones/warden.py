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
DEPTH = 0.6                     # standing up across the track, it is thin: its shadow reaches this
                                # far ahead and behind its middle (world units)
SHADOW = ((0.0, -HALF_W), (DEPTH, -0.55 * HALF_W), (DEPTH, 0.55 * HALF_W), (0.0, HALF_W),
          (-DEPTH, 0.55 * HALF_W), (-DEPTH, -0.55 * HALF_W))
SLAB = 0.55                     # half its thickness, front face to back (world units)
MIDDLE = 1.5                    # how high its middle stands above the surface (world units)
FILL = (18, 20, 38)             # its dark armour, the face...
SIDE_LIT = (88, 96, 140)        # ...the slab's edges and the plate's bevels, lit from above
SIDE_DARK = (14, 15, 28)        # ...down to this, facing the ground
PLATE = (34, 38, 64)            # the plate standing out of its face...
PLATE_BASE = 0.86               # ...its foot this big, as a share of the face...
PLATE_SIZE = 0.6                # ...its top this big...
BOSS = 0.3                      # ...standing this far proud of the face (world units)
GLINT = (240, 255, 255)         # the light caught on the eye's dome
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


def _shade(up, base=None):
    """The colour of a surface of the armour whose outward slant is up (1: facing the sky,
    -1: the ground, 0: sideways), lit from above; mixed a little towards base if given."""
    c = mix(SIDE_DARK, SIDE_LIT, 0.5 + 0.5 * up)
    return mix(c, base, 0.3) if base else c


def _ring(r, z, a, size):
    """Its hexagon at depth z, that big (a share of the face), on screen; None if not all
    of it is in front of the camera."""
    pts = [r.proj(z, a, lat * HALF_W * size, MIDDLE + up * HALF_H * size, True) for lat, up in HEX]
    return [q[:2] for q in pts] if all(pts) else None


# Each side of the hexagon's outward slant (its middle's height over its length), for _shade.
SLANT = [(HEX[i][1] + HEX[(i + 1) % 6][1]) / 2 for i in range(6)]


def _sides(r, near, far, turn, edge, inward=False):
    """The four-sided faces between hexagons near and far, those turned towards the camera
    (on screen they go round the same way as the near one when they slope inwards, a
    plate's bevels; the other way for a slab's edges), lit from above."""
    for i in range(6):
        j = (i + 1) % 6
        quad = [near[i], near[j], far[j], far[i]]
        if (_area(quad) * turn > 0) == inward:
            pygame.draw.polygon(r.screen, _shade(SLANT[i]), quad)
            pygame.draw.polygon(r.screen, edge, quad, 1)


def draw(r, o):
    """A thick hexagonal slab lying along the wall it patrols, flat sides parallel to the
    wall: its edges, its face and rim, the plate standing out of it with its bevels, the
    eye on the plate, and any shot's ripple."""
    z, a = o["z"], o["a"]
    p = r.proj(z - SLAB, a, 0.0, MIDDLE, True)
    if not p:
        return
    face, back = _ring(r, z - SLAB, a, 1.0), _ring(r, z + SLAB, a, 1.0)
    foot, top = _ring(r, z - SLAB, a, PLATE_BASE), _ring(r, z - SLAB - BOSS, a, PLATE_SIZE)
    if not (face and back and foot and top):
        return
    k = p[2]
    t = r.game.t
    met = o.get("met", False)
    rim = DEAD if met else mix(RIM_DIM, RIM, 0.5 + 0.5 * math.sin(t * PULSE + o["ph"]))
    edge = mix(SIDE_DARK, rim, 0.3)
    turn = _area(face)
    _sides(r, face, back, turn, edge)                   # the slab's edges, then its face
    pygame.draw.polygon(r.screen, FILL, face)
    _sides(r, foot, top, turn, edge, inward=True)       # the plate's bevels, then its top
    pygame.draw.polygon(r.screen, PLATE, top)
    pygame.draw.polygon(r.screen, mix(PLATE, rim, 0.45), top, max(1, int(k * 0.08)))
    # A shot's ripple: a hexagon of light spreading from the middle of the plate to its edge.
    u = (t - o["struck"]) / RIPPLE_TIME if "struck" in o else 1.0
    if 0.0 <= u < 1.0:
        ring = _ring(r, z - SLAB - BOSS, a, PLATE_SIZE * (0.2 + 0.8 * u))
        if ring:
            pygame.draw.polygon(r.screen, mix(RIPPLE, PLATE, u), ring,
                                max(1, int(k * 0.3 * (1.0 - u))))
    pygame.draw.polygon(r.screen, rim, face, max(2, int(k * 0.25)))
    _eye(r, o, z - SLAB - BOSS, a, k, met, t)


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
    # A dome: a darker lens rim, the lens, and the light it catches up on its left.
    pygame.draw.ellipse(r.screen, mix(EYE, EYE_GLOW, 0.5),
                        (x - rad, y - rad * open_, 2 * rad, 2 * rad * open_ + 1))
    inner = rad * 0.75
    pygame.draw.ellipse(r.screen, EYE, (x - inner, y - inner * open_, 2 * inner,
                                        2 * inner * open_ + 1))
    dot = rad * 0.3
    gx, gy = x - rad * 0.3, y - rad * 0.35 * open_
    pygame.draw.ellipse(r.screen, GLINT, (gx - dot, gy - dot * open_, 2 * dot, 2 * dot * open_ + 1))
