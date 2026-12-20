"""Difficulty levels of the drones on the random track (Voyage), and the Voyage plan of
which level each drone comes at, gate by gate. edit_drones.py sets what each level is,
edit_voyage.py (a calendar) when it comes; both are saved in difficulty.json:

    {
      "stinger": {
        "levels": [                         Level 1, Level 2... what a pack is at each
          {"alternate": 30,                 the chance of the kind's alternate pack pattern
                                            (ALT_PACK), in percent; else its main one (MAIN_PACK)
           "spacing": 10,                   metres between neighbours: how many drones that
                                            makes depends on where the pack forms
           "gap": 1,                        the kind's extras (its EXTRAS): numbers (its
                                            COUNTS, up to its count_max), or else chances in %
           "aggressive": 0},
          ...
        ],
        "voyage": [                         the plan: which level on which gates...
          {"from": 2, "to": 40, "level": 1, "packs": 3},
          {"from": 41, "to": 100, "level": 2, "packs": 1}
        ]                                   ...and how many packs in the run to each gate
                                            ("packs", 1 to PACKS_TOP)
      }
    }

The plan's rows are Voyage's gates, 1 to VOYAGE_GATES: row N is the run up to gate N (with
N - 1 gates passed). A level can be used on as many spans of gates as wanted; on a gate no
span covers, that kind of drone doesn't come at all. A span's "packs" is exactly how many
packs of that kind (a ring of stingers, a lone wisp: each one pack) the random track brings
in the run to each of its gates: all the kinds' packs of a run are shuffled and spread
evenly along it (Track._plan_run). A pack at a level comes in the kind's alternate
pattern with the level's chance, else in its main one, as many drones as fit where it
forms with that spacing (the kind's size_for: a stinger ring round a tube, or across a
road). Each extra is given to the kind's pack() (or single(), for a kind that comes
alone): a number for its COUNTS (how many places from the sled's line a stinger ring's gap
is, 0: none; a wisp's fastest swings a minute), else in percent (each stinger's chance to be
aggressive; a wisp's widest swing, of the section's width).

Every kind the random track brings (its UNLOCK not None: all but the mine) has levels. One
that doesn't come in packs (no MAIN_PACK) is a lone drone at each, with only its extras
if it has any ({"swing": 15, "swing_speed": 24} for a wisp), else nothing: {}.
A kind's Level 1 and the plan from its UNLOCK gate on, the defaults, are the kind as it came
before levels. Levels from older files (one "pattern", or "odds" for each pattern) are read
as the alternate pattern's chance they come to. Hand-made levels place their packs as they
are and use none of this.
"""
import json
import os

from .config import DIFFICULTY_FILE, VOYAGE_GATES

SPACING = (3, 40)               # the closest and widest spacing a level can set (metres)
ROWS = VOYAGE_GATES             # the plan's rows: Voyage's gates
PACKS_TOP = 20                  # the most packs a gate a block can have...
PACKS_NEW = 2                   # ...and what a new one has (and a span from before counts, without
                                # "packs"; an old "max" is taken as its count)
SHAPE = ("alternate", "spacing")   # a level's own settings; the rest are the kind's extras


def kinds():
    """The kinds of drone that have difficulty levels: all those the random track brings."""
    from . import drones
    return [name for name, m in drones.TYPES.items() if m.UNLOCK]


def spaced(m):
    """True if levels of drone module m have a spacing (it comes in packs sized by it)."""
    return hasattr(m, "size_for")


def patterned(m):
    """True if levels of drone module m have a pattern to pick (a main and an alternate):
    all that come in packs, spaced or not (a chain: a train, or one that scatters)."""
    return hasattr(m, "MAIN_PACK")


def default_level(name):
    """A level for drone kind name: its alternate pattern as often as ALT_ODDS says, spaced
    as its module sizes packs without levels (in a tube); a lone drone for a kind without
    packs. Its extras as EXTRA_DEFAULTS has them (0 if not there)."""
    from . import drones
    m = drones.TYPES[name]
    ex = {e: extra_default(m, e) for e in getattr(m, "EXTRAS", {})}
    if not spaced(m):
        return {"alternate": m.ALT_ODDS, **ex} if patterned(m) else ex
    return {"alternate": m.ALT_ODDS, "spacing": spacing_of(m.pack_size(m.MAIN_PACK, 0)), **ex}


