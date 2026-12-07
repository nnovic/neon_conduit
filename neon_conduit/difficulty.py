"""Difficulty levels of the drones on the random track (Voyage), and the Voyage plan of
which level each drone comes at, gate by gate. edit_drones.py sets what each level is,
edit_voyage.py (a calendar) when it comes; both are saved in difficulty.json:

    {
      "stinger": {
        "levels": [                         Level 1, Level 2... what a pack is at each
          {"pattern": "ring",               its pack pattern (one of the kind's PACK_ODDS)
           "min": 6, "max": 8,              its least and most drones
           "gap": 1,                        the kind's extras (its EXTRAS): numbers (its
                                            COUNTS, up to its count_max), or else chances in %
           "suicidal": 0},
          ...
        ],
        "voyage": [                         the plan: which level on which gates
          {"from": 2, "to": 40, "level": 1},
          {"from": 41, "to": 100, "level": 2}
        ]
      }
    }

The plan's rows are Voyage's gates, 1 to VOYAGE_GATES: row N is the run up to gate N (with
N - 1 gates passed). A level can be used on as many spans of gates as wanted; on a gate no
span covers, that kind of drone doesn't come at all. A pack at a level comes in the level's
pattern, with between min and max drones (both included). Each extra is given to the kind's pack(): a number for its
COUNTS (how many places from the sled's line a stinger ring's gap is, 0: none), else a
chance in percent (each stinger's to be suicidal).

Only kinds that come in packs (PACK_ODDS) have levels; the others come from their UNLOCK
gate on. Hand-made levels place their packs as they are and use none of this.
"""
import json
import os

from .config import DIFFICULTY_FILE, VOYAGE_GATES

SIZE_MAX = 24                   # the most drones a pack can have
ROWS = VOYAGE_GATES             # the plan's rows: Voyage's gates
SHAPE = ("pattern", "min", "max")   # a level's own settings; the rest are the kind's extras


def kinds():
    """The kinds of drone that have difficulty levels: those that come in packs."""
    from . import drones
    return [name for name, m in drones.TYPES.items() if getattr(m, "PACK_ODDS", None)]


def default_level(name):
    """A level for drone kind name: its first pattern, as its module sizes packs without levels."""
    from . import drones
    m = drones.TYPES[name]
    pattern = next(iter(m.PACK_ODDS))
    n = m.pack_size(pattern, 0)
    return {"pattern": pattern, "min": n, "max": n,
            **{e: 0 for e in getattr(m, "EXTRAS", {})}}


def counted(m, extra):
    """True if that extra of drone module m is a number (in its COUNTS), not a chance."""
    return extra in getattr(m, "COUNTS", ())


def extra_max(m, extra, lv):
    """The most that extra of drone module m can be at level lv: its count_max for a
    number, 100 for a chance in %."""
    return m.count_max(extra, lv["min"]) if counted(m, extra) else 100


def default_plan(name):
    """The plan of drone kind name without one: Level 1 from its UNLOCK gate on, as before
    there were plans (rows hold level numbers, 0: none)."""
    from . import drones
    unlock = (drones.TYPES[name].UNLOCK or (ROWS, 0))[0]
    return [1 if row >= unlock else 0 for row in range(ROWS)]   # row index = gates passed


def clean_level(name, lv):
    """Level lv of drone kind name with every setting there and in range. A level from
    before one pattern per level (several, each with its odds) keeps the likeliest."""
    from . import drones
    m = drones.TYPES[name]
    p = lv
    if "patterns" in lv:                            # the old format
        pats = [(pt, q) for pt, q in lv["patterns"].items() if pt in m.PACK_ODDS]
        pt, p = max(pats, key=lambda e: e[1].get("odds", 0)) if pats else (None, {})
        p = dict(p, pattern=pt)
    pattern = p.get("pattern") if p.get("pattern") in m.PACK_ODDS else next(iter(m.PACK_ODDS))
    lo = max(1, min(SIZE_MAX, int(p.get("min", m.pack_size(pattern, 0)))))
    hi = max(lo, min(SIZE_MAX, int(p.get("max", lo))))
    out = {"pattern": pattern, "min": lo, "max": hi}
    for extra in getattr(m, "EXTRAS", {}):
        v = int(lv.get(extra, 0))
        if counted(m, extra) and "pattern" not in lv:   # a chance in %, before counts: 1 if likely
            v = int(v >= 50)
        out[extra] = max(0, min(extra_max(m, extra, out), v))
    return out


def _entry(name, raw):
    """{"levels": [...], "plan": [level number or 0 per row]} from the file's raw entry for
    drone kind name (or None: its defaults). A file from before plans (a list of levels,
    each "from_gate" on) is read as the plan it meant."""
    if raw is None:
        return {"levels": [default_level(name)], "plan": default_plan(name)}
    if isinstance(raw, list):                       # the old format
        raw = sorted(raw, key=lambda lv: lv.get("from_gate", 0))
        unlock = default_plan(name).index(1) if 1 in default_plan(name) else ROWS
        plan = [0] * ROWS
        for n, lv in enumerate(raw, 1):
            for row in range(max(unlock, lv.get("from_gate", 0)), ROWS):
                plan[row] = n
        raw = {"levels": raw, "plan": plan}
    levels = [clean_level(name, lv) for lv in raw.get("levels", [])] or [default_level(name)]
    plan = raw.get("plan")
    if plan is None:
        plan = [0] * ROWS
        for span in raw.get("voyage", []):
            n = int(span.get("level", 0))
            for row in range(max(1, int(span.get("from", 1))), min(ROWS, int(span.get("to", ROWS))) + 1):
                plan[row - 1] = n
    plan = [n if 1 <= n <= len(levels) else 0 for n in (list(plan) + [0] * ROWS)[:ROWS]]
    return {"levels": levels, "plan": plan}


