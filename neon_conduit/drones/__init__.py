"""The kinds of drone. Each has a module of its own here, holding everything about it:

    UNLOCK         (gate, weight): None if the random track never brings it; else the
                   gate where its default Voyage plan starts (difficulty.py: the plan says
                   where it comes, at which level, how many packs a gate). The weight, how
                   often it came against other kinds before plans, is no longer used
    setup(o, rng)  fills in a new drone of the kind (its sway, its starting state...)
    move(o, game, dt, pz)
                   moves it and returns True; or returns False to leave it to the moves all
                   drones share (forward at its speed, swaying on its sine: Game._objects).
                   Setting o["gone"] takes it off the track (not downed): out of sight only
    harmless(o)    True while it can't crash into the sled (nor be rammed by it)
    shootable(o)   (optional) True while beams can hit it: not harmless(o) if not given
                   (a stinger overtaking can be shot, though it can't crash into the sled)
    hit(o)         it is shot, rammed or crashed into (where o["z"], o["a"] say it is):
                   True if that downs it, False if it takes more (a piece of it goes)
    height(o)      (optional) how high its middle is above the surface, in world units: 1.5
                   if not given. Above CRASH_HIGH it can't crash into the sled
    HALF_W         (optional) its half-width along the wall, in world units: 1 if not given.
                   Bigger drones are hit, and hit the sled, that much further out
    half_w(o)      (optional) the same for drone o as it is now, instead (a chain's wagon,
                   turned, is wider)
    FLYING         (optional) True: it flies, clear of the ground and walls; only beams aimed
                   up (the Down key) can hit it. False if not given: it keeps to the ground or
                   a wall, and only straight beams (level, or lowered with Up) can hit it
    ARMOURED       True: shots glance off it, nothing downs it; the sled crashing into it
                   (or ramming through, boosting) calls hit(o), which should then make it
                   harmless, not to be met twice
    draw(r, o)     draws it, with the Renderer r
    SHADOW         (optional) its shadow on the surface under it, seen from above: a polygon
                   of (along the track, across) points in world units round its middle
                   (Renderer.shadow). A round one, a wisp's size, if not given
    shadow(r, o)   (optional) draws its shadow itself instead (several parts, or none for
                   now), with r.shadow; drawn just before draw(r, o)
    pieces(o, game)  (optional) for a drone long or in several parts (a chain's wagons): a
                   list of (z, piece), each piece drawn on its own, in the segment of its
                   z (its nearest point), so the walls and bulkheads nearer than it hide it
                   right; draw(r, o, piece) and shadow(r, o, piece) then draw one piece.
                   Listed farthest first: pieces in the same segment are drawn in that order
                   One piece, at o["z"], if not given
    PACKS          (optional) the patterns it comes in: {name: what the player sees}, the
                   first one "single" (one drone alone). Only "single" if not given
    MAIN_PACK, ALT_PACK, ALT_ODDS
                   (with PACKS) its two pack patterns: exactly one main and one
                   alternate, both in PACKS (checked below). A difficulty level gives the
                   alternate's chance (difficulty.py, edit_drones.py); ALT_ODDS, in percent,
                   is that chance where no level says (a new level, a pack placed without
                   one) and for the rating's 100. ALT_BEFORE (optional): the chance for
                   a level saved before the kind had patterns (ALT_ODDS if not given)
    pack_size(pattern, gate)
                   (optional) how many drones in a pack of that pattern, gate: the gates
                   passed so far (0 in a level), when no difficulty level says
    describe(pack) (optional) what a pack (its drones, as made) is, in words, for the drone
                   editor's preview; the stinger's ring words if not given
    rate(pattern, size, **extras)
                   (optional) how hard such a pack is (no unit, only compared): the drone
                   editor's difficulty rating
    EXTRAS         (optional) {name: what it does}: settings a difficulty level has for it
                   besides its pattern and sizes, given to pack(): chances (in %, given
                   as 0 .. 1), or numbers for those in COUNTS
    COUNTS, count_max(extra, size)
                   (optional) the EXTRAS that are numbers, from 0 to count_max for a pack
                   of that size (in a tube)
    size_for(spacing, track=None, z=0)
                   (optional) for packs sized by their levels' spacing: how many drones
                   a pack has with `spacing` metres between them, placed at depth z of
                   track (None: in a tube). Without it a level has no spacing (a chain's
                   packs are its wagons), only its alternate pattern's chance, if PACKS
    single(rng, **extras)
                   (optional) for a kind that comes alone but has EXTRAS: the settings for
                   new() of a lone drone at a difficulty level (extras as pack() has them)
    EXTRA_DEFAULTS (optional) {extra: value}: a new level's extras (0 where not given)
    EXTRA_MIN      (optional) {extra: value}: the least a number in COUNTS can be (0 where
                   not given; a chain has at least one pod)
    EXTRA_STEP, EXTRA_FMT
                   (optional) {extra: value}: how much the drone editor changes a number in
                   COUNTS a click (1 where not given; ten times that with Shift), and how it
                   shows it ("%d" where not given; a chain's max angle in degrees; or a function
                   of the number: a wisp's change time, in tenths, shown in seconds)
    pack(pattern, size, rng, **extras)
                   (optional) the members of a pack of that pattern and size: a list of
                   settings for new(), one per drone (where it goes in the pack, when it
                   comes...); extras: its EXTRAS' chances, drawn with rng

Every drone is a track object of kind "drone", with a "type" naming its module (none: a
wisp). Beams and crashes are the same for all (Game._shoot, Game._objects).

    wisp     met from the front, straight (stopping and backing away close in front of the sled)
             or swaying on the wall: the basic drone
    stinger  comes from behind, overtakes the sled (no crash, but it can be shot), then
             cuts across its way
    chain    pods in a line flying straight forward, scattering, or turning into a wall: a
             shot pops the nearest
    warden   can't be shot down: steer round it, or boost through it
    hauler   flies high (aim up to hit it), keeps ahead of the sled and drops mines
    mine     dropped by a hauler: lies on the surface, one shot
"""
from .. import difficulty
from ..geometry import disc
from . import chain, hauler, mine, stinger, warden, wisp

