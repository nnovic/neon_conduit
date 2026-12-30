"""The warden: can't be shot down, shots glance off it in a spark. It creeps forward on
one line of the wall: steer round it. A boosting sled
goes through it unharmed; otherwise, crashing into it costs speed like any drone. Either
way it stays, harmless once met, until it is left behind.

On the random track it comes alone (the main pattern) or as a pair (the alternate): a second
warden beside the first, on its left or its right, always PAIR_GAP
apart, so that the sled can fly in between. Where a road is too narrow for that, the second
flies further ahead, on the other side of the road: the sled slaloms through.

A level can make wardens aggressive (a chance): they look the same, but sway slowly from side
to side, a pair as one. In a slalom, the two change sides at the same time instead, again and
again, until the sled is close: they are settled just before it reaches the first, and
stay so until it is past both.

It looks like a sentinel's shield: a thick hexagonal slab of dark armour standing across
the track, its body long behind a flat face, its white rim pulsing, a plate inset in its
face. A shot sends a
hexagonal ripple of light over the plate (the game sets o["struck"] to the moment it glanced
off). Once met it is dead: its rim goes dull grey, so it is plain it can do no more harm."""
import math

import pygame

from ..config import SEG
from ..geometry import FLOOR_Y, floor_limit, lat_angle, lat_pos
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
PLATE_SIZE = 0.68               # ...this big, as a share of the face...
BEVEL_W = 0.08                  # ...its border and the lines to the rim this wide (world units)
RIM = (235, 240, 255)           # its white rim...
RIM_W = 0.25                    # ...this wide (world units)...
RIM_MAX = 0.8                   # ...or 2 pixels far off, but never more than this
SMOOTH = 3                      # one far off is drawn this many times bigger, then shrunk, smooth...
SMOOTH_MAX = 90                 # ...up to this size on screen (pixels); nearer, drawn straight
RIM_DIM = (110, 120, 160)       # ...dimming to this and back as it pulses...
PULSE = 3.0                     # ...this many radians a second
DEAD = (70, 72, 84)             # its rim once met: dull grey, no pulse
RIPPLE = (190, 250, 255)        # a shot's ripple: a hexagon of light...
RIPPLE_TIME = 0.4               # ...spreading from the middle to the rim in this many seconds
HEX = ((-1, 0), (-0.55, 1), (0.55, 1), (1, 0), (0.55, -1), (-0.55, -1))   # its outline, unit
# Packs: its patterns, and what the player sees of each
PACKS = {"single": "one warden alone, as a level sets it",
         "lone": "one warden, on one line",
         "pair": "two wardens to fly between, or to slalom through on a narrow road"}
MAIN_PACK = "lone"              # the pattern a warden comes in...
ALT_PACK = "pair"               # ...unless it comes in this one, with a level's chance...
ALT_ODDS = 0                    # ...or this one, in percent, where no level says
PAIR_GAP = 11.0                 # a pair's middles are this far apart along the surface (world
                                # units). The sled crashes within CRASH_WIDTH + HALF_W - 1 = 3.7
                                # of either: that leaves its middle a lane 3.6 wide between them.
PAIR_ROAD = PAIR_GAP / 2 + HALF_W + 0.2   # the narrowest road (its half-width, world units) a
                                # pair fits on side by side, between the kerbs. If one narrower is
                                # among...
PAIR_SPAN = 40                  # ...this many segments ahead of it as it sets off (the sled meets
                                # it some 20 on at cruising speed), it comes in a slalom instead:
SLALOM_GAP = 90.0               # the second this much further on (world units: 1.1 s to cross
                                # over between them at the first gate, 0.8 s at the top cruising speed)...
CROSS_TIME = 0.6                # aggressive ones change sides in this many seconds...
CROSS_CALM = 0.6                # ...done at least this many before the sled reaches the first:
                                # late, to test the reflexes, but in time for quick ones...
CROSS_HOLD = (0.3, 0.8)         # ...keeping their sides for between these many in between
SLALOM_SIDE = 2.5               # ...each this far off the middle of the floor, one either side: less
                                # than the 3.7 the sled needs, so there is no straight way through
# Difficulty levels (difficulty.py, edit_drones.py): the chance that a pack is aggressive
EXTRAS = {"aggressive": "wardens swaying"}
SWAY = (0.5, 1.1)               # aggressive ones sway between these far either side (radians)
WAKE = 320                      # a pair sets off once the sled is this near (world units), as all
                                # drones do: just out of sight


def setup(o, rng):
    o.update(a0=rng.uniform(-1.0, 1.0), v=SPEED)


def sway(rng):
    """What makes a warden aggressive (a pair shares it): its slow sway, and how long it
    keeps its side in a slalom before changing."""
    return {"aggressive": True, "amp": rng.uniform(*SWAY), "w": rng.uniform(0.5, 0.9),
            "ph": rng.uniform(0, 2 * math.pi), "hold": rng.uniform(*CROSS_HOLD)}