OLD_NAMES = {"aggressive": "suicidal"}   # extras renamed since: read from files that have them
                                         # under their old name


def _extra(lv, m, extra):
    """Level lv's value for that extra of drone module m, as a file has it: under its name,
    or its old one (OLD_NAMES), or else a new level's."""
    return lv.get(extra, lv.get(OLD_NAMES.get(extra), extra_default(m, extra)))


def extra_default(m, extra):
    """A new level's value for that extra of drone module m (its EXTRA_DEFAULTS, else 0)."""
    return getattr(m, "EXTRA_DEFAULTS", {}).get(extra, 0)


def odds(m, lv):
    """Level lv of drone module m: {pattern: chance in percent}, main then alternate
    ({"single": 100} for a kind without packs)."""
    if not hasattr(m, "MAIN_PACK"):
        return {"single": 100}
    alt = lv.get("alternate", 0)
    return {m.MAIN_PACK: 100 - alt, m.ALT_PACK: alt}


def pick(m, lv, rng):
    """A pattern for a pack at level lv of drone module m: the alternate one with the
    level's chance, else the main one."""
    if not hasattr(m, "MAIN_PACK"):
        return "single"
    return m.ALT_PACK if rng.random() * 100 < lv.get("alternate", 0) else m.MAIN_PACK


def spacing_of(size):
    """The spacing (whole metres) that makes a ring of that size round a tube."""
    from .geometry import PERIMETER
    return max(SPACING[0], min(SPACING[1], int(round(PERIMETER / max(1, size)))))


def tube_size(m, lv):
    """How many drones a pack at level lv of drone module m has in a tube."""
    return m.size_for(lv["spacing"]) if spaced(m) else 1


def counted(m, extra):
    """True if that extra of drone module m is a number (in its COUNTS), not a chance."""
    return extra in getattr(m, "COUNTS", ())


def extra_min(m, extra):
    """The least that extra of drone module m can be (its EXTRA_MIN, else 0)."""
    return getattr(m, "EXTRA_MIN", {}).get(extra, 0)


def extra_max(m, extra, lv):
    """The most that extra of drone module m can be at level lv: its count_max for a
    number, 100 for a chance in %."""
    return m.count_max(extra, tube_size(m, lv)) if counted(m, extra) else 100


def default_plan(name):
    """The plan of drone kind name without one: Level 1 from its UNLOCK gate on, as before
    there were plans (rows hold level numbers, 0: none)."""
    from . import drones
    unlock = (drones.TYPES[name].UNLOCK or (ROWS, 0))[0]
    return [1 if row >= unlock else 0 for row in range(ROWS)]   # row index = gates passed


def clean_level(name, lv):
    """Level lv of drone kind name with every setting there and in range. From older files:
    a level with odds for each pattern, or one pattern, or several patterns each with its
    odds and settings (the oldest), keeps the alternate pattern's chance (100 % if it was
    its one pattern; 0 % for a pattern no longer the kind's) and the main one's settings."""
    from . import drones
    m = drones.TYPES[name]
    if not spaced(m):                               # a lone drone: its extras, if any...
        out = {e: max(extra_min(m, e), min(extra_max(m, e, {}), int(_extra(lv, m, e))))
               for e in getattr(m, "EXTRAS", {})}
        if patterned(m):                            # ...and its alternate pattern's chance
            # (a level saved before the kind had patterns: as it came then, ALT_BEFORE)
            before = getattr(m, "ALT_BEFORE", m.ALT_ODDS)
            out = {"alternate": max(0, min(100, int(lv.get("alternate", before)))), **out}
        return out
    main, alt = m.MAIN_PACK, m.ALT_PACK
    p = lv
    if "alternate" in lv:
        chance = lv["alternate"]
    elif "odds" in lv:                              # odds for each pattern
        total = sum(max(0, v) for v in lv["odds"].values() if v) or 1
        chance = 100.0 * max(0, lv["odds"].get(alt, 0)) / total
    elif "patterns" in lv:                          # the oldest format
        pats = {pt: q for pt, q in lv["patterns"].items()}
        total = sum(q.get("odds", 0) for q in pats.values()) or 1
        chance = 100.0 * pats.get(alt, {}).get("odds", 0) / total
        p = pats.get(main) or pats.get(alt) or {}
    else:                                           # one pattern per level
        chance = 100 if lv.get("pattern") == alt else 0
    if "spacing" in p:
        spacing = int(p["spacing"])
    else:                                           # from before spacings: least and most drones
        lo = int(p.get("min", m.pack_size(main, 0)))
        spacing = spacing_of((lo + int(p.get("max", lo))) / 2)
    out = {"alternate": max(0, min(100, int(round(chance)))),
           "spacing": max(SPACING[0], min(SPACING[1], spacing))}
    for extra in getattr(m, "EXTRAS", {}):
        v = int(_extra(lv, m, extra))
        if counted(m, extra) and "patterns" in lv:      # a chance in %, before counts: 1 if likely
            v = int(v >= 50)
        out[extra] = max(extra_min(m, extra), min(extra_max(m, extra, out), v))
    return out


