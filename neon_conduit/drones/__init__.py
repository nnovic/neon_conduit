"""The kinds of drone. Each has a module of its own here, holding everything about it:

    UNLOCK         (gate, weight): the gate from which the random track brings it, and how
                   often after that, against the other kinds unlocked
    setup(o, rng)  fills in a new drone of the kind (its sway, its starting state...)
    move(o, game, dt, pz)
                   moves it and returns True; or returns False to leave it to the moves all
                   drones share (forward at its speed, swaying on its sine: Game._objects)
    harmless(o)    True while it can neither hit the sled nor be hit
    hit(o)         it is shot, rammed or crashed into (where o["z"], o["a"] say it is):
                   True if that downs it, False if it takes more (a piece of it goes)
    draw(r, o)     draws it, with the Renderer r

Every drone is a track object of kind "drone", with a "type" naming its module (none: a
wisp). Shots, crashes and the lock-on are the same for all (Game._objects).

    wisp     met from the front, swaying on the wall: the basic drone
    stinger  comes from behind, overtakes the sled out of reach, then cuts across its way
    chain    three pods in a line, flying straight forward: each shot pops the nearest one
"""
from . import chain, stinger, wisp

TYPES = {"wisp": wisp, "stinger": stinger, "chain": chain}


def kind(o):
    """The module of drone o's type."""
    return TYPES[o.get("type", "wisp")]


def pick(rng, level):
    """A drone type for the random track at this gate (level)."""
    open_ = [(name, m.UNLOCK[1]) for name, m in TYPES.items() if level >= m.UNLOCK[0]]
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


def move(o, game, dt, pz):
    return kind(o).move(o, game, dt, pz)


def harmless(o):
    return kind(o).harmless(o)


def hit(o):
    return kind(o).hit(o)


def draw(r, o):
    kind(o).draw(r, o)
