"""The wisp: the basic drone. Flying forward slower than the sled, so it is met from the
front, swaying from side to side on the wall. One shot downs it.

On the random track, its difficulty level sets how widely and how fast it may swing (its
EXTRAS): each wisp draws its own swing and speed up to those (see single). Its swing is
measured along the surface, as a share of the section's width: the road's, between its
kerbs, on an outdoor run; the whole way round in a tube. A wisp placed by hand (a level,
the tutorial) swings as it is given, in radians either side (the moves all drones share)."""
import math

import pygame
import pygame.gfxdraw

from ..config import DRONE_SPEED, FLOOR_Y, SEG
from ..geometry import disc, floor_limit, lat_angle, lat_pos, PERIMETER
from ..palette import mix

ARMOURED = False                # shots down it
UNLOCK = (0, 1.0)               # from the start, and the most common
HALF_W = 1.4                    # half its width (world units), to its rotors' outer edge: how
                                # far out it is hit and hits the sled; on a road, it swings no
                                # closer to a kerb than that
# Its look: a little quadcopter, an orange body with four arms in an X, a rotor at the end of
# each, a camera under the side facing the sled, and lights at the rotors. Sizes in world
# units; "along" the track (+ ahead, away from the sled), "across" it, "up" off the surface.
ROTOR_STYLE = "ducted"          # "ducted": each rotor in a ring; "open": bare spinning blades
COL = (255, 120, 30)            # its orange body: the side facing the sled...
TOP = (255, 175, 80)            # ...its top, lit from above...
SIDE = (200, 80, 18)            # ...its sides...
ARM = (170, 60, 12)             # ...its arms
DUCT = (225, 95, 22)            # a rotor's ring
# A spinning rotor as a camera catches it, reading its picture line by line (a rolling
# shutter): its two blades bent into arcs, turning slowly.
BLADE = (255, 225, 185)         # the blades' colour...
BLADE_ALPHA = 150               # ...see-through (0 .. 255)...
STROBE = (0.5, 1.4)             # ...turning this slowly (radians a second; each wisp its own,
                                # neighbouring rotors opposite ways)...
SHUTTER = 2.2                   # ...each point of a blade turned on by this many radians per
                                # rotor radius it lies along the track from the hub: the line
                                # read later catches the blade further round. More: more bent
BLADE_W = 0.1                   # a blade's half-width at its root (world units), narrowing...
BLADE_TIP_W = 0.05              # ...to this at its tip
BLADE_STEPS = 5                 # points along a blade (its curve)
CORE = (255, 240, 200)          # the camera's lens, glowing...
PUPIL = (60, 20, 5)             # ...round its dark middle
LIGHT_NEAR = (255, 235, 150)    # the lights on the rotors nearest the sled...
LIGHT_FAR = (60, 255, 140)      # ...and on the far ones
BODY = (0.5, 0.42, 0.24)       # the body's half-length along, half-width across, half-height
ROTOR_AT = 0.78                 # each rotor's middle this far from the body's along and across
ROTOR_R = 0.6                   # a rotor's radius (with its ring: ROTOR_AT + ROTOR_R = HALF_W)
ROTOR_UP = 0.22                 # the rotors' height above the body's middle
CENTRE_UP = 1.5                 # the body's middle above the surface (as other drones)
PITCH = math.radians(35)        # it flies tilted forward, as quadcopters do: its top and rotors
                                # turned towards the sled behind it
RING_STEPS = 12                 # points round a rotor (fewer far off)
PULSE = 4.0                     # the lens and lights pulse this fast (radians a second)
DETAIL = 5                      # nearer than this many pixels' half-width, a plain orange shape
SHADOW = disc(HALF_W)           # its shadow: as wide as it is
# Difficulty levels (difficulty.py, edit_drones.py): the widest swing and the fastest, each
# wisp drawing its own up to them.
EXTRAS = {"swing": "widest, of the width", "swing_speed": "a minute, at most"}
COUNTS = ("swing_speed",)       # a number (see count_max); "swing" is in percent: of the road's
                                # width outdoors, of the way round in a tube, end to end