TYPES = {"wisp": wisp, "stinger": stinger, "chain": chain, "warden": warden, "hauler": hauler,
         "mine": mine}


def _check_packs(name, m):
    """A kind that comes in packs has exactly one main and one alternate pattern: two
    different patterns of its PACKS, besides "single", and the alternate's default chance."""
    if not hasattr(m, "PACKS"):
        return
    main, alt = getattr(m, "MAIN_PACK", None), getattr(m, "ALT_PACK", None)
    if main is None or alt is None or main == alt or "single" in (main, alt) \
            or not {main, alt} <= set(m.PACKS) or not 0 <= getattr(m, "ALT_ODDS", -1) <= 100:
        raise ValueError("drone %s: PACKS needs a MAIN_PACK and a different ALT_PACK among its "
                         "patterns (not \"single\"), and ALT_ODDS from 0 to 100" % name)


for _name, _m in TYPES.items():
    _check_packs(_name, _m)
CRASH_HIGH = 3.5                # a drone higher than this above the surface passes over the sled


def kind(o):
    """The module of drone o's type."""
    return TYPES[o.get("type", "wisp")]


def new(name, z, rng, **over):
    """A drone of type name at depth z."""
    o = {"kind": "drone", "type": name, "z": z, "a0": 0.0, "a": 0.0, "amp": 0.0, "w": 0.0, "ph": 0.0}
    TYPES[name].setup(o, rng)
    o.update(over)
    return o


def packs(name):
    """The pack patterns drone type name comes in, "single" (alone) first."""
    return tuple(getattr(TYPES[name], "PACKS", None) or ("single",))


def pack_blurb(name, pattern):
    """What the player sees of drone type name coming in that pattern."""
    return (getattr(TYPES[name], "PACKS", None) or {}).get(pattern, "")


def spawn(name, z, rng, pattern=None, size=None, gate=0, level=None, track=None):
    """The drones of a pack of type name at depth z, in that pattern; None: as the type's
    difficulty level at gate (the gates passed so far) draws it (difficulty.py), or else
    the alternate pattern with ALT_ODDS's chance and the main one otherwise, or alone if it
    has no packs (a level of a kind without packs is a lone drone too). size: how many drones in
    the pack; None: as the level draws it, or else as the type's pack_size says for gate.
    level: a difficulty level to draw the pack from instead of the one at gate. track: the
    track the pack is placed on (None: as in a tube), which a level's spacing sizes it for."""
    m = TYPES[name]
    extras = {}
    if pattern is None and level is None:
        level = difficulty.level(name, gate)
    if pattern is None and level is not None:   # (a lone drone's level is {})
        pattern, drawn, extras = difficulty.draw(name, level, rng, track, z)
        size = drawn if size is None else size
    if pattern is None and hasattr(m, "MAIN_PACK"):
        pattern = difficulty.pick(m, {"alternate": m.ALT_ODDS}, rng)
    if pattern in (None, "single") or pattern not in packs(name):
        lone = m.single(rng, **extras) if extras and hasattr(m, "single") else {}
        return [new(name, z, rng, **lone)]
    if size is None:
        size = m.pack_size(pattern, gate)
    return [new(name, z, rng, **member) for member in m.pack(pattern, max(1, int(size)), rng, **extras)]


def move(o, game, dt, pz):
    return kind(o).move(o, game, dt, pz)


def harmless(o):
    return kind(o).harmless(o)


def shootable(o):
    """True while beams can hit drone o (see shootable in the list above)."""
    f = getattr(kind(o), "shootable", None)
    return f(o) if f else not harmless(o)


def hit(o):
    return kind(o).hit(o)


def height(o):
    """How high drone o's middle is above the surface (world units)."""
    f = getattr(kind(o), "height", None)
    return f(o) if f else 1.5


def reach(o):
    """How much further out than a wisp drone o is hit, and hits the sled (world units)."""
    f = getattr(kind(o), "half_w", None)
    return (f(o) if f else getattr(kind(o), "HALF_W", 1.0)) - 1.0


def flying(o):
    """True if drone o flies (only beams aimed up hit it), False if it keeps to the ground or
    a wall (only straight beams hit it)."""
    return getattr(kind(o), "FLYING", False)


def armoured(o):
    return kind(o).ARMOURED


ROUND = disc(0.9)               # the shadow of a drone that gives none: a wisp's


def shadow(r, o, piece=None):
    """Drone o's shadow on the surface under it (see SHADOW and shadow in the list above);
    only piece's, for a drone in pieces."""
    m = kind(o)
    f = getattr(m, "shadow", None)
    if f:
        f(r, o) if piece is None else f(r, o, piece)
    else:
        r.shadow(o["z"], o["a"], getattr(m, "SHADOW", ROUND))


def pieces(o, game):
    """(z, piece) for each part of drone o drawn on its own (see pieces in the list above)."""
    f = getattr(kind(o), "pieces", None)
    return f(o, game) if f else [(o["z"], None)]


def draw(r, o, piece=None):
    if piece is None:
        kind(o).draw(r, o)
    else:
        kind(o).draw(r, o, piece)
