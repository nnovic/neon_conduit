"""The warden: can't be shot down, shots glance off it in a spark. It patrols a strip of
wall, swaying slowly from side to side as it creeps forward: steer round it. A boosting sled
goes through it unharmed; otherwise, crashing into it costs speed like any drone. Either
way it stays, harmless once met, until it is left behind.

It looks like a sentinel's shield: a thick hexagonal slab of dark armour standing across
the track, its white rim pulsing, its face chamfered and a bevelled plate standing out
of it. A shot sends a
hexagonal ripple of light over the plate (the game sets o["struck"] to the moment it glanced
off). Once met it is dead: its rim goes dull grey, so it is plain it can do no more harm."""
import math

import pygame

from ..palette import mix

ARMOURED = True                 # shots glance off it
UNLOCK = (3, 0.3)               # from gate 3
SPEED = 0.25                    # creeping forward, as a fraction of top speed
HALF_W = 2.2                    # its half-width along the wall, in world units (a wisp's: 1)...
HALF_H = 1.2                    # ...and its half-height
DEPTH = 1.8                     # standing up across the track, it is thin: its shadow reaches this
                                # far ahead and behind its middle (world units)
SHADOW = ((0.0, -HALF_W), (DEPTH, -0.55 * HALF_W), (DEPTH, 0.55 * HALF_W), (0.0, HALF_W),
          (-DEPTH, 0.55 * HALF_W), (-DEPTH, -0.55 * HALF_W))
SLAB = 1.8                      # half its thickness, front face to back (world units)
MIDDLE = 1.5                    # how high its middle stands above the surface (world units)
FILL = (18, 20, 38)             # its dark armour, the face...
SIDE_LIT = (125, 135, 190)      # ...the slab's edges and the plate's bevels, lit from above
SIDE_DARK = (8, 9, 18)          # ...down to this, facing the ground
CHAMFER = 0.6                   # its front edge is chamfered: the face stands this far out
                                # of the rim (world units)...
FACE_SIZE = 0.78                # ...and is this big, as a share of the rim's outline
PLATE = (34, 38, 64)            # the plate standing out of its face...
PLATE_BASE = 0.68               # ...its foot this big, as a share of the outline...
PLATE_SIZE = 0.48               # ...its top this big...
BOSS = 1.0                      # ...standing this far proud of the face (world units)
RIM = (235, 240, 255)           # its white rim...
RIM_DIM = (110, 120, 160)       # ...dimming to this and back as it pulses...
PULSE = 3.0                     # ...this many radians a second
DEAD = (70, 72, 84)             # its rim once met: dull grey, no pulse
RIPPLE = (190, 250, 255)        # a shot's ripple: a hexagon of light...
RIPPLE_TIME = 0.4               # ...spreading from the middle to the rim in this many seconds
HEX = ((-1, 0), (-0.55, 1), (0.55, 1), (1, 0), (0.55, -1), (-0.55, -1))   # its outline, unit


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
    wall: its edges, its face and rim, the plate standing out of it with its bevels,
    and any shot's ripple."""
    z, a = o["z"], o["a"]
    p = r.proj(z - SLAB - BOSS, a, 0.0, MIDDLE, True)
    if not p:
        return
    front = z - SLAB                                    # the face...
    edge_z = front + CHAMFER                            # ...and the rim's outline behind it
    outline, back = _ring(r, edge_z, a, 1.0), _ring(r, z + SLAB, a, 1.0)
    face = _ring(r, front, a, FACE_SIZE)
    foot, top = _ring(r, front, a, PLATE_BASE), _ring(r, front - BOSS, a, PLATE_SIZE)
    if not (outline and back and face and foot and top):
        return
    k = p[2]
    t = r.game.t
    met = o.get("met", False)
    rim = DEAD if met else mix(RIM_DIM, RIM, 0.5 + 0.5 * math.sin(t * PULSE + o["ph"]))
    edge = mix(SIDE_DARK, rim, 0.3)
    turn = _area(outline)
    _sides(r, outline, back, turn, edge)                # the slab's edges, its chamfer,
    _sides(r, outline, face, turn, edge, inward=True)   # then its face
    pygame.draw.polygon(r.screen, FILL, face)
    _sides(r, foot, top, turn, edge, inward=True)       # the plate's bevels, then its top
    pygame.draw.polygon(r.screen, PLATE, top)
    pygame.draw.polygon(r.screen, mix(PLATE, rim, 0.45), top, max(1, int(k * 0.08)))
    # A shot's ripple: a hexagon of light spreading from the middle of the plate to its edge.
    u = (t - o["struck"]) / RIPPLE_TIME if "struck" in o else 1.0
    if 0.0 <= u < 1.0:
        ring = _ring(r, front - BOSS, a, PLATE_SIZE * (0.2 + 0.8 * u))
        if ring:
            pygame.draw.polygon(r.screen, mix(RIPPLE, PLATE, u), ring,
                                max(1, int(k * 0.3 * (1.0 - u))))
    pygame.draw.polygon(r.screen, rim, outline, max(2, int(k * 0.2)))

