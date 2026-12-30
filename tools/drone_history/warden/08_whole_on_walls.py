"""The warden: can't be shot down, shots glance off it in a spark. It patrols a strip of
wall, swaying slowly from side to side as it creeps forward: steer round it. A boosting sled
goes through it unharmed; otherwise, crashing into it costs speed like any drone. Either
way it stays, harmless once met, until it is left behind.

It looks like a sentinel's shield: a thick hexagonal slab of dark armour standing across
the track, its body long behind a flat face, its white rim pulsing, a plate inset in its
face. A shot sends a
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
SLAB = 1.8                      # half its length, front face to back (world units): a long
                                # body behind a flat face
MIDDLE = 1.5                    # how high its middle stands above the surface (world units)
FILL = (18, 20, 38)             # its dark armour, the face...
SIDE_LIT = (30, 33, 58)         # ...the body's sides, the same dark armour, a shade lighter
SIDE_DARK = (10, 11, 22)        # on top and darker underneath (lit from above)
PLATE = (30, 34, 58)            # the plate inset in its face...
PLATE_SIZE = 0.68               # ...this big, as a share of the face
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


def pieces(o, game):
    """Drawn in the segment of its face, its nearest point: its long body would otherwise
    be drawn in the segment of its middle, and the walls just in front of that, drawn
    after it, would cover its front half."""
    return [(o["z"] - SLAB, None)]


def harmless(o):
    return o.get("met", False)


def hit(o):
    o["met"] = True             # crashed into or boosted through: not to be met twice
    return False


def _area(pts):
    """Twice the signed area of a screen polygon: its sign says which way round it goes."""
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))


def _shade(up):
    """The colour of a side of the body whose outward slant is up (1: facing the sky,
    -1: the ground, 0: sideways), lit from above."""
    return mix(SIDE_DARK, SIDE_LIT, 0.5 + 0.5 * up)


def _ring(r, z, a, size):
    """Its hexagon at depth z, that big (a share of the face), on screen; None if not all
    of it is in front of the camera."""
    pts = [r.proj(z, a, lat * HALF_W * size, MIDDLE + up * HALF_H * size, True) for lat, up in HEX]
    return [q[:2] for q in pts] if all(pts) else None


# Each side of the hexagon's outward slant (its middle's height over its length), for _shade.
SLANT = [(HEX[i][1] + HEX[(i + 1) % 6][1]) / 2 for i in range(6)]


def _sides(r, near, far, turn, edge):
    """The body's sides, between its face (near) and its back (far): those turned towards
    the camera (on screen they go round the other way from the face; the face then covers
    the rest), lit from above."""
    for i in range(6):
        j = (i + 1) % 6
        quad = [near[i], near[j], far[j], far[i]]
        if _area(quad) * turn < 0:
            pygame.draw.polygon(r.screen, _shade(SLANT[i]), quad)
            pygame.draw.polygon(r.screen, edge, quad, 1)


def draw(r, o):
    """A long hexagonal body lying along the wall it patrols, flat sides parallel to the
    wall: its sides, then its flat face with the inset plate, the rim and any shot's ripple."""
    z, a = o["z"], o["a"]
    front = z - SLAB
    p = r.proj(front, a, 0.0, MIDDLE, True)
    if not p:
        return
    face, back = _ring(r, front, a, 1.0), _ring(r, z + SLAB, a, 1.0)
    plate = _ring(r, front, a, PLATE_SIZE)
    if not (face and back and plate):
        return
    k = p[2]
    t = r.game.t
    met = o.get("met", False)
    rim = DEAD if met else mix(RIM_DIM, RIM, 0.5 + 0.5 * math.sin(t * PULSE + o["ph"]))
    _sides(r, face, back, _area(face), mix(SIDE_DARK, rim, 0.3))   # the body, then its face
    pygame.draw.polygon(r.screen, FILL, face)
    # The plate, inset in the face, its corners bevelled out to the rim's.
    pygame.draw.polygon(r.screen, PLATE, plate)
    bevel = mix(PLATE, rim, 0.35)
    line = max(1, int(k * 0.08))
    for q0, q1 in zip(plate, face):
        pygame.draw.line(r.screen, bevel, q0, q1, line)
    pygame.draw.polygon(r.screen, bevel, plate, line)
    # A shot's ripple: a hexagon of light spreading from the middle out to the rim.
    u = (t - o["struck"]) / RIPPLE_TIME if "struck" in o else 1.0
    if 0.0 <= u < 1.0:
        ring = _ring(r, front, a, 0.15 + 0.85 * u)
        if ring:
            pygame.draw.polygon(r.screen, mix(RIPPLE, PLATE, u), ring,
                                max(1, int(k * 0.3 * (1.0 - u))))
    pygame.draw.polygon(r.screen, rim, face, max(2, int(k * 0.25)))
