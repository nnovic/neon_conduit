"""The endless, procedurally generated track."""
import math
import random

from .config import (AIR_CHANCE, BOOST_CHANCE, BOOST_HW, FLOOR_HW, FLOOR_Y, GATE_SEGS, LINE_BEND, LINE_GAIN,
                     LINE_MAX, OPEN_CHANCE, OPEN_RUN, SEG, SLED_HW, STAR_BEND, STAR_EVERY, STAR_REACH,
                     START_PATTERN, START_STRAIGHT, TUNNEL_MIN, VOYAGE_GATES, LAP_OPEN_CHANCE, LAP_SECTION, LAP_TUNNEL_MIN, WIDE_CHANCE, WIDE_HW, WIDE_TAPER)
from . import difficulty, drones
from .geometry import floor_limit, lat_pos, snap
from .palette import PALETTES, kerb_cols
from .patterns import BY_NAME, PATTERNS
from .themes import THEMES, of_kind

LOOK_BITS = 32          # size of the random number that sets a track's decoration
# The drones of each run between two gates are as the Voyage plan says: so many packs of each
# kind (difficulty.packs), shuffled and spread evenly along the run (see _plan_run).
RUN_MARGIN = 6          # no pack closer than this many segments to either gate of its run
PACK_JITTER = 0.3       # each pack is shifted at random by up to this share of its room either way
PACK_REACH = 8          # a pack is placed once the track is built this many segments past it
                        # (the longest: a chain of 8 wagons, 31.5 units, reaches 7 beyond)