EXTRA_DEFAULTS = {"swing": 15, "swing_speed": 24}   # a new level's, close to wisps before levels
SPEED_TOP = 60                  # the fastest a level can set (whole swings, there and back, a minute)
SWING_LOW = 0.3                 # each wisp swings at least this share of the level's widest...
SPEED_LOW = 0.4                 # ...and at least this share of its fastest


def setup(o, rng):
    o.update(a0=rng.uniform(-0.9, 0.9), amp=rng.uniform(0.2, 0.7),
             w=rng.uniform(1.0, 2.5), ph=rng.uniform(0, 2 * math.pi))


def count_max(extra, size):
    """The most swing_speed a level can set."""
    return SPEED_TOP


def single(rng, swing=EXTRA_DEFAULTS["swing"] / 100, swing_speed=EXTRA_DEFAULTS["swing_speed"]):
    """A lone wisp at a difficulty level: its own swing (a share of the width, end to end)
    and speed (radians a second of its sine), drawn up to the level's widest swing (0 .. 1)
    and fastest (swings a minute)."""
    return {"swing": rng.uniform(SWING_LOW, 1.0) * swing,
            "w": rng.uniform(SPEED_LOW, 1.0) * swing_speed * 2 * math.pi / 60}


def move(o, game, dt, pz):
    """Forward like any drone; a wisp of a difficulty level (with a "swing") sways by its
    share of the width of the section it is over. Others: the moves all drones share."""
    if "swing" not in o:
        return False
    tr = game.track
    if o["z"] - pz < 320:
        o["z"] += o.get("v", DRONE_SPEED) * game.max_speed * dt
    s = math.sin(game.t * o["w"] + o["ph"])
    if tr.open[int(o["z"] // SEG)]:
        # A road: swung across it, end to end that share of its width between the kerbs,
        # its middle moved in from a kerb as far as it takes to stay on the road.
        half = FLOOR_Y * math.tan(floor_limit(HALF_W, tr.hw_at(o["z"])))
        amp = o["swing"] * half
        mid = max(-(half - amp), min(half - amp, lat_pos(o["a0"], True)))
        o["a"] = lat_angle(mid + amp * s, True)
    else:
        # A tube: round its wall, end to end that share of the way round.
        o["a"] = lat_angle(lat_pos(o["a0"]) + o["swing"] * PERIMETER / 2 * s)
    return True


def harmless(o):
    return False


def hit(o):
    return True                 # one shot


def draw(r, o):
    """A little quadcopter, drawn in 3D round its middle (so it tilts with the wall it is
    over): the far rotors, the arms and body, the near rotors, then its camera and lights.
    Far off, a plain orange shape."""
    z, a = o["z"], o["a"]
    mid = r.proj(z, a, 0.0, CENTRE_UP, True)
    if not mid:
        return
    scr = r.screen
    s = mid[2] * HALF_W                         # its half-width on screen, in pixels
    if s < DETAIL:
        x, y = mid[0], mid[1]
        s = max(2, s)
        pygame.draw.polygon(scr, COL, ((x - s, y), (x, y - s * 0.45), (x + s, y), (x, y + s * 0.45)))
        return

    cp, sp = math.cos(PITCH), math.sin(PITCH)

    def pt(along, across, up):
        """A point of the drone, tilted forward (its far end down), on screen."""
        along, up = along * cp + up * sp, up * cp - along * sp
        return r.proj(z + along, a, across, CENTRE_UP + up, True)

    t = r.game.t + o.get("ph", 0.0)             # (each wisp at its own point of its pulse)
    beat = 0.5 + 0.5 * math.sin(t * PULSE)
    steps = RING_STEPS if s > 14 else 6
    bl, bw, bh = BODY
    rotors = [(sa * ROTOR_AT, sc * ROTOR_AT) for sa in (1, -1) for sc in (-1, 1)]   # far ones first

    def rotor(ra, rc):
        ring = [pt(ra + ROTOR_R * math.cos(2 * math.pi * k / steps),
                   rc + ROTOR_R * math.sin(2 * math.pi * k / steps), ROTOR_UP) for k in range(steps)]
        hub = pt(ra, rc, ROTOR_UP)
        if not all(ring) or not hub:
            return
        poly = [p[:2] for p in ring]
        # The blades as a rolling shutter catches them: each point along a blade at the angle
        # the blade had when the camera read its line, so the pair bends into arcs; the lot
        # turning slowly (its rate this wisp's own, from its phase).
        way = 1 if (ra > 0) == (rc > 0) else -1     # neighbouring rotors turn opposite ways
        rate = STROBE[0] + (STROBE[1] - STROBE[0]) * (o.get("ph", 0.0) / (2 * math.pi) % 1.0)
        turn = way * rate * r.game.t
        for k in range(2):                          # the pair, end to end
            left, right = [], []
            for j in range(BLADE_STEPS + 1):
                rho = ROTOR_R * (0.12 + 0.83 * j / BLADE_STEPS)
                d = turn + k * math.pi
                for _ in range(3):                  # the angle where blade and line meet
                    d = turn + k * math.pi + way * SHUTTER * rho * math.cos(d) / ROTOR_R
                c, n = math.cos(d), math.sin(d)
                w = BLADE_W + (BLADE_TIP_W - BLADE_W) * j / BLADE_STEPS
                left.append(pt(ra + rho * c - w * n, rc + rho * n + w * c, ROTOR_UP))
                right.append(pt(ra + rho * c + w * n, rc + rho * n - w * c, ROTOR_UP))
            band = left + right[::-1]
            if all(band):
                pygame.gfxdraw.filled_polygon(scr, [(int(q[0]), int(q[1])) for q in band], BLADE + (BLADE_ALPHA,))
        if ROTOR_STYLE == "ducted":
            pygame.draw.polygon(scr, DUCT, poly, max(2, int(mid[2] * 0.16)))
        pygame.draw.circle(scr, ARM, hub[:2], max(1, mid[2] * 0.1))

    for ra, rc in rotors[:2]:                   # the far rotors, behind the body
        rotor(ra, rc)
    # The arms, from the body's middle out to each rotor's hub.
    root = pt(0.0, 0.0, ROTOR_UP * 0.5)
    for ra, rc in rotors:
        hub = pt(ra, rc, ROTOR_UP)
        if root and hub:
            pygame.draw.line(scr, ARM, root[:2], hub[:2], max(2, int(mid[2] * 0.14)))
    # The body: a box narrowing to its top, its faces turned towards the camera drawn.
    corners = [pt(sa * bl * k, sc * bw * k, sh * bh) for sh, k in ((-1, 1.0), (1, 0.7))
               for sa in (-1, 1) for sc in (-1, 1)]
    if all(corners):
        c = [p[:2] for p in corners]
        faces = (((4, 5, 7, 6), TOP), ((0, 1, 5, 4), COL), ((2, 3, 7, 6), COL),
                 ((0, 2, 6, 4), SIDE), ((1, 3, 7, 5), SIDE), ((0, 1, 3, 2), ARM))
        for idx, col in faces:
            q = [c[i] for i in idx]
            area = sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(4))
            if area > 0:                        # (winding: facing the camera)
                pygame.draw.polygon(scr, col, q)
                pygame.draw.polygon(scr, mix(col, (255, 255, 255), 0.25), q, 1)
    for ra, rc in rotors[2:]:                   # the near rotors, in front of it
        rotor(ra, rc)
    # Its camera, under the side facing the sled, and a light on each rotor's outer edge.
    cam = pt(-bl, 0.0, -bh * 0.6)
    if cam:
        pygame.draw.circle(scr, mix(COL, CORE, 0.6 + 0.4 * beat), cam[:2], max(2, mid[2] * 0.2))
        pygame.draw.circle(scr, PUPIL, cam[:2], max(1, mid[2] * 0.09))
    for ra, rc in rotors:
        lamp = pt(ra + math.copysign(ROTOR_R * 0.7, ra), rc + math.copysign(ROTOR_R * 0.7, rc), ROTOR_UP)
        if lamp:
            col = LIGHT_NEAR if ra < 0 else LIGHT_FAR
            pygame.draw.circle(scr, mix(r.fog_col, col, 0.6 + 0.4 * beat), lamp[:2], max(1, mid[2] * 0.08))
