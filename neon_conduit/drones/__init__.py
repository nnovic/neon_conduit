"""The kinds of drone. Each has a module of its own here, holding everything about it:

    UNLOCK         (gate, weight): the gate from which the random track brings it, and how
                   often after that, against the other kinds unlocked; None: never. Every
                   kind it brings has difficulty levels (difficulty.py) and comes where its
                   Voyage plan says instead: its UNLOCK gate is where its default plan starts
    setup(o, rng)  fills in a new drone of the kind (its sway, its starting state...)
    move(o, game, dt, pz)
                   moves it and returns True; or returns False to leave it to the moves all
                   drones share (forward at its speed, swaying on its sine: Game._objects)
    harmless(o)    True while it can't crash into the sled (nor be rammed by it)
    shootable(o)   (optional) True while beams can hit it: not harmless(o) if not given
                   (a stinger overtaking can be shot, though it can't crash into the sled)
    hit(o)         it is shot, rammed or crashed into (where o["z"], o["a"] say it is):
                   True if that downs it, False if it takes more (a piece of it goes)
    height(o)      (optional) how high its middle is above the surface, in world units: 1.5
                   if not given. Above CRASH_HIGH it can't crash into the sled
    HALF_W         (optional) its half-width along the wall, in world units: 1 if not given.
                   Bigger drones are hit, and hit the sled, that much further out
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
    PACKS          (optional) the patterns it comes in: {name: what the player sees}, the
                   first one "single" (one drone alone). Only "single" if not given
    PACK_ODDS      (optional) {pattern: weight}: how often the random track brings each,
                   unless difficulty levels say otherwise (difficulty.py, edit_drones.py)
    pack_size(pattern, gate)
                   (optional) how many drones in a pack of that pattern, gate: the gates
                   passed so far (0 in a level), when no difficulty level says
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
                   (with difficulty levels) how many drones a pack has with `spacing`
                   metres between them, placed at depth z of track (None: in a tube)
    pack(pattern, size, rng, **extras)
                   (optional) the members of a pack of that pattern and size: a list of
                   settings for new(), one per drone (where it goes in the pack, when it
                   comes...); extras: its EXTRAS' chances, drawn with rng

Every drone is a track object of kind "drone", with a "type" naming its module (none: a
wisp). Beams and crashes are the same for all (Game._shoot, Game._objects).

    wisp     met from the front, swaying on the wall: the basic drone
    stinger  comes from behind, overtakes the sled (no crash, but it can be shot), then
             cuts across its way
    chain    three pods in a line, flying straight forward: each shot pops the nearest one
    warden   can't be shot down: steer round it, or boost through it
    hauler   flies high (aim up to hit it), keeps ahead of the sled and drops mines
    mine     dropped by a hauler: lies on the surface, one shot
"""
from .. import difficulty
from ..geometry import disc
from . import chain, hauler, mine, stinger, warden, wisp

TYPES = {"wisp": wisp, "stinger": stinger, "chain": chain, "warden": warden, "hauler": hauler,
         "mine": mine}
CRASH_HIGH = 3.5                # a drone higher than this above the surface passes over the sled


def kind(o):
    """The module of drone o's type."""
    return TYPES[o.get("type", "wisp")]


def pick(rng, level):
    """A drone type for the random track at this gate (level, the gates passed): a kind with
    difficulty levels where its Voyage plan has one (difficulty.py), any other from its
    UNLOCK gate on; by their UNLOCK weights."""
    open_ = [(name, m.UNLOCK[1]) for name, m in TYPES.items() if m.UNLOCK and (
        difficulty.level(name, level) is not None if difficulty.planned(name) else level >= m.UNLOCK[0])]
    r = rng.uniform(0, sum(w for _, w in open_))
    for name, w in open_:
        r -= w
        if r <= 0:
            return name
    return open_[-1][0]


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
    picked at random with its PACK_ODDS, or alone if it has none (a level of a kind without
    packs is a lone drone too). size: how many drones in
    the pack; None: as the level draws it, or else as the type's pack_size says for gate.
    level: a difficulty level to draw the pack from instead of the one at gate. track: the
    track the pack is placed on (None: as in a tube), which a level's spacing sizes it for."""
    m = TYPES[name]
    odds = getattr(m, "PACK_ODDS", None)
    extras = {}
    if pattern is None:
        level = level or difficulty.level(name, gate)
    if pattern is None and level:
        pattern, drawn, extras = difficulty.draw(name, level, rng, track, z)
        size = drawn if size is None else size
    if pattern is None and odds:
        r = rng.uniform(0, sum(odds.values()))
        for pattern, w in odds.items():
            r -= w
            if r <= 0:
                break
    if pattern in (None, "single") or pattern not in packs(name):
        return [new(name, z, rng)]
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
    return getattr(kind(o), "HALF_W", 1.0) - 1.0


def flying(o):
    """True if drone o flies (only beams aimed up hit it), False if it keeps to the ground or
    a wall (only straight beams hit it)."""
    return getattr(kind(o), "FLYING", False)


def armoured(o):
    return kind(o).ARMOURED


ROUND = disc(0.9)               # the shadow of a drone that gives none: a wisp's


def shadow(r, o):
    """Drone o's shadow on the surface under it (see SHADOW and shadow in the list above)."""
    m = kind(o)
    f = getattr(m, "shadow", None)
    if f:
        f(r, o)
    else:
        r.shadow(o["z"], o["a"], getattr(m, "SHADOW", ROUND))


def draw(r, o):
    kind(o).draw(r, o)