def pack_size(pattern, gate):
    """A warden's pack is one or two wardens, as its pattern says."""
    return 1


def pack(pattern, size, rng, aggressive=0.0):
    """A lone warden, or a pair (size: unused): the first on its line as a lone one is, the
    second beside it (`pair`: +1 towards +across, to its right, or -1).
    Aggressive with that chance (0 .. 1), a pair both or neither."""
    mad = sway(rng) if aggressive and rng.random() < aggressive else {}
    if pattern != "pair":
        return [mad]
    first = dict(mad)
    setup(first, rng)
    first["pair"] = rng.choice((-1, 1))
    first["sides"] = {"swap": 1, "held": 0.0, "cross": 0.0}     # shared by both: see change_sides
    return [{**first, "second": False}, {**first, "second": True}]


def describe(pack):
    """What a warden pack is, in words (the drone editor's preview)."""
    words = "two wardens to fly between (a slalom on a narrow road)" if len(pack) > 1 else "one warden alone"
    return words + (",  aggressive, swaying" if pack and pack[0].get("aggressive") else "")


def form(o, track, level=0):
    """How a pair's warden o flies, decided once, as the pair sets off (out of sight), from
    the PAIR_SPAN segments ahead of it: side by side, or, if a road there is too narrow for
    that, in a slalom, its second warden further on (both wardens decide alike: they are at
    the same depth until then)."""
    first = max(0, int(o["z"] // SEG))
    track.ensure(first + PAIR_SPAN + 2, level)
    o["slalom"] = any(track.open[i] and track.width[i] < PAIR_ROAD
                      for i in range(first, first + PAIR_SPAN))
    if o["slalom"] and o["second"]:
        o["z"] += SLALOM_GAP


def pair_angle(o, track, z, a):
    """The angle of a pair's warden o at depth z, the first one's line being at angle a. Side
    by side: the first there, the second PAIR_GAP away; on a road, moved over as a whole to
    stay between the kerbs. In a slalom: either side of the middle of the floor, wherever
    the first's line was, so that each leaves room to pass on its other side."""
    road = track.open[int(z // SEG)]
    way = o["pair"] if o["second"] else -o["pair"]
    if o.get("slalom"):
        k = o["sides"]["cross"]                 # changing sides: 0 to 1, eased
        return lat_angle(o["sides"]["swap"] * way * SLALOM_SIDE * (1 - 2 * k * k * (3 - 2 * k)), road)
    if road:
        lim = floor_limit(HALF_W, track.hw_at(z))
        a = max(-lim, min(lim, a))
    middle = lat_pos(a, road) + o["pair"] * PAIR_GAP / 2
    if road:
        room = max(0.0, FLOOR_Y * math.tan(lim) - PAIR_GAP / 2)
        middle = max(-room, min(room, middle))
    return lat_angle(middle + way * PAIR_GAP / 2, road)


def change_sides(o, game, dt, pz):
    """An aggressive slalom: its two wardens cross to each other's side, both at once, hold,
    and cross again, as long as there is time to be done CROSS_CALM before the sled reaches
    the first one. o is that first one: it counts for both, in the state they share."""
    both = o["sides"]
    if both["cross"] > 0.0:
        both["cross"] += dt / CROSS_TIME
        if both["cross"] >= 1.0:                # there: these are their sides now
            both.update(swap=-both["swap"], held=0.0, cross=0.0)
        return
    both["held"] += dt
    closing = max(1.0, game.speed - o["v"] * game.max_speed)
    if both["held"] >= o["hold"] and o["z"] - pz > (CROSS_TIME + CROSS_CALM) * closing:
        both["cross"] = dt / CROSS_TIME


def move(o, game, dt, pz):
    if "pair" not in o:
        return False            # the moves all drones share, slowly (amp: 0 unless aggressive)
    if "slalom" not in o and o["z"] - pz < WAKE:
        form(o, game.track, game.level)
    if "slalom" in o:
        o["z"] += o["v"] * game.max_speed * dt
        if o["slalom"] and o.get("aggressive") and not o["second"]:
            change_sides(o, game, dt, pz)
    o["a"] = pair_angle(o, game.track, o["z"], o["a0"] + o["amp"] * math.sin(game.t * o["w"] + o["ph"]))
    return True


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


def _miters():
    """How far each corner of the face moves (across, up) as its edges all move out by 1: so
    a hexagon drawn round another keeps the same width all along, its corners square."""
    pts = [(lat * HALF_W, up * HALF_H) for lat, up in HEX]
    normals = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        n = math.hypot(x1 - x0, y1 - y0)
        normals.append(((y0 - y1) / n, (x1 - x0) / n))      # outwards: HEX goes clockwise, up being +
    out = []
    for i in range(6):
        (ax, ay), (bx, by) = normals[i - 1], normals[i]
        k = 1.0 + ax * bx + ay * by
        out.append(((ax + bx) / k, (ay + by) / k))
    return out


MITERS = _miters()


def _ring(r, z, a, size, out=0.0):
    """Its hexagon at depth z, that big (a share of the face), its edges moved out by `out`
    world units, on screen; None if not all of it is in front of the camera."""
    pts = [r.proj(z, a, lat * HALF_W * size + mx * out, MIDDLE + up * HALF_H * size + my * out, True)
           for (lat, up), (mx, my) in zip(HEX, MITERS)]
    return [q[:2] for q in pts] if all(pts) else None


def _paint(scr, shapes):
    """Draws the shapes, in order: (colour, points, width), a filled polygon if width is 0,
    else a closed outline (or a line, for two points) that many pixels wide. A small one is
    drawn SMOOTH times bigger on a scratch surface and shrunk: far off, its thin rim would
    otherwise break up and flicker as it falls on whole pixels."""
    xs = [x for _, pts, _ in shapes for x, _ in pts]
    ys = [y for _, pts, _ in shapes for _, y in pts]
    x0, y0 = math.floor(min(xs)) - 2, math.floor(min(ys)) - 2
    w, h = math.ceil(max(xs)) + 3 - x0, math.ceil(max(ys)) + 3 - y0
    if max(w, h) > SMOOTH_MAX:
        n, x0, y0, surf = 1, 0, 0, scr
    else:
        n, surf = SMOOTH, pygame.Surface((w * SMOOTH, h * SMOOTH), pygame.SRCALPHA)
    for col, pts, width in shapes:
        pts = [(round((x - x0) * n), round((y - y0) * n)) for x, y in pts]
        width = max(1, round(width * n)) if width else 0
        if len(pts) == 2:
            pygame.draw.line(surf, col, *pts, width)
        else:
            pygame.draw.polygon(surf, col, pts, width)
    if n > 1:       # (shrunk over nothing, its edge colours come out multiplied by their alpha)
        scr.blit(pygame.transform.smoothscale(surf, (w, h)), (x0, y0),
                 special_flags=pygame.BLEND_PREMULTIPLIED)


# Each side of the hexagon's outward slant (its middle's height over its length), for _shade.
SLANT = [(HEX[i][1] + HEX[(i + 1) % 6][1]) / 2 for i in range(6)]


def _sides(near, far, turn, edge):
    """The body's sides, between its face (near) and its back (far), as shapes for _paint:
    those turned towards the camera (on screen they go round the other way from the face;
    the face then covers the rest), lit from above."""
    out = []
    for i in range(6):
        j = (i + 1) % 6
        quad = [near[i], near[j], far[j], far[i]]
        if _area(quad) * turn < 0:
            out += [(_shade(SLANT[i]), quad, 0), (edge, quad, 1)]
    return out


def draw(r, o):
    """A long hexagonal body lying along the wall it patrols, flat sides parallel to the
    wall: its sides, then its flat face with the inset plate, the rim and any shot's ripple."""
    z, a = o["z"], o["a"]
    front = z - SLAB
    p = r.proj(front, a, 0.0, MIDDLE, True)
    if not p:
        return
    k, t = p[2], r.game.t
    # The rim and the plate's border are hexagons one inside the other, not thick outlines,
    # whose strips don't meet at the corners (gaps and spikes).
    half = min(RIM_MAX, max(RIM_W, 2.0 / k)) / 2                    # (2 pixels at least)
    face, back = _ring(r, front, a, 1.0), _ring(r, z + SLAB, a, 1.0)
    outer, inner = _ring(r, front, a, 1.0, half), _ring(r, front, a, 1.0, -half)
    border, plate = (_ring(r, front, a, PLATE_SIZE, d) for d in (BEVEL_W / 2, -BEVEL_W / 2))
    if not (face and back and outer and inner and border and plate):
        return
    met = o.get("met", False)
    rim = DEAD if met else mix(RIM_DIM, RIM, 0.5 + 0.5 * math.sin(t * PULSE + o["ph"]))
    shapes = _sides(face, back, _area(face), mix(SIDE_DARK, rim, 0.3))      # the body...
    shapes += [(rim, outer, 0), (FILL, inner, 0)]                           # ...its face...
    # ...and the plate inset in it, its corners bevelled out to the rim's.
    bevel = mix(PLATE, rim, 0.35)
    shapes += [(bevel, (q0, q1), k * BEVEL_W) for q0, q1 in zip(border, inner)]
    shapes += [(bevel, border, 0), (PLATE, plate, 0)]
    _paint(r.screen, shapes)
    # A shot's ripple: a hexagon of light spreading from the middle out to the rim.
    u = (t - o["struck"]) / RIPPLE_TIME if "struck" in o else 1.0
    if 0.0 <= u < 1.0:
        ring = _ring(r, front, a, 0.15 + 0.75 * u)
        if ring:
            pygame.draw.polygon(r.screen, mix(RIPPLE, PLATE, u), ring,
                                max(1, int(k * 0.3 * (1.0 - u))))
