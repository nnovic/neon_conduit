"""Difficulty levels of the drones on the random track (Voyage), as set in edit_drones.py and
saved in difficulty.json.

Each kind of drone that has them gets a list of levels, in gate order. The first level
holds from the start of the race; each one after it takes over from its own gate on:

    {
      "stinger": [
        {"from_gate": 0,                    the first level: always 0, from the start
         "patterns": {                      the pack patterns it comes in (the kind's PACK_ODDS)
            "ring":         {"odds": 50, "min": 6, "max": 6},
            "ring in turn": {"odds": 50, "min": 6, "max": 6}},
         "gap": 0,                          the kind's extras (its EXTRAS): chances, in %
         "suicidal": 0},
        {"from_gate": 10, ...},
        ...
      ]
    }

A pack at a level comes in one of the patterns, picked by their odds (weights: shares of
their total), with between min and max drones (both included). Each extra is a chance in
percent the kind's pack() is given (a stinger ring's gap, each stinger's chance to be
suicidal...). A kind without levels in the file comes as its module says (PACK_ODDS,
pack_size). Hand-made levels place their packs as they are and use none of this.
"""
import json
import os

from .config import DIFFICULTY_FILE

SIZE_MAX = 24                   # the most drones a pack can have


def kinds():
    """The kinds of drone that can have difficulty levels: those that come in packs."""
    from . import drones
    return [name for name, m in drones.TYPES.items() if getattr(m, "PACK_ODDS", None)]


def default_level(name):
    """A first level for drone kind name: as its module would bring packs without levels."""
    from . import drones
    m = drones.TYPES[name]
    pats = {}
    for pattern, odds in m.PACK_ODDS.items():
        n = m.pack_size(pattern, 0)
        pats[pattern] = {"odds": int(round(odds * 100 / max(1e-9, sum(m.PACK_ODDS.values())))), "min": n, "max": n}
    return {"from_gate": 0, "patterns": pats, **{e: 0 for e in getattr(m, "EXTRAS", {})}}


def _clean(name, lv):
    """Level lv of drone kind name with every setting there and in range."""
    from . import drones
    m = drones.TYPES[name]
    out = {"from_gate": max(0, int(lv.get("from_gate", 0))), "patterns": {}}
    for pattern in m.PACK_ODDS:
        p = lv.get("patterns", {}).get(pattern, {})
        lo = max(1, min(SIZE_MAX, int(p.get("min", 1))))
        hi = max(lo, min(SIZE_MAX, int(p.get("max", lo))))
        out["patterns"][pattern] = {"odds": max(0, min(100, int(p.get("odds", 0)))), "min": lo, "max": hi}
    for extra in getattr(m, "EXTRAS", {}):
        out[extra] = max(0, min(100, int(lv.get(extra, 0))))
    return out


def tidy(name, levels):
    """The levels of kind name cleaned and in gate order, the first one from the start."""
    levels = sorted((_clean(name, lv) for lv in levels), key=lambda lv: lv["from_gate"])
    if not levels:
        levels = [default_level(name)]
    levels[0]["from_gate"] = 0
    return levels


def load(path=DIFFICULTY_FILE):
    """{kind: [levels]} from path; a kind missing there (or no file) gets its default level."""
    data = {}
    if os.path.exists(path):
        with open(path) as f:
            data = json.load(f)
    return {name: tidy(name, data.get(name, [])) for name in kinds()}


def save(levels, path=DIFFICULTY_FILE):
    with open(path, "w") as f:
        json.dump(levels, f, indent=2)
        f.write("\n")


LEVELS = None                   # the levels in use: loaded on first need, or the editor's


def use(levels):
    """Make levels ({kind: [levels]}) the ones the game draws packs from (the editor's own)."""
    global LEVELS
    LEVELS = levels


def level(name, gate):
    """The difficulty level of drone kind name at gate (the gates passed so far): the last
    one whose from_gate is reached. None if the kind has none."""
    global LEVELS
    if LEVELS is None:
        LEVELS = load()
    found = None
    for lv in LEVELS.get(name, ()):
        if lv["from_gate"] <= gate:
            found = lv
    return found


def draw(lv, rng):
    """A pack at level lv: (pattern, size, extras), the pattern picked by its odds (the first
    one if they are all 0), the size between its min and max, extras {name: chance 0..1}."""
    pats = lv["patterns"]
    total = sum(p["odds"] for p in pats.values())
    pattern = next(iter(pats))
    if total > 0:
        r = rng.uniform(0, total)
        for pattern, p in pats.items():
            r -= p["odds"]
            if r <= 0:
                break
    p = pats[pattern]
    size = rng.randint(p["min"], p["max"])
    extras = {k: v / 100.0 for k, v in lv.items() if k not in ("from_gate", "patterns")}
    return pattern, size, extras
