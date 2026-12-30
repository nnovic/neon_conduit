"""The wisp: the basic drone. Flying forward slower than the sled, so it is met from the
front. One shot downs it.

On the random track it comes in two patterns (PACKS), a lone wisp either way:
- sway (the main one): swaying from side to side on the wall, as wisps always did. Its
  level sets how widely and how fast it may swing (swing, swing_speed): each wisp draws
  its own swing and speed up to those (see single). Its swing is measured along the
  surface, as a share of the section's width: the road's, between its kerbs, on an
  outdoor run; the whole way round in a tube.
- straight (the alternate): on one line, no sway, at its own steady speed (slow:
  STRAIGHT_SPEED, so that it comes at the sled fast). Close in front of the sled it speeds
  up past the sled's speed and back, smoothly: on screen, it slows down, stops (HOLD_AHEAD
  in front of the sled), backs away (up to BACK_SPEED), stops backing away and comes at the
  sled fast again. Its difficulty level sets how long each half of that takes (change_time,
  in tenths of a second: from coming on to backing away, and back).
A wisp placed by hand (a level, the tutorial) swings as it is given, in radians either side
(the moves all drones share).

A level can also make wisps aggressive (a chance): drawn red from the start, such a wisp
flies like an angry wasp instead of swaying, trying to get in the sled's way: it darts
towards the sled's line (landing a little off it, at random, and no further a dart than
WASP_REACH), hovers a moment, buzzing, and darts again. It darts no more once the sled is
about to reach it (WASP_CALM): it is where it is, to dodge or shoot."""
import math
import random

import pygame
import pygame.gfxdraw

from ..config import DRONE_SPEED, FLOOR_Y, SEG
from ..geometry import disc, floor_limit, lat_angle, lat_pos, PERIMETER
from ..palette import mix

ARMOURED = False                # shots down it
UNLOCK = (0, 1.0)               # from the start, and the most common
HALF_W = 1.54                   # half its width (world units), to its rotors' outer edge: how
                                # far out it is hit and hits the sled; on a road, it swings no
                                # closer to a kerb than that
# Its look: a little quadcopter, an orange body with four arms in an X, a rotor at the end of
# each, a camera ball under the side facing the sled, and lights at the rotors. Sizes in world
# units; "along" the track (+ ahead, away from the sled), "across" it, "up" off the surface.
COL = (255, 120, 30)            # its orange body: the side facing the sled...
TOP = (255, 175, 80)            # ...its top, lit from above...
SIDE = (200, 80, 18)            # ...its sides...
ARM = (170, 60, 12)             # ...its arms
DUCT = (225, 95, 22)            # a rotor's ring
# A spinning rotor as a camera catches it: faint copies of its two blades at once, turning
# slowly (the strobe of a frame rate close to the spin), each copy see-through and flickering.
BLADE = (255, 225, 185)         # the blades' colour...
GHOSTS = 3                      # ...copies of them, evenly round...
GHOST_ALPHA = (20, 150)         # ...each this opaque (0 .. 255), drawn at random between these...
FLICKER_RATE = 20.0             # ...afresh this many times a second: they flicker (each copy
                                # keeps its opacity for 1 / FLICKER_RATE s; 60 or more: every frame)
STROBE = (0.5, 1.4)             # ...turning this slowly (radians a second; each wisp its own,
                                # neighbouring rotors opposite ways)
BLADE_W = 0.1                   # a blade's half-width at its root (world units), tapering to a
                                # point at its tip
BALL = (14, 14, 20)             # the camera ball facing the sled, shiny black (as a security
                                # camera's dome)...
BALL_RIM = (70, 72, 85)         # ...lit round its edge...
BALL_SHINE = (235, 240, 255)    # ...with a bright glint up on one side
LIGHT = (40, 130, 255)          # the lights on its rotors, a vivid blue...
LIGHT_HOT = (210, 240, 255)     # ...their middle glowing near white...
HALO = (80, 140, 255)           # ...in a bright halo, added to what is behind (it lightens)...
HALO_R = 5.0                    # ...this many times the light's radius (steady: no blinking)...
HALO_GAIN = 2.5                 # ...this bright: its colour times this, capped at white, so its
                                # middle burns white and its glow reaches further out