class Track:
    """Endless track: per-segment curvature, pitch and open/closed flag, plus the objects on it.

    Sections are generated on demand (see ensure) from the track's own rng, so a seed
    always gives the same course. Purely decorative choices (patterns, colours, themes,
    ground or air, door tilts) use separate generators and never disturb it; they are
    seeded with the stretch or door number plus the track's look (see __init__), so each
    new track also looks different.
    """

    def __init__(self, rng, intro=()):
        """intro: sections of (length, curvature, pitch) to follow the opening straight,
        with nothing on them, before the random track (the tutorial's course)."""
        self.rng = rng
        self._clear()
        # One draw that sets every decorative choice, so two races don't show the same
        # patterns, colours and outdoor runs in the same order (taken from the track's rng,
        # so a fixed seed still gives the same look).
        self.look = rng.getrandbits(LOOK_BITS)
        # The start: a long straight with nothing on it, in the first tunnel's own pattern.
        if START_PATTERN in BY_NAME:
            self.tube_styles[0] = START_PATTERN
        # No gate on the intro (the tutorial has no clock yet): the first one is the first
        # on the usual grid past its end.
        end = START_STRAIGHT + sum(n for n, _, _ in intro)
        self.next_gate = self.first_gate = max(GATE_SEGS, -(-end // GATE_SEGS) * GATE_SEGS)
        self._section(START_STRAIGHT, 0.0, 0.0, False, 0, empty=True)
        for n, c, p in intro:
            self._section(n, c, p, False, 0, empty=True)
        if intro:
            # The intro ends at a door, into a new stretch of tube (its own pattern and
            # colours): the real game.
            self.doors.add(len(self.curv))
            self.runs += 1
        self.drone_start = len(self.curv)   # the first drones come after the start and intro

    def _clear(self):
        """No track yet: every per-segment list empty, nothing on it."""
        self.curv = []
        self.pitch = []
        self.open = []             # outdoors, ground-level: a flat road between kerbs
        self.air = []              # outdoors, in the air: a see-through tube
        self.width = []            # floor half-width at the start of each segment
        self.stretch = []          # per segment: how many outdoor runs (and the tutorial's
                                   # door) come before it
        self.objects = []          # dicts: kind, z, a, ...
        self.door_angles = {}
        self.doors = set()         # doors in the tube that follow no outdoor run (see is_door)
        self.kerb_cols = {}
        self.tube_styles = {}
        self.no_star = set()       # segments whose star would overlap a boost pad
        self.runs = 0
        self.look = 0              # decoration seed (see __init__): 0 keeps a level's look fixed
        self.tube_start = 0        # where the current stretch of tube began
        self.next_gate = GATE_SEGS
        self.first_gate = GATE_SEGS    # the segment of Voyage's first gate (the others follow it
                                       # every GATE_SEGS)
        self.drone_start = 0       # the segment from which the random track brings drones
        self.next_run = 0          # the run between two gates (gates passed) to plan next...
        self.due = []              # ...the packs planned and not placed yet: (segment, kind),
                                   # in order along the track...
        self.pack_log = []         # ...and those placed: (kind, gates passed, depth placed)
        self.gates_placed = 0      # gates put on the track so far...
        self.last_gate = None      # ...and the segment of the last one, once all VOYAGE_GATES are
                                   # placed: past it, no more gates and no drones

    def gate_level(self, i):
        """How many of Voyage's gates are behind segment i: the difficulty (the Voyage plan's
        row) of the run it is in."""
        if i < self.first_gate:
            return 0
        return min(VOYAGE_GATES, (i - self.first_gate) // GATE_SEGS + 1)

    def gate_seg(self, n):
        """The segment of Voyage's gate n (from 1)."""
        return self.first_gate + (n - 1) * GATE_SEGS

    def ensure(self, seg_index, level=None):
        """Generate track up to segment seg_index, each stretch with the difficulty of the run
        it is in (gate_level: level is not needed, it is for a level's track)."""
        while len(self.curv) < seg_index:
            level = self.gate_level(len(self.curv))
            # Never two outdoor runs close together: at least TUNNEL_MIN segments of tube between
            # (fewer on the victory lap, where outdoor runs come more often).
            lap = self.past_last_gate(len(self.curv))
            least, chance = (LAP_TUNNEL_MIN, LAP_OPEN_CHANCE) if lap else (TUNNEL_MIN, OPEN_CHANCE)
            if len(self.curv) - self.tube_start >= least and self.rng.random() < chance:
                self._open_run(level)
            else:
                self._section(*self._shape(level), False, level)

    # ------------------------------------------------------------ queries
    def line(self, i):
        """Wall angle of the fast line in segment i: the outside of the bend."""
        c = self.curv[i]
        a = -math.copysign(min(LINE_MAX, LINE_GAIN * abs(c)), c)
        if self.open[i]:
            # Same distance from the middle, but on the flat and inside the kerbs.
            lim = self.width[i] - SLED_HW - 0.2
            a = math.atan(max(-lim, min(lim, lat_pos(a))) / FLOOR_Y)
        return a

    def bend(self, i):
        """0 on a straight, 1 in a proper bend."""
        return min(1.0, abs(self.curv[i]) / LINE_BEND)

    def has_star(self, i):
        """True where a hint star floats over the fast line at the start of segment i."""
        return (i % STAR_EVERY == 0 and self.bend(i) >= STAR_BEND and i not in self.no_star
                and not self.past_last_gate(i))         # none on the victory lap

    def hw_at(self, z):
        """Floor half-width at depth z."""
        f = z / SEG
        i = int(f)
        return self.width[i] + (self.width[i + 1] - self.width[i]) * (f - i)

    def outdoor(self, i):
        """True where segment i is outdoors: a ground-level road or an in-the-air tube."""
        return self.open[i] or self.air[i]

    def is_door(self, i):
        """True where a door closes off segment i: tube following an outdoor section, or the
        end of the intro."""
        return i in self.doors or (0 < i < len(self.open) and self.outdoor(i - 1) and not self.outdoor(i))

    def gate_glow(self, i):
        """True where the tube's walls glow white around a gate: the segments either side of
        each one, on the random track's fixed grid of gates."""
        return i % GATE_SEGS in (0, GATE_SEGS - 1) and (self.last_gate is None or i <= self.last_gate)

    def past_last_gate(self, i):
        """True from the segment of Voyage's last gate on: the victory lap, drone-free."""
        return self.last_gate is not None and i >= self.last_gate

    def door_angle(self, i):
        """Tilt of door i's split line: vertical, horizontal or either diagonal, picked at
        random once per door (and kept off the track's own rng)."""
        if i not in self.door_angles:
            self.door_angles[i] = random.Random(i + self.look).choice((0.0, 0.5, 0.25, 0.75)) * math.pi
        return self.door_angles[i]

    def tube_style(self, i):
        """Name of the wall pattern of tube segment i: one random pattern per stretch of tube."""
        run = self.stretch[i]
        if run not in self.tube_styles:
            self.tube_styles[run] = random.Random(run * 104729 + 7 + self.look).choice(PATTERNS).name
        return self.tube_styles[run]

    def zone(self, i):
        """Colour scheme (index into PALETTES) of segment i: the opening stretch always has
        the first, and the later ones follow in turn from a place set by the track's look,
        never the opening one's straight after it."""
        run = self.stretch[i]
        return run and run + self.look % (len(PALETTES) - 1)

    def outdoor_kind(self, i):
        """Kind of outdoor segment i: "ground" (a flat road) or "air" (a see-through tube)."""
        return "air" if self.air[i] else "ground"

    def outdoor_theme(self, i):
        """Name of the theme of the outdoor run that segment i belongs to: one random theme
        per run, from the themes of its kind, by their weights (kept off the track's own rng)."""
        names, weights = of_kind(self.outdoor_kind(i))
        return random.Random(self.stretch[i] * 7349 + 5 + self.look).choices(names, weights)[0]

    def kerb_col(self, i, band):
        """Kerb colour in open segment i, striped by band: the run's theme's pair, or else
        one random pair per open run."""
        run = self.stretch[i]
        if run not in self.kerb_cols:
            self.kerb_cols[run] = THEMES[self.outdoor_theme(i)].kerbs or kerb_cols(run + self.look)
        return self.kerb_cols[run][band & 1]

    # --------------------------------------------------------- generation
    def run_start(self, run):
        """Where the run with `run` gates passed begins: its last gate, or for the first,
        where drones start (past the opening straight and the tutorial)."""
        return max(self.drone_start, self.gate_seg(run) if run else 0)

    def _plan_run(self, run):
        """The packs of the run with `run` gates passed (from its last gate, or the start of
        the drones, to the next gate): of each kind the Voyage plan has there, as many as it
        says, shuffled and spread evenly along the run, each shifted a little at random
        within its share. They are placed as the track reaches them (_place_due)."""
        a = self.run_start(run) + RUN_MARGIN
        b = self.gate_seg(run + 1) - RUN_MARGIN
        kinds = [name for name in drones.TYPES if difficulty.level(name, run) is not None
                 for _ in range(difficulty.packs(name, run) or 0)]
        if not kinds or b <= a:
            return
        self.rng.shuffle(kinds)
        room = (b - a) / len(kinds)
        for k, name in enumerate(kinds):
            seg = a + room * (k + 0.5 + self.rng.uniform(-PACK_JITTER, PACK_JITTER))
            self.due.append((int(seg), name))

    def _place_due(self):
        """The planned packs on track now built, as far as they reach (PACK_REACH)."""
        rng = self.rng
        while self.due and self.due[0][0] + PACK_REACH < len(self.curv) - 2:
            seg, name = self.due.pop(0)
            level = self.gate_level(seg)
            z = seg * SEG
            self.objects.extend(drones.spawn(name, z, rng, gate=level, track=self))
            self.pack_log.append((name, level, z))

    def _shape(self, level):
        """Length, peak curvature and peak pitch of a new section."""
        rng = self.rng
        n = rng.randint(*LAP_SECTION) if self.past_last_gate(len(self.curv)) else rng.randint(24, 56)
        c = 0.0
        if rng.random() < 0.72:
            peak = min(0.55, 0.30 + 0.04 * level)
            c = rng.uniform(0.14, peak) * rng.choice((-1, 1))
        p = rng.uniform(-0.2, 0.2) if rng.random() < 0.5 else 0.0
        return n, c, p

    def _open_run(self, level):
        """Several outdoor sections back to back. Ground-level runs are a flat road, and
        some splay out to a wider floor; runs in the air are a see-through tube."""
        rng = self.rng
        self.runs += 1
        # Ground or air: picked off the track's own rng, so the course is the same either way.
        air = random.Random(self.runs * 7349 + 3 + self.look).random() < AIR_CHANCE
        shapes = [self._shape(level) for _ in range(rng.randint(*OPEN_RUN))]
        total = sum(n for n, _, _ in shapes)
        peak = rng.uniform(*WIDE_HW) if rng.random() < WIDE_CHANCE else FLOOR_HW
        widths = []
        for j in range(total):
            # Tube width where the run meets the tube, easing out to the peak and back.
            t = min(1.0, min(j, total - j) / WIDE_TAPER)
            widths.append(FLOOR_HW + (peak - FLOOR_HW) * t * t * (3 - 2 * t))
        j = 0
        for n, c, p in shapes:
            if air:
                self._section(n, c, p, False, level, air=True)
            else:
                self._section(n, c, p, True, level, widths=widths[j:j + n])
            j += n
        self.tube_start = len(self.curv)

    def _section(self, n, c, p, is_open, level, empty=False, widths=None, air=False):
        """n segments easing into and out of curvature c and pitch p, with boosts and drones."""
        rng = self.rng
        start = len(self.curv)
        for j in range(n):
            env = math.sin(math.pi * (j + 0.5) / n)
            self.curv.append(c * env)
            self.pitch.append(p * env)
            self.open.append(is_open)
            self.air.append(air)
            self.stretch.append(self.runs)
            self.width.append(widths[j] if widths else FLOOR_HW)
        # Checkpoint gates at fixed intervals, up to Voyage's last.
        while self.next_gate < start + n and self.last_gate is None:
            self.objects.append({"kind": "gate", "z": self.next_gate * SEG})
            self.gates_placed += 1
            if self.gates_placed >= VOYAGE_GATES:
                self.last_gate = self.next_gate
            self.next_gate += GATE_SEGS
        if empty:
            return

        n_boost = 1 if rng.random() < BOOST_CHANCE else 0
        if self.past_last_gate(start):
            n_boost = 0                                 # no boost pads on the victory lap
        # The drones: those the Voyage plan has for the runs this section reaches into (none
        # past the last gate: the victory lap)
        while self.next_run < VOYAGE_GATES and self.run_start(self.next_run) < start + n:
            self._plan_run(self.next_run)
            self.next_run += 1
        self._place_due()
        for j in rng.sample(range(3, n - 2), n_boost):
            z = (start + j) * SEG
            hw = min(self.width[start + j], self.width[start + j + 2])
            lim = floor_limit(BOOST_HW, hw)
            if abs(c) > 0.05:
                a = self.line(start + j)            # on the fast line
                if is_open:
                    a = max(-lim, min(lim, a))
            elif is_open:
                a = rng.uniform(-lim, lim)
            else:
                a = rng.uniform(-1.0, 1.0)
            self.objects.append({"kind": "boost", "z": z, "a": a if is_open else snap(a, BOOST_HW)})
            # Keep stars off the pad (it runs from z to z + 10).
            for k in range(int((z - STAR_REACH) // SEG), int((z + 10 + STAR_REACH) // SEG) + 1):
                self.no_star.add(k)