def spans(plan):
    """The plan's runs of one level: [(from row, to row, level)], rows 1 to ROWS, none for 0."""
    out, start = [], 0
    for row in range(1, ROWS + 1):
        if row == ROWS or plan[row] != plan[start]:
            if plan[start]:
                out.append((start + 1, row, plan[start]))
            start = row
    return out


def read(path=DIFFICULTY_FILE):
    """The file's raw contents ({} if there is none)."""
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def load(path=DIFFICULTY_FILE):
    """{kind: {"levels": [...], "plan": [...]}} from path, with defaults for kinds not there."""
    raw = read(path)
    return {name: _entry(name, raw.get(name)) for name in kinds()}


def save(data, path=DIFFICULTY_FILE, parts=("levels", "plan"), edits=()):
    """Write data to path. parts: what of it to write, the rest kept as the file has it, so
    the two editors (levels, plan) can be open side by side. edits: (kind, what, level
    number) of each level deleted or moved since the file was read, in order: the plan
    kept from the file follows them (see renumber)."""
    on_disk = load(path)
    for name, what, n in edits:
        if name in on_disk:
            renumber(on_disk[name], what, n)
    for name, entry in data.items():
        for part in parts:
            on_disk[name][part] = entry[part]
        n = len(on_disk[name]["levels"])
        on_disk[name]["plan"] = [k if k <= n else 0 for k in on_disk[name]["plan"]]
    out = {name: {"levels": e["levels"], "voyage": [{"from": a, "to": b, "level": n} for a, b, n in spans(e["plan"])]}
           for name, e in on_disk.items()}
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


def remove_level(entry, n):
    """Delete level n (from 1) of entry: the plan's rows at it go empty, those at later
    levels follow them down one number."""
    del entry["levels"][n - 1]
    entry["plan"] = [0 if k == n else k - 1 if k > n else k for k in entry["plan"]]


def swap_levels(entry, n):
    """Swap levels n and n + 1 (from 1) of entry: the plan's rows follow their levels."""
    lv = entry["levels"]
    lv[n - 1], lv[n] = lv[n], lv[n - 1]
    entry["plan"] = [n + 1 if k == n else n if k == n + 1 else k for k in entry["plan"]]


def renumber(entry, what, n):
    """Apply one of the drone editor's edits to entry: "remove" level n, or "swap" levels
    n and n + 1 (nothing if the entry has no such levels)."""
    if what == "remove" and n <= len(entry["levels"]):
        remove_level(entry, n)
    elif what == "swap" and n + 1 <= len(entry["levels"]):
        swap_levels(entry, n)


LEVELS = None                   # the levels and plans in use: loaded on first need, or the editors'


def use(data):
    """Make data the levels and plans the game uses (an editor's own)."""
    global LEVELS
    LEVELS = data


def _data():
    global LEVELS
    if LEVELS is None:
        LEVELS = load()
    return LEVELS


def planned(name):
    """True if drone kind name comes as a Voyage plan says (it has difficulty levels)."""
    return name in _data()


def level(name, gate):
    """The difficulty level of drone kind name with gate gates passed, as the plan says;
    None if it has no plan, or doesn't come there."""
    e = _data().get(name)
    if e is None or not 0 <= gate < ROWS or not e["plan"][gate]:
        return None
    return e["levels"][e["plan"][gate] - 1]


def summary(name, lv):
    """Level lv of drone kind name in a few words: its pattern, size and extras."""
    from . import drones
    m = drones.TYPES[name]
    size = "%d" % lv["min"] if lv["min"] == lv["max"] else "%d-%d" % (lv["min"], lv["max"])
    parts = ["%s %s" % (lv["pattern"], size)]
    parts += [("%s %d" if counted(m, k) else "%s %d%%") % (k, v) for k, v in extras(lv).items() if v]
    return ", ".join(parts)


def extras(lv):
    """Level lv's extras: {name: number, or chance in percent}."""
    return {k: v for k, v in lv.items() if k not in SHAPE}


def rating(name, lv):
    """How hard level lv of drone kind name is, on average over its packs: 100 is the kind's
    packs as they came before levels (its PACK_ODDS, sized by pack_size, no extras), 200
    twice as hard. From the kind's rate(pattern, size, **extras); None if it has none."""
    from . import drones
    m = drones.TYPES[name]
    if not hasattr(m, "rate"):
        return None
    chances = given(name, lv)
    sizes = range(lv["min"], lv["max"] + 1)
    mean = sum(m.rate(lv["pattern"], n, **chances) for n in sizes) / len(sizes)
    total = max(1e-9, sum(m.PACK_ODDS.values()))
    base = sum(w / total * m.rate(pt, m.pack_size(pt, 0)) for pt, w in m.PACK_ODDS.items())
    return 100.0 * mean / max(1e-9, base)


def draw(name, lv, rng):
    """A pack at level lv of drone kind name: (pattern, size, extras), the size between its
    min and max, extras as pack() takes them (see given)."""
    size = rng.randint(lv["min"], lv["max"])
    return lv["pattern"], size, given(name, lv)


def given(name, lv):
    """Level lv's extras as drone kind name's pack() takes them: numbers as they are,
    chances from percent to 0 .. 1."""
    from . import drones
    m = drones.TYPES[name]
    return {k: v if counted(m, k) else v / 100.0 for k, v in extras(lv).items()}