HALO_NEAR = 15.0                # ...at its brightest from this scale on (pixels to a world unit:
                                # about 40 units from the camera); further off it dims in
                                # proportion...
HALO_SHRINK = 0.6               # ...and shrinks, more gently than the wisp does (its scale to
                                # this power; 1: in proportion), so that a faint glow is left
HALO_STEPS = 12                 # ...in this many steps of brightness (a picture kept for each)
BODY = (0.55, 0.46, 0.26)       # the body's half-length along, half-width across, half-height
ROTOR_AT = 0.86                 # each rotor's middle this far from the body's along and across
ROTOR_R = 0.66                  # a rotor's radius (with its ring: ROTOR_AT + ROTOR_R = HALF_W)
ROTOR_UP = 0.24                 # the rotors' height above the body's middle
CENTRE_UP = 1.5                 # the body's middle above the surface (as other drones)
PITCH = math.radians(35)        # it flies tilted forward, as quadcopters do: its top and rotors
                                # turned towards the sled behind it
# Its hover is never quite steady (on screen only: where it is hit and hits the sled does not
# move). Each wobble is a blend of three sines at unrelated rates, each wisp its own, so it
# never repeats in a way the eye catches.
BOB = 0.14                      # it bobs up and down by up to this (world units)...
DRIFT = 0.12                    # ...and drifts across and along by up to this...
WOBBLE = math.radians(5)        # ...rocking (roll and pitch) by up to this...
WOBBLE_RATE = 2.2               # ...the slowest of its sines this fast (radians a second; the
                                # others 2.3 and 5.9 times faster: a shiver over a sway)
BANK = 0.045                    # it leans into its swing, as a quadcopter tilts to fly sideways:
                                # this many radians per unit a second it moves across...
BANK_MAX = math.radians(28)     # ...at most this...
BANK_EASE = 6.0                 # ...the lean following its speed this quickly (per second)
RING_STEPS = 12                 # points round a rotor (fewer far off)
DETAIL = 5                      # nearer than this many pixels' half-width, a plain orange shape
SHADOW = disc(HALF_W)           # its shadow: as wide as it is
# Packs: its patterns (each a lone wisp), and what the player sees of each
PACKS = {"single": "one wisp alone, swaying as a level or the tutorial sets it",
         "sway": "swaying from side to side",
         "straight": "on one line, stopping and backing away close in front of the sled"}
MAIN_PACK = "sway"              # the pattern a wisp comes in...
ALT_PACK = "straight"           # ...unless it comes in this one, with a level's chance...
ALT_ODDS = 0                    # ...or this one, in percent, where no level says
HOLD_AHEAD = 30.0               # a straight wisp stops, on screen, this far in front of the
                                # sled (world units: a third of a second at cruising speed),
BACK_SPEED = 45.0               # then backs away from it, up to this fast (world units a
                                # second), before it comes on again...
STRAIGHT_SPEED = 0.1            # ...flying otherwise at this share of top speed (other drones:
                                # DRONE_SPEED, 0.5), so that it comes at the sled fast, and its
                                # stop in front of it is all the more striking
# Difficulty levels (difficulty.py, edit_drones.py): a swaying wisp's widest swing and
# fastest, each wisp drawing its own up to them; how long a straight wisp's changes of speed
# take; and the chance it is aggressive.
EXTRAS = {"swing": "sway: widest, of width", "swing_speed": "sway: a minute, at most",
          "change_time": "straight: speed change", "aggressive": "wisps darting like wasps"}
COUNTS = ("swing_speed", "change_time")   # numbers (see count_max); "swing" is in percent: of
                                # the road's width outdoors, of the way round in a tube, end to end