def _entry(name, raw):
    """{"levels": [...], "plan": [level number or 0 per row], "packs": [packs a gate per
    row, 1 to PACKS_TOP]} from the file's raw entry for
    drone kind name (or None: its defaults). A file from before plans (a list of levels,
    each "from_gate" on) is read as the plan it meant."""
    if raw is None:
        return {"levels": [default_level(name)], "plan": default_plan(name), "packs": [PACKS_NEW] * ROWS}
    if isinstance(raw, list):                       # the old format
        raw = sorted(raw, key=lambda lv: lv.get("from_gate", 0))
        unlock = default_plan(name).index(1) if 1 in default_plan(name) else ROWS
        plan = [0] * ROWS
        for n, lv in enumerate(raw, 1):
            for row in range(max(unlock, lv.get("from_gate", 0)), ROWS):
                plan[row] = n
        raw = {"levels": raw, "plan": plan}
    levels = [clean_level(name, lv) for lv in raw.get("levels", [])] or [default_level(name)]
    plan, most = raw.get("plan"), raw.get("packs")
    if plan is None:
        plan, most = [0] * ROWS, [None] * ROWS
        for span in raw.get("voyage", []):
            n, m = int(span.get("level", 0)), span.get("packs", span.get("max"))
            for row in range(max(1, int(span.get("from", 1))), min(ROWS, int(span.get("to", ROWS))) + 1):
                plan[row - 1], most[row - 1] = n, m
    plan = [n if 1 <= n <= len(levels) else 0 for n in (list(plan) + [0] * ROWS)[:ROWS]]
    most = [clean_packs(m) for m in (list(most or []) + [None] * ROWS)[:ROWS]]
    return {"levels": levels, "plan": plan, "packs": most}


def clean_packs(m):
    """A number of packs a gate in range: 1 to PACKS_TOP (PACKS_NEW if none is given)."""
    return PACKS_NEW if m is None else max(1, min(PACKS_TOP, int(m)))


def spans(plan, most=None):
    """The plan's runs of one level (and, given most, of one number of packs a gate too):
    [(from row, to row, level)], rows 1 to ROWS, none for 0; with most, [(from, to, level,
    packs)]."""
    key = (lambda r: plan[r]) if most is None else (lambda r: (plan[r], most[r]))
    out, start = [], 0
    for row in range(1, ROWS + 1):
        if row == ROWS or key(row) != key(start):
            if plan[start]:
                out.append((start + 1, row, plan[start]) + (() if most is None else (most[start],)))
            start = row
    return out


def span_json(a, b, n, m):
    """A span of the plan as the file has it."""
    return {"from": a, "to": b, "level": n, "packs": m}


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
            if part == "plan" and "packs" in entry:      # the plan's limits go with it
                on_disk[name]["packs"] = entry["packs"]
        n = len(on_disk[name]["levels"])
        on_disk[name]["plan"] = [k if k <= n else 0 for k in on_disk[name]["plan"]]
    out = {name: {"levels": e["levels"], "voyage": [span_json(*sp) for sp in spans(e["plan"], e["packs"])]}
           for name, e in on_disk.items()}
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