EXTRA_DEFAULTS = {"swing": 15, "swing_speed": 24,   # a new level's, close to wisps before levels
                  "change_time": 10}
EXTRA_MIN = {"change_time": 1}
EXTRA_FMT = {"change_time": lambda v: "%.1f s" % (v / 10)}   # in tenths of a second
SPEED_TOP = 60                  # the fastest swing a level can set (whole swings, there and back,
                                # a minute)...
CHANGE_TOP = 50                 # ...and the longest change of speed (tenths of a second: 5 s)
SWING_LOW = 0.3                 # each wisp swings at least this share of the level's widest...
SPEED_LOW = 0.4                 # ...and at least this share of its fastest
# An aggressive wisp (a level's "aggressive" chance): an angry wasp.
WASP_REACH = 6.0                # it darts towards the sled's line, at most this far a dart
                                # (world units, along the surface)...
WASP_MISS = 2.0                 # ...landing up to this far off it either way, at random...
WASP_DART = (0.15, 0.35)        # ...each dart taking between these many seconds (fast: it leans
                                # hard into it)...
WASP_HOVER = (0.1, 0.45)        # ...then hovering, buzzing, for between these many seconds...
WASP_CALM = 0.6                 # ...none starting once the sled would reach it in this many
                                # seconds (it can be dodged)
WASP_BUZZ = 2.5                 # its hover shakes this many times more than a calm wisp's...
WASP_BUZZ_RATE = 3.0            # ...this many times faster (on screen only)
WASP_COL = (235, 40, 35)        # its red body, warning it is aggressive: the side facing the sled...
WASP_TOP = (255, 95, 70)        # ...its top...
WASP_SIDE = (170, 25, 20)       # ...its sides...
WASP_ARM = (120, 18, 15)        # ...its arms...
WASP_DUCT = (205, 35, 30)       # ...its rotors' rings...
WASP_LIGHT = (255, 60, 40)      # ...its rotor lights...
WASP_HALO = (255, 70, 40)       # ...and their halo


def setup(o, rng):
    o.update(a0=rng.uniform(-0.9, 0.9), amp=rng.uniform(0.2, 0.7),
             w=rng.uniform(1.0, 2.5), ph=rng.uniform(0, 2 * math.pi))


def count_max(extra, size):
    """The most a level can set: swings a minute, or tenths of a second."""
    return CHANGE_TOP if extra == "change_time" else SPEED_TOP


def single(rng, swing=EXTRA_DEFAULTS["swing"] / 100, swing_speed=EXTRA_DEFAULTS["swing_speed"],
           aggressive=0.0, change_time=None):
    """A lone wisp at a difficulty level: its own swing (a share of the width, end to end)
    and speed (radians a second of its sine), drawn up to the level's widest swing (0 .. 1)
    and fastest (swings a minute); aggressive with that chance (0 .. 1)."""
    out = {"swing": rng.uniform(SWING_LOW, 1.0) * swing,
           "w": rng.uniform(SPEED_LOW, 1.0) * swing_speed * 2 * math.pi / 60}
    if aggressive and rng.random() < aggressive:
        out["aggressive"] = True
    return out


def pack_size(pattern, gate):
    """A wisp comes alone, whatever its pattern."""
    return 1


def pack(pattern, size, rng, change_time=EXTRA_DEFAULTS["change_time"], **sway):
    """A lone wisp in that pattern (size: unused): swaying as single() says, or straight, each
    of its changes of speed taking change_time tenths of a second."""
    o = single(rng, **sway)
    if pattern == "straight":
        o.update(straight=True, change=max(0.1, change_time / 10), v=STRAIGHT_SPEED)
    return [o]


def describe(pack):
    """What a wisp is, in words (the drone editor's preview)."""
    o = pack[0] if pack else {}
    words = ["straight, changing speed in %.1f s" % o["change"] if o.get("straight")
             else "swaying" if "swing" in o else "one wisp alone"]
    if o.get("aggressive"):
        words.append("aggressive, darting like a wasp")
    return ",  ".join(words)


def _dip(t, span, depth):
    """How much slower a straight wisp comes at the sled, on screen, t seconds into its dip
    of span seconds: a smooth bump, 0 at both ends (no jolt) and depth in the middle."""
    k = max(0.0, min(1.0, t / span))
    return depth * math.sin(math.pi * k) ** 2


def _dip_way(t, span, depth, closing):
    """How far the sled closes in on a straight wisp in the first t seconds of its dip,
    coming at it at `closing` before (world units): the integral of closing - _dip."""
    return closing * t - depth * (t / 2 - span / (4 * math.pi) * math.sin(2 * math.pi * t / span))


def _fly(o, game, pz):
    """A straight wisp's speed forward (world units a second), from how fast it comes at
    the sled on screen: as its own steady speed makes it, except for one smooth dip, close
    in front of the sled, over twice its change time: coming on ever slower, it stops
    HOLD_AHEAD in front of the sled, backs away, up to BACK_SPEED in the dip's middle, slows,
    stops again and comes on fast once more, easing back into its own speed. The dip starts
    just so as to bring it to its stop HOLD_AHEAD in front of the sled. The dip is laid over
    how fast the sled comes at it at any moment, so it keeps its shape whatever the sled's
    speed does."""
    own = o.get("v", DRONE_SPEED) * game.max_speed
    gap = o["z"] - pz                           # how far ahead of the sled it is
    closing = game.speed - own                  # how fast it comes at the sled, on screen
    phase = o.setdefault("phase", "cruise")
    span = 2 * o["change"]
    if phase == "cruise" and closing > 0:
        depth = closing + BACK_SPEED
        # When, into the dip, it stops (closing - dip = 0), and how far it comes until then.
        stop = span / math.pi * math.asin(math.sqrt(closing / depth))
        if gap - HOLD_AHEAD <= _dip_way(stop, span, depth, closing):
            phase, o["depth"], o["t"] = "dip", depth, 0.0
    if phase == "dip":
        o["t"] += o["dt"]
        closing -= _dip(o["t"], span, o["depth"])
        if o["t"] >= span:
            phase = "done"
    o["phase"] = phase
    return max(0.0, game.speed - closing)


def _dart(o, game, dt, pz, here, sled, side):
    """An aggressive wisp's place across the track (world units along the surface, from the
    middle of the floor): darting towards the sled's line, hovering between darts. here:
    where it is now, sled: the sled's line, side: how far either way it may go (a road's
    room; None round a tube). Its own random draws (not the game's)."""
    rng = o.get("_rng")
    if rng is None:
        rng = o["_rng"] = random.Random(o.get("ph", 0.0))
        o.update(_from=here, _to=here, _k=1.0, _len=1.0, _wait=rng.uniform(*WASP_HOVER))
    if o["_k"] < 1.0:                           # darting
        o["_k"] = min(1.0, o["_k"] + dt / o["_len"])
    else:                                       # hovering
        o["_wait"] -= dt
        closing = max(1.0, game.speed - o.get("v", DRONE_SPEED) * game.max_speed)
        if o["_wait"] <= 0 and o["z"] - pz > WASP_CALM * closing:
            way = sled + rng.uniform(-WASP_MISS, WASP_MISS) - here
            if side is None:                    # round a tube: the short way
                way = math.remainder(way, PERIMETER)
            to = here + max(-WASP_REACH, min(WASP_REACH, way))
            if side is not None:
                to = max(-side, min(side, to))
            o.update(_from=here, _to=to, _k=0.0,
                     _len=rng.uniform(*WASP_DART), _wait=rng.uniform(*WASP_HOVER))
    k = 1 - (1 - o["_k"]) ** 3                  # quick off the mark, braking at the end
    return o["_from"] + (o["_to"] - o["_from"]) * k