def remove_level(entry, n):
    """Delete level n (from 1) of entry: the plan's rows at it go empty, those at later
    levels follow them down one number."""
    del entry["levels"][n - 1]
    entry["plan"] = [0 if k == n else k - 1 if k > n else k for k in entry["plan"]]


def insert_level(entry, n, lv):
    """Put level lv in as level n (from 1) of entry: the plan's rows at level n or later
    follow theirs up one number (the new level is on no gates)."""
    entry["levels"].insert(n - 1, lv)
    entry["plan"] = [k + 1 if k >= n else k for k in entry["plan"]]


def swap_levels(entry, n):
    """Swap levels n and n + 1 (from 1) of entry: the plan's rows follow their levels."""
    lv = entry["levels"]
    lv[n - 1], lv[n] = lv[n], lv[n - 1]
    entry["plan"] = [n + 1 if k == n else n if k == n + 1 else k for k in entry["plan"]]


def renumber(entry, what, n):
    """Apply one of the drone editor's edits to entry: "remove" level n, "insert" one as
    level n (a stand-in: the editor saves its own), or "swap" levels n and n + 1 (nothing
    if the entry has no such levels)."""
    if what == "insert" and n <= len(entry["levels"]) + 1:
        insert_level(entry, n, dict(entry["levels"][max(0, n - 2)]))
    elif what == "remove" and n <= len(entry["levels"]):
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


def packs(name, gate):
    """How many packs of drone kind name the random track brings in the run to a gate, with
    gate gates passed, as the plan says (None for a kind with no plan: the mine; the plan
    may have it not come there at all: see level)."""
    e = _data().get(name)
    if e is None or not 0 <= gate < ROWS:
        return None
    return (e.get("packs") or [PACKS_NEW] * ROWS)[gate]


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
    """Level lv of drone kind name in a few words: its patterns ("ring", or with the
    alternate's chance, "ring, 30 % ring in turn"), spacing and extras."""
    from . import drones
    m = drones.TYPES[name]
    if patterned(m):
        alt = lv["alternate"]
        pats = m.MAIN_PACK if alt == 0 else m.ALT_PACK if alt == 100 else \
            "%s, %d %% %s" % (m.MAIN_PACK, alt, m.ALT_PACK)
        parts = ["%s, %d m" % (pats, lv["spacing"])] if spaced(m) else [pats]
    else:
        parts = ["alone"]
    parts += [("%s %d" if counted(m, k) else "%s %d%%") % (k.replace("_", " "), v)
              for k, v in extras(lv).items() if v]
    return ", ".join(parts)


def extras(lv):
    """Level lv's extras: {name: number, or chance in percent}."""
    return {k: v for k, v in lv.items() if k not in SHAPE}


def rating(name, lv):
    """How hard level lv of drone kind name is, as its packs come in a tube: 100 is the kind's
    packs as they came before levels (its ALT_ODDS, sized by pack_size, no extras), 200
    twice as hard. From the kind's rate(pattern, size, **extras) for its main and alternate
    patterns, averaged by their chances; None if it has none."""
    from . import drones
    m = drones.TYPES[name]
    if not hasattr(m, "rate"):
        return None
    size, ex = tube_size(m, lv), given(name, lv)
    mean = sum(w / 100 * m.rate(pt, size, **ex) for pt, w in odds(m, lv).items() if w)
    base = sum(w / 100 * m.rate(pt, m.pack_size(pt, 0))
               for pt, w in odds(m, {"alternate": m.ALT_ODDS}).items() if w)
    return 100.0 * mean / max(1e-9, base)


def draw(name, lv, rng, track=None, z=0.0):
    """A pack at level lv of drone kind name, at depth z of track (None: in a tube):
    (pattern, size, extras), the pattern drawn with rng (see pick), as many drones
    as the spacing fits there, extras as pack() takes them (see given)."""
    from . import drones
    m = drones.TYPES[name]
    size = m.size_for(lv["spacing"], track, z) if spaced(m) else 1
    return pick(m, lv, rng), size, given(name, lv)


def given(name, lv):
    """Level lv's extras as drone kind name's pack() takes them: numbers as they are,
    chances from percent to 0 .. 1."""
    from . import drones
    m = drones.TYPES[name]
    return {k: v if counted(m, k) else v / 100.0 for k, v in extras(lv).items()}