def move(o, game, dt, pz):
    """A wisp of a difficulty level (with a "swing"): forward like any drone, swaying by its
    share of the width of the section it is over; or straight, backing away close in front of
    the sled (_fly); an aggressive one darting after the sled's line instead. Others:
    the moves all drones share."""
    if "swing" not in o:
        return False
    tr = game.track
    if o["z"] - pz < 320:
        o["dt"] = dt
        o["z"] += (_fly(o, game, pz) if o.get("straight") else
                   o.get("v", DRONE_SPEED) * game.max_speed) * dt
    road = tr.open[int(o["z"] // SEG)]
    if o.get("aggressive"):                     # an angry wasp, after the sled
        side = FLOOR_Y * math.tan(floor_limit(HALF_W, tr.hw_at(o["z"]))) if road else None
        here = lat_pos(o["a"], road)
        if side is not None:
            here = max(-side, min(side, here))
        o["a"] = lat_angle(_dart(o, game, dt, pz, here, lat_pos(game.theta, road), side), road)
        return True
    if road:
        # A road: swung across it, end to end that share of its width between the kerbs,
        # its middle moved in from a kerb as far as it takes to stay on the road.
        half = FLOOR_Y * math.tan(floor_limit(HALF_W, tr.hw_at(o["z"])))
        amp = 0.0 if o.get("straight") else o["swing"] * half
        mid = max(-(half - amp), min(half - amp, lat_pos(o["a0"], True)))
    else:
        # A tube: round its wall, end to end that share of the way round.
        amp = 0.0 if o.get("straight") else o["swing"] * PERIMETER / 2
        mid = lat_pos(o["a0"])
    o["a"] = lat_angle(mid + amp * math.sin(game.t * o["w"] + o["ph"]), road)
    return True


def harmless(o):
    return False


def hit(o):
    return True                 # one shot


def _flicker(tick, ph, ra, rc, g):
    """A blade copy's opacity for this flicker tick: at random between GHOST_ALPHA's two ends,
    the same all through the tick, different for each wisp, rotor and copy (a cheap hash, so
    nothing random is drawn)."""
    x = math.sin(tick * 12.9898 + ph * 78.233 + ra * 37.719 + rc * 4.581 + g * 93.989) * 43758.5453
    return int(GHOST_ALPHA[0] + (GHOST_ALPHA[1] - GHOST_ALPHA[0]) * (x - math.floor(x)))


_halos = {}                     # halo pictures by radius, colour and brightness step, made once


def _halo(rad, colour=HALO, bright=1.0):
    """A round glow of that colour, brightest in its middle and fading to nothing at rad
    pixels, to add to the screen (BLEND_RGB_ADD), dimmed to bright (0 .. 1, in HALO_STEPS):
    made once for each radius, colour and step, and kept."""
    rad = max(2, int(rad))
    step = max(1, min(HALO_STEPS, round(bright * HALO_STEPS)))
    pic = _halos.get((rad, colour, step))
    if pic is None:
        pic = pygame.Surface((2 * rad, 2 * rad))
        for k in range(rad, 0, -1):             # rings from the edge in, each brighter
            f = HALO_GAIN * step / HALO_STEPS * (1 - k / rad) ** 1.4
            pygame.draw.circle(pic, [min(255, int(c * f)) for c in colour], (rad, rad), k)
        _halos[(rad, colour, step)] = pic
    return pic


def _wobble(t, ph):
    """An irregular wobble between about -1 and 1 at time t, for a wisp at phase ph."""
    return (0.6 * math.sin(t + ph) + 0.3 * math.sin(2.3 * t + 1.7 * ph)
            + 0.1 * math.sin(5.9 * t + 2.9 * ph))


def _bank(r, o):
    """How far the wisp leans into its swing (radians, > 0: its right side down), from how
    fast it moves across, eased; kept in o between frames (it stays still in pause)."""
    game = r.game
    road = game.track.open[int(o["z"] // SEG)]
    lat = lat_pos(o["a"], road)
    dt = game.t - o.get("_bt", game.t)
    if dt > 0:
        moved = lat - o["_blat"]
        if not road and abs(moved) > PERIMETER / 2:     # across the ceiling's seam
            moved -= math.copysign(PERIMETER, moved)
        speed = moved / dt if road == o["_broad"] else 0.0  # (road to tube: no measure)
        goal = max(-BANK_MAX, min(BANK_MAX, BANK * speed))
        o["_bank"] = o.get("_bank", 0.0) + (goal - o.get("_bank", 0.0)) * min(1.0, BANK_EASE * dt)
    o["_bt"], o["_blat"], o["_broad"] = game.t, lat, road
    return o.get("_bank", 0.0)


def draw(r, o):
    """A little quadcopter, drawn in 3D round its middle (so it tilts with the wall it is
    over): the far rotors, the arms and body, the near rotors, then its camera ball and rotor lights.
    Far off, a plain orange shape."""
    z, a = o["z"], o["a"]
    # Its unsteady hover: bobbing, drifting and rocking, and leaning into its swing.
    # An aggressive one buzzes: the same, bigger and faster; and it is red.
    mad = o.get("aggressive", False)
    shake = WASP_BUZZ if mad else 1.0
    col, top, side, arm, duct, light = ((WASP_COL, WASP_TOP, WASP_SIDE, WASP_ARM, WASP_DUCT, WASP_LIGHT)
                                        if mad else (COL, TOP, SIDE, ARM, DUCT, LIGHT))
    ph, tw = o.get("ph", 0.0), r.game.t * WOBBLE_RATE * (WASP_BUZZ_RATE if mad else 1.0)
    up0 = CENTRE_UP + shake * BOB * _wobble(tw, ph)
    across0 = shake * DRIFT * _wobble(tw * 0.8, ph + 2.0)
    along0 = shake * DRIFT * _wobble(tw * 0.7, ph + 4.0)
    roll = _bank(r, o) + shake * WOBBLE * _wobble(tw * 1.1, ph + 1.0)
    pitch = PITCH + shake * WOBBLE * _wobble(tw * 0.9, ph + 3.0)
    mid = r.proj(z + along0, a, across0, up0, True)
    if not mid:
        return
    scr = r.screen
    s = mid[2] * HALF_W                         # its half-width on screen, in pixels
    if s < DETAIL:
        x, y = mid[0], mid[1]
        s = max(2, s)
        pygame.draw.polygon(scr, col, ((x - s, y), (x, y - s * 0.45), (x + s, y), (x, y + s * 0.45)))
        return

    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)

    def pt(along, across, up):
        """A point of the drone, rolled (its right side down for roll > 0) and tilted forward
        (its far end down), on screen."""
        across, up = across * cr + up * sr, up * cr - across * sr
        along, up = along * cp + up * sp, up * cp - along * sp
        return r.proj(z + along0 + along, a, across0 + across, up0 + up, True)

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
        # The blades as a camera catches them: GHOSTS faint copies of the pair at once, evenly
        # round, the lot turning slowly (its rate this wisp's own, from its phase), each copy
        # flickering: its opacity drawn afresh FLICKER_RATE times a second, from the race clock
        # (so it stands still in pause; the game's own random draws are not touched).
        way = 1 if (ra > 0) == (rc > 0) else -1     # neighbouring rotors turn opposite ways
        rate = STROBE[0] + (STROBE[1] - STROBE[0]) * (o.get("ph", 0.0) / (2 * math.pi) % 1.0)
        turn = way * rate * r.game.t
        hx, hy = int(hub[0]), int(hub[1])
        tick = int(r.game.t * FLICKER_RATE)
        for g in range(GHOSTS):
            col = BLADE + (_flicker(tick, o.get("ph", 0.0), ra, rc, g),)
            for k in range(2):                      # the pair, end to end
                d = turn + g * math.pi / GHOSTS + k * math.pi
                c, n = math.cos(d), math.sin(d)
                tip = pt(ra + ROTOR_R * 0.95 * c, rc + ROTOR_R * 0.95 * n, ROTOR_UP)
                side = pt(ra - BLADE_W * n, rc + BLADE_W * c, ROTOR_UP)
                back = pt(ra + BLADE_W * n, rc - BLADE_W * c, ROTOR_UP)
                if tip and side and back:
                    pygame.gfxdraw.filled_polygon(scr, [(int(side[0]), int(side[1])), (int(tip[0]), int(tip[1])),
                                                        (int(back[0]), int(back[1])), (hx, hy)], col)
        pygame.draw.polygon(scr, duct, poly, max(2, int(mid[2] * 0.18)))   # its ring
        pygame.draw.circle(scr, arm, hub[:2], max(1, mid[2] * 0.11))

    for ra, rc in rotors[:2]:                   # the far rotors, behind the body
        rotor(ra, rc)
    # The arms, from the body's middle out to each rotor's hub.
    root = pt(0.0, 0.0, ROTOR_UP * 0.5)
    for ra, rc in rotors:
        hub = pt(ra, rc, ROTOR_UP)
        if root and hub:
            pygame.draw.line(scr, arm, root[:2], hub[:2], max(2, int(mid[2] * 0.15)))
    # The body: a box narrowing to its top, its faces turned towards the camera drawn.
    corners = [pt(sa * bl * k, sc * bw * k, sh * bh) for sh, k in ((-1, 1.0), (1, 0.7))
               for sa in (-1, 1) for sc in (-1, 1)]
    if all(corners):
        c = [p[:2] for p in corners]
        faces = (((4, 5, 7, 6), top), ((0, 1, 5, 4), col), ((2, 3, 7, 6), col),
                 ((0, 2, 6, 4), side), ((1, 3, 7, 5), side), ((0, 1, 3, 2), arm))
        for idx, col in faces:
            q = [c[i] for i in idx]
            area = sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(4))
            if area > 0:                        # (winding: facing the camera)
                pygame.draw.polygon(scr, col, q)
                pygame.draw.polygon(scr, mix(col, (255, 255, 255), 0.25), q, 1)
    for ra, rc in rotors[2:]:                   # the near rotors, in front of it
        rotor(ra, rc)
    # Its camera ball, under the side facing the sled: shiny black, a lighter rim, a glint up
    # on one side; and a light on each rotor's outer edge.
    eye = pt(-bl, 0.0, -bh * 0.6)
    if eye:
        rad = max(2, mid[2] * 0.24)
        pygame.draw.circle(scr, BALL_RIM, eye[:2], rad)
        pygame.draw.circle(scr, BALL, (eye[0] + rad * 0.08, eye[1] + rad * 0.08), rad * 0.86)
        pygame.draw.circle(scr, BALL_SHINE, (eye[0] - rad * 0.35, eye[1] - rad * 0.38), max(1, rad * 0.22))
    for ra, rc in rotors:
        lamp = pt(ra + math.copysign(ROTOR_R * 0.7, ra), rc + math.copysign(ROTOR_R * 0.7, rc), ROTOR_UP)
        if lamp:
            rad = max(1.5, mid[2] * 0.1)
            # Far off the halo is small and dim, growing and brightening as the wisp nears.
            near = min(1.0, mid[2] / HALO_NEAR)
            size = max(mid[2], HALO_NEAR) * 0.1 * HALO_R * near ** HALO_SHRINK
            glow = _halo(size, WASP_HALO if mad else HALO, near)
            w = glow.get_width() // 2
            scr.blit(glow, (int(lamp[0]) - w, int(lamp[1]) - w), special_flags=pygame.BLEND_RGB_ADD)
            pygame.draw.circle(scr, light, lamp[:2], rad)
            pygame.draw.circle(scr, LIGHT_HOT, lamp[:2], max(1, rad * 0.5))
