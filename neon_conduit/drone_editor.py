"""Editor for the drones' difficulty levels on the random track (Voyage), with a live
preview of the packs a level brings.

    python3 edit_drones.py [difficulty-file]        (default: neon_conduit/difficulty.json)

On the left, the kinds of drone: each the random track brings has difficulty levels (the
mine, only dropped by haulers, has none). In the middle, the chosen kind's levels (Level 1,
Level 2...: when each comes in Voyage is planned with edit_voyage.py, a calendar) and the
settings of the chosen level: the chance of the kind's alternate pack pattern, 0 to 100 %
(each kind that comes in packs has one main pattern and one alternate), its spacing
(metres between neighbours: how many drones that makes, many round a tube, few across a
road), and the kind's extras (a ring's gap: how many places from the sled's line, up to half
the ring, 0 for none; aggressive stingers: a chance in percent), shared by both patterns. A
drone that comes alone has only its extras, if any (a wisp's widest swing, in percent of
the width: a road's between its kerbs, a tube's whole way round; its fastest swings a
minute). Each level is
rated (difficulty.rating: 100 for the packs as they came before levels; the two patterns'
ratings averaged by their chances) and compared with its neighbours. On the right, packs
drawn from that level (the alternate pattern as often as its chance) come at the sled, one
after the other.

    click - / +    change a setting (Shift: ten times as much); the wheel over it too
    Up / Down      the level before / after;  Shift+Up / Down  move the chosen level up / down,
                   asked first which gates it comes on in Voyage: S swap the gates too
                   (it takes the other level's, which takes its own), G keep its gates
    A              add a level (a copy of the chosen one, below it); Delete removes it
    R              a new pack in the preview;  T  the preview's surroundings: tube or ground
    Ctrl+Z         undo;  Ctrl+S  save;  Esc  quit (twice if there are unsaved changes)
"""
import copy
import os
import random
import sys

import pygame

from . import difficulty, drones
from .audio import Silent
from .config import DIFFICULTY_FILE, FLOOR_HW, PLAYER_D, SEG, WIDE_HW
from .editor import ACCENT, BG, DIM, LINE, PANEL, TEXT, WARN, Button
from .game import Controls, Game
from .level import Level, new_section
from .render import Renderer

W, H = 1280, 800
LIST_W = 220                    # the drone list's width, in pixels
LEVELS_X, LEVELS_W = 232, 396   # the levels and settings column
ROW_H = 26                      # height of one line of a list, in pixels
LEVEL_ROWS = 6                  # lines of the level list shown at once; more scroll
PREVIEW = pygame.Rect(640, 20, 628, 470)
STEP_BOX = 22                   # size of a - / + box, in pixels
PACK_AHEAD = 15.0               # a preview pack that waits for the sled (stingers, which then
                                # come from behind) is placed this far ahead of it (world units)...
MEET_AHEAD = 200.0              # ...one met from the front (wisps, chains...) this far, to be seen
                                # coming (the view reaches about 300)
PACK_MAX = 11.0                 # seconds before the preview brings the next pack, at the latest...
PACK_BEHIND = 40.0              # ...or once every drone of it is this far behind the sled
SURROUNDINGS = ("tube", "ground")
RELOAD_EVERY = 1.0              # seconds between looks at the file, for edit_voyage.py's saves
HARDER = (255, 120, 100)        # a level's rating where it is harder than the one it is compared with...
EASIER = (120, 220, 140)        # ...easier...
SAME = 3.0                      # ...or about the same: within this many percent


class Stepper:
    """A setting with a - and a + box: get() its value, put(v) to change it (from lo to hi,
    by step, ten times as much with Shift), shown by fmt."""

    def __init__(self, label, get, put, lo, hi, step=1, fmt="%d", note=None, enabled=True):
        self.label, self.get, self.put = label, get, put
        self.lo, self.hi, self.step, self.fmt = lo, hi, step, fmt
        self.note, self.enabled = note, enabled
        self.minus = self.plus = self.row = None

    def place(self, x, y, value_x):
        self.row = pygame.Rect(x, y, LEVELS_W - (x - LEVELS_X) - 8, ROW_H)
        self.minus = pygame.Rect(value_x, y + 2, STEP_BOX, STEP_BOX)
        self.plus = pygame.Rect(value_x + STEP_BOX + 52, y + 2, STEP_BOX, STEP_BOX)

    def nudge(self, d, big=False):
        if not self.enabled:
            return False
        v = max(self.lo, min(self.hi, self.get() + d * self.step * (10 if big else 1)))
        if v == self.get():
            return False
        self.put(v)
        return True


class _Road:
    """A stand-in track that is a ground-level road of half-width hw everywhere: for how
    many drones a spacing makes there."""

    def __init__(self, hw):
        self.open = [True]
        self.hw = hw

    def hw_at(self, z):
        return self.hw


class DroneEditor:
    def __init__(self, path=DIFFICULTY_FILE):
        pygame.init()
        pygame.display.set_caption("Neon Conduit - drone difficulty editor")
        self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 24)
        self.small = pygame.font.Font(None, 19)
        self.big = pygame.font.Font(None, 32)
        self.path = path
        self.levels = difficulty.load(path)
        self.edits = []                 # (kind, "insert" / "remove" / "swap", level number) since
                                        # the last save: the plan on disk is renumbered to match
        self.mtime = os.path.getmtime(path) if os.path.exists(path) else 0
        self.reload_t = 0.0
        self.kinds = list(drones.TYPES)
        self.editable = difficulty.kinds()
        self.kind = self.kinds.index(self.editable[0]) if self.editable else 0
        self.sel = 0                    # the chosen level of the chosen kind
        self.level_top = 0
        self.undo_stack = []
        self.dirty = False
        self.note, self.note_t = "", 0.0
        self.quit_armed = 0.0
        self.asking = None              # a move asked for (d: -1 up, 1 down), waiting for how
        self.ask_buttons = [            # its choices (placed as the question is drawn)
            Button((0, 0, 0, 30), "S:  swap the gates, too", lambda: self.answer("slots")),
            Button((0, 0, 0, 30), "G:  keep its gates", lambda: self.answer("gates")),
            Button((0, 0, 0, 30), "Cancel  (Esc)", lambda: self.answer(None)),
        ]
        self.where = 0                  # the preview's surroundings, in SURROUNDINGS
        self.packs_made = 0
        self.preview_surface = pygame.Surface(PREVIEW.size)
        self.renderer = Renderer(self.preview_surface)
        self.game = None
        self.pack = []
        self.caption = ""
        self.buttons = [
            Button((LEVELS_X, 0, 120, 26), "Add level", self.add_level, lambda: self.can_edit),
            Button((LEVELS_X + 128, 0, 120, 26), "Delete level", self.delete_level,
                   lambda: self.can_edit and len(self.cur_levels) > 1),
            Button((PREVIEW.x, PREVIEW.bottom + 44, 150, 28), "New pack  (R)", self.new_pack),
            Button((PREVIEW.x + 160, PREVIEW.bottom + 44, 220, 28),
                   lambda: "Surroundings: %s  (T)" % SURROUNDINGS[self.where], self.toggle_where),
            Button((PREVIEW.right - 110, PREVIEW.bottom + 44, 110, 28), "Save  (^S)", self.save,
                   lambda: self.dirty),
        ]
        self.new_pack()

    # ------------------------------------------------------------- levels
    @property
    def kind_name(self):
        return self.kinds[self.kind]

    @property
    def can_edit(self):
        return self.kind_name in self.levels

    @property
    def entry(self):
        """The chosen kind's levels and plan (None if it has no levels)."""
        return self.levels.get(self.kind_name)

    @property
    def cur_levels(self):
        return self.entry["levels"] if self.entry else []

    @property
    def cur(self):
        lv = self.cur_levels
        return lv[min(self.sel, len(lv) - 1)] if lv else None

    def change(self):
        """Call before every edit: remembers the state for undo."""
        self.undo_stack.append((copy.deepcopy(self.levels), self.kind, self.sel, list(self.edits)))
        del self.undo_stack[:-200]
        self.dirty = True

    def undo(self):
        if self.undo_stack:
            self.levels, self.kind, self.sel, self.edits = self.undo_stack.pop()
            self.dirty = True
            self.say("Undone")

    def say(self, msg, secs=3.0):
        self.note, self.note_t = msg, secs

    def select_kind(self, i):
        self.kind = i % len(self.kinds)
        self.sel = self.level_top = 0
        self.new_pack()

    def select_level(self, i):
        lv = self.cur_levels
        if not lv:
            return
        self.sel = max(0, min(len(lv) - 1, i))
        self.level_top = max(min(self.level_top, self.sel), self.sel - LEVEL_ROWS + 1)
        self.new_pack()

    def used_on(self, n):
        """Where level n (from 1) of the chosen kind is used in the Voyage plan, in words."""
        runs = [(a, b) for a, b, k in difficulty.spans(self.entry["plan"]) if k == n]
        if not runs:
            return "not used in Voyage"
        words = ["%d" % a if a == b else "%d-%d" % (a, b) for a, b in runs]
        return "gates " + ", ".join(words[:3]) + (" ..." if len(words) > 3 else "")

    def rating(self, i):
        """The difficulty rating of level i (from 0) of the chosen kind (100: its default
        level), or None."""
        return difficulty.rating(self.kind_name, self.cur_levels[i])

    def versus(self, i, j):
        """Level i against level j, in words and colour: '+45 %' if i is 45 % harder."""
        a, b = self.rating(i), self.rating(j)
        if a is None or b is None:
            return "", DIM
        d = 100.0 * (a / max(1e-9, b) - 1)
        if abs(d) < SAME:
            return "about the same", DIM
        return "%+d %%" % round(d), HARDER if d > 0 else EASIER

    def add_level(self):
        """A new level right below the chosen one, a copy of it, and chosen in its turn (not
        used in Voyage until the plan says so: edit_voyage.py). The levels after it go down
        one number; the plan's gates follow them."""
        self.change()
        n = self.sel + 2
        difficulty.insert_level(self.entry, n, copy.deepcopy(self.cur))
        self.edits.append((self.kind_name, "insert", n))
        self.select_level(n - 1)
        self.say("Level %d added: plan it with edit_voyage.py" % n)

    def delete_level(self):
        lv = self.cur_levels
        if len(lv) < 2:
            return
        self.change()
        n = self.sel + 1
        difficulty.remove_level(self.entry, n)
        self.edits.append((self.kind_name, "remove", n))
        self.select_level(min(self.sel, len(lv) - 1))
        self.say("Level %d deleted (and its gates in the plan emptied)" % n)

    def ask_move(self, d):
        """Shift+Up / Down: ask how to move the chosen level up (d = -1) or down (d = 1)."""
        if self.can_edit and 0 <= self.sel + d < len(self.cur_levels):
            self.asking = d

    def answer(self, how):
        """The answer to the move asked for: "gates", "slots" or None (cancelled)."""
        d, self.asking = self.asking, None
        if d is not None and how:
            self.move_level(d, how == "gates")

    def move_level(self, d, gates_follow=True):
        """Move the chosen level up (d = -1) or down (d = 1) the list, swapping it with its
        neighbour. gates_follow: the Voyage plan's gates go with their levels (each level
        keeps its gates, under its new number); else the two swap slots: the plan's gates stay
        with the numbers, so each level takes the other's gates."""
        i, j = self.sel, self.sel + d
        if not self.can_edit or not 0 <= j < len(self.cur_levels):
            return
        self.change()
        n = min(i, j) + 1
        if gates_follow:
            difficulty.swap_levels(self.entry, n)
            self.edits.append((self.kind_name, "swap", n))     # the plan on disk follows too
            words = "still on %s" % self.used_on(j + 1)
        else:                                       # the plan untouched, here and on disk
            lv = self.entry["levels"]
            lv[n - 1], lv[n] = lv[n], lv[n - 1]
            words = "now on %s, the other level's" % self.used_on(j + 1)
        self.select_level(j)
        self.say("Level %d is now Level %d (%s)" % (i + 1, j + 1, words))

    def gate_words(self, which):
        """While a move is asked: the gates in the Voyage plan of the level being moved
        (which 0) or of the one it trades places with (1), as now: "11-20", or "none"."""
        n = self.sel + 1 + (self.asking if which else 0)
        words = self.used_on(n)
        return words[len("gates "):] if words.startswith("gates ") else "none"

    def draw_question(self):
        """The question of a move asked for, over the level's settings: which gates the
        moved level comes on in Voyage, each choice under its button in plain numbers."""
        d = self.asking
        i, j = self.sel, self.sel + d
        box = pygame.Rect(LEVELS_X, 52 + LEVEL_ROWS * ROW_H + 40, LEVELS_W - 8, 214)
        pygame.draw.rect(self.screen, (28, 32, 56), box, border_radius=6)
        pygame.draw.rect(self.screen, ACCENT, box, 1, border_radius=6)
        self.text("Level %d moves %s: it becomes Level %d." % (i + 1, "up" if d < 0 else "down", j + 1),
                  (box.x + 12, box.y + 10))
        self.text("Which gates should it come on in Voyage?", (box.x + 12, box.y + 34), DIM,
                  font=self.small)
        mine, other = self.gate_words(0), self.gate_words(1)
        after = ("it comes on %s, the other level on %s" % (other, mine),
                 "it stays on %s, the other level on %s" % (mine, other), "")
        for k, b in enumerate(self.ask_buttons):
            b.rect = pygame.Rect(box.x + 12, box.y + 58 + k * 52, box.w - 24, 30)
            b.draw(self)
            if after[k]:
                self.text("... and " + after[k], (b.rect.x + 8, b.rect.bottom + 3), DIM, font=self.small)

    def sizes(self, m, lv):
        """How many drones a pack at level lv has, in words: in a tube, and on roads from the
        narrowest to the widest."""
        tube = m.size_for(lv["spacing"])
        road = sorted({m.size_for(lv["spacing"], _Road(hw)) for hw in (FLOOR_HW, WIDE_HW[1])})
        return "tube %d, road %s" % (tube, "-".join("%d" % n for n in road))

    def steppers(self):
        """The settings of the chosen level, down the column (Steppers): for a kind that
        comes in packs, its spacing; the kind's extras, the alternate pattern's chance among them."""
        lv = self.cur
        if lv is None:
            return []
        out = []

        def setter(d, key):
            def put(v):
                self.change()
                d[key] = v
            return put

        m = drones.TYPES[self.kind_name]

        def space(v):
            self.change()
            lv["spacing"] = v
            for extra in getattr(m, "COUNTS", ()):  # counts within what the ring allows
                lv[extra] = min(lv[extra], difficulty.extra_max(m, extra, lv))

        def chance(v):
            self.change()
            lv["alternate"] = v
            self.new_pack()                         # show the new chance straight away

        def extra(name):
            def put(v):
                setter(lv, name)(v)
                self.new_pack()                     # show it straight away (a wisp's swing...)
            return put

        if difficulty.spaced(m):                    # packs: their spacing
            out.append(Stepper("Spacing", lambda: lv["spacing"], space, *difficulty.SPACING, fmt="%d m",
                               note=self.sizes(m, lv)))
        for name, blurb in getattr(m, "EXTRAS", {}).items():
            label = name.replace("_", " ").capitalize()
            if difficulty.counted(m, name):         # a number, up to what the kind allows
                out.append(Stepper(label, lambda name=name: lv[name], extra(name),
                                   difficulty.extra_min(m, name), difficulty.extra_max(m, name, lv),
                                   getattr(m, "EXTRA_STEP", {}).get(name, 1),
                                   getattr(m, "EXTRA_FMT", {}).get(name, "%d"), note=blurb))
            else:                                   # in percent
                out.append(Stepper(label, lambda name=name: lv[name], extra(name),
                                   0, 100, 5, fmt="%d %%", note=blurb))
        if difficulty.patterned(m):
            # The alternate pattern's chance (else the main one), with the aggressive chance:
            # just above it, or last for a kind that has none.
            at = next((k for k, st in enumerate(out) if st.label == "Aggressive"), len(out))
            out.insert(at, Stepper("Alternate", lambda: lv["alternate"], chance, 0, 100, 5,
                                   fmt="%d %%", note="chance, else %s" % m.MAIN_PACK))
        return out

    def layout(self):
        """The settings placed on screen, one a row below the chosen level's rating."""
        y = 52 + LEVEL_ROWS * ROW_H + 50 + ROW_H + 8
        rows = self.steppers()
        for k, st in enumerate(rows):
            if k and st.label == "Alternate":       # it and the aggressive chance, apart from the rest
                y += 8
            st.place(LEVELS_X + 16, y, LEVELS_X + 132)
            y += ROW_H
        return rows

    # ----------------------------------------------------------- the file
    def save(self):
        """Save the levels; the Voyage plan stays as the file has it (edit_voyage.py's), but
        for the gates of levels deleted here, emptied."""
        difficulty.save(self.levels, self.path, parts=("levels",), edits=self.edits)
        if self.edits:
            # The plan on disk is renumbered now: undoing a move or deletion from before this
            # save would leave it out of step with the levels.
            self.undo_stack.clear()
        self.edits = []
        plans = difficulty.load(self.path)
        for name, e in self.levels.items():
            e["plan"], e["packs"] = plans[name]["plan"], plans[name]["packs"]
        self.mtime = os.path.getmtime(self.path)
        difficulty.use(self.levels)
        self.dirty = False
        self.say("Saved %s" % os.path.basename(self.path))

    def try_quit(self):
        if not self.dirty or self.quit_armed > 0:
            return True
        self.quit_armed = 2.0
        self.say("Unsaved changes: Esc again to quit without saving, Ctrl+S to save", 2.0)
        return False

    # ------------------------------------------------------------ preview
    def toggle_where(self):
        self.where = (self.where + 1) % len(SURROUNDINGS)
        self.new_pack()

    def new_pack(self):
        """A fresh run in the preview, a pack drawn from the chosen level ahead of the sled."""
        w = SURROUNDINGS[self.where]
        sections = [new_section(length=400, kind=w) for _ in range(3)]
        g = self.game = Game(None, Silent(), Level("preview", 999.0, sections, []))
        g.state = "play"
        g.cam_z = 20 * SEG - PLAYER_D
        g.prev_z = g.sled_z
        g.speed = g.max_speed
        g.flat = 0.0 if w == "tube" else 1.0
        g.theta = g.roll = g.omega = 0.0
        self.pack_t = 0.0
        self.pack, self.caption = [], ""
        if self.cur is None:
            return
        self.packs_made += 1
        def spawn(ahead):                   # (the same pack each time, wherever it goes)
            return drones.spawn(self.kind_name, g.sled_z + ahead, random.Random(self.packs_made),
                                level=self.cur, track=g.track)
        self.pack = spawn(PACK_AHEAD)
        if not any(o.get("phase") == "wait" for o in self.pack):   # met from the front
            self.pack = spawn(MEET_AHEAD)
        g.track.objects = list(self.pack)
        self.caption = self.describe(self.pack)

    def describe(self, pack):
        """What a pack is, in words: its pattern, size, gap, aggressive drones (or as the kind's
        own describe() says)."""
        if not pack:
            return ""
        own = getattr(drones.TYPES[self.kind_name], "describe", None)
        if own:
            return own(pack)
        o = pack[0]
        if o.get("slot") is None:
            return "one %s alone" % self.kind_name
        words = ["ring in turn" if any(m.get("delay", 0) > 0 for m in pack) else "ring",
                 "%d %s%s" % (len(pack), self.kind_name, "s" if len(pack) > 1 else "")]
        if o["ring"] > len(pack):
            empty = (set(range(o["ring"])) - {m["slot"] for m in pack}).pop()
            words.append("a gap %d away" % min(empty, o["ring"] - empty))
        mad = sum(1 for m in pack if m.get("aggressive"))
        if mad:
            words.append("%d aggressive" % mad)
        return ",  ".join(words)

    def reload_plans(self):
        """Pick up the Voyage plan as edit_voyage.py last saved it (where each level is used),
        keeping this editor's own levels and the deletions not saved yet."""
        if not os.path.exists(self.path) or os.path.getmtime(self.path) == self.mtime:
            return
        self.mtime = os.path.getmtime(self.path)
        fresh = difficulty.load(self.path)
        for name, what, n in self.edits:
            difficulty.renumber(fresh[name], what, n)
        for name, e in self.levels.items():
            e["plan"] = [k if k <= len(e["levels"]) else 0 for k in fresh[name]["plan"]]

    def step(self, dt):
        self.reload_t += dt
        if self.reload_t >= RELOAD_EVERY:
            self.reload_t = 0.0
            self.reload_plans()
        g = self.game
        g.update(dt, Controls(0, False))
        g.time_left = 999.0
        g.speed = max(g.speed, g.max_speed * 0.5)   # a crash slows it, but the show goes on
        self.pack_t += dt
        live = [o for o in g.track.objects if o.get("kind") == "drone"]
        behind = all(o.get("phase") != "wait" and o["z"] < g.sled_z - PACK_BEHIND for o in live)
        if self.pack_t > PACK_MAX or (self.pack and behind):
            self.new_pack()

    # ------------------------------------------------------------- input
    def on_key(self, ev):
        """Handle a key; True to quit."""
        ctrl = ev.mod & pygame.KMOD_CTRL
        if self.asking is not None:             # a move waiting for how: only its answers
            how = {pygame.K_g: "gates", pygame.K_s: "slots", pygame.K_ESCAPE: None}
            if ev.key in how:
                self.answer(how[ev.key])
            return False
        if ev.key == pygame.K_ESCAPE:
            return self.try_quit()
        if ctrl and ev.key == pygame.K_s:
            self.save()
        elif ctrl and ev.key == pygame.K_z:
            self.undo()
        elif ev.key in (pygame.K_UP, pygame.K_DOWN):
            d = -1 if ev.key == pygame.K_UP else 1
            if ev.mod & pygame.KMOD_SHIFT:      # Shift: move the chosen level itself (asked how)
                self.ask_move(d)
            else:
                self.select_level(self.sel + d)
        elif ev.key == pygame.K_a and self.can_edit:
            self.add_level()
        elif ev.key == pygame.K_DELETE and self.can_edit:
            self.delete_level()
        elif ev.key == pygame.K_r:
            self.new_pack()
        elif ev.key == pygame.K_t:
            self.toggle_where()
        return False

    def on_mouse_down(self, ev):
        pos = ev.pos
        if self.asking is not None:             # a move waiting for how: only its answers
            for b in self.ask_buttons:
                if ev.button == 1 and b.rect.collidepoint(pos):
                    b.action()
            return
        big = pygame.key.get_mods() & pygame.KMOD_SHIFT
        if ev.button in (4, 5):                     # the wheel: a setting, or the level list
            d = 1 if ev.button == 4 else -1
            for st in self.layout():
                if st.row.collidepoint(pos):
                    st.nudge(d, big)
                    return
            if self.levels_rect().collidepoint(pos):
                n = len(self.cur_levels)
                self.level_top = max(0, min(max(0, n - LEVEL_ROWS), self.level_top - d))
            return
        if ev.button != 1:
            return
        for b in self.buttons:
            if b.rect.collidepoint(pos) and b.enabled():
                b.action()
                return
        if pos[0] < LIST_W:
            i = (pos[1] - 52) // ROW_H
            if 0 <= i < len(self.kinds):
                self.select_kind(i)
            return
        if self.levels_rect().collidepoint(pos):
            self.select_level(self.level_top + (pos[1] - 52) // ROW_H)
            return
        for st in self.layout():
            if st.minus.collidepoint(pos):
                st.nudge(-1, big)
                return
            elif st.plus.collidepoint(pos):
                st.nudge(1, big)
                return

    def levels_rect(self):
        return pygame.Rect(LEVELS_X, 52, LEVELS_W - 8, LEVEL_ROWS * ROW_H)

    # -------------------------------------------------------------- draw
    def text(self, s, pos, col=TEXT, center=False, font=None):
        img = (font or self.font).render(s, True, col)
        r = img.get_rect(center=pos) if center else img.get_rect(topleft=pos)
        self.screen.blit(img, r)
        return r

    def draw(self):
        scr = self.screen
        scr.fill(BG)
        # The drone list.
        pygame.draw.rect(scr, PANEL, (0, 0, LIST_W, H))
        self.text("Drones", (16, 16), font=self.big)
        for i, name in enumerate(self.kinds):
            r = pygame.Rect(8, 52 + i * ROW_H, LIST_W - 16, ROW_H - 2)
            if i == self.kind:
                pygame.draw.rect(scr, (48, 54, 88), r, border_radius=4)
            on = name in self.levels
            self.text(name, (r.x + 8, r.y + 4), TEXT if on else DIM)
            if not on:
                self.text("not on its own", (r.right - 96, r.y + 6), DIM, font=self.small)
        # The levels of the chosen kind.
        x = LEVELS_X
        self.text("%s difficulty" % self.kind_name.capitalize(), (x, 16), font=self.big)
        lv = self.cur_levels
        if not lv:
            self.text("The random track doesn't bring this drone", (x, 60), DIM)
            self.text("on its own: it has no difficulty levels.", (x, 84), DIM)
        for i in range(self.level_top, min(len(lv), self.level_top + LEVEL_ROWS)):
            r = pygame.Rect(x, 52 + (i - self.level_top) * ROW_H, LEVELS_W - 8, ROW_H - 2)
            if i == self.sel:
                pygame.draw.rect(scr, (48, 54, 88), r, border_radius=4)
                pygame.draw.rect(scr, ACCENT, r, 1, border_radius=4)
            self.text("Level %d" % (i + 1), (r.x + 8, r.y + 4))
            self.text(self.used_on(i + 1), (r.x + 90, r.y + 4), DIM)
            # Its rating, and how it compares with the level above it.
            rate = self.rating(i)
            if rate is not None:
                img = self.font.render("%d" % round(rate), True, TEXT)
                self.screen.blit(img, img.get_rect(topright=(r.right - 106, r.y + 4)))
                if i > 0:
                    words, col = self.versus(i, i - 1)
                    img = self.small.render(words, True, col)
                    self.screen.blit(img, img.get_rect(topright=(r.right - 8, r.y + 6)))
        if len(lv) > LEVEL_ROWS:
            self.text("%d levels: the wheel scrolls" % len(lv), (x + 260, 52 + LEVEL_ROWS * ROW_H + 4),
                      DIM, font=self.small)
        by = 52 + LEVEL_ROWS * ROW_H + 10
        for b in self.buttons[:2]:
            b.rect.y = by
        # The chosen level's settings.
        if self.cur is not None:
            bottom = max([st.row.bottom for st in self.layout()] + [by + 70]) + 12
            pygame.draw.rect(scr, PANEL, (x, by + 34, LEVELS_W - 8, bottom - by - 34), border_radius=6)
            rate = self.rating(self.sel)
            if rate is not None:
                # How hard it is, against the levels just before and after it.
                r = self.text("Difficulty %d" % round(rate), (x + 8, by + 46), ACCENT)
                cx = r.right + 16
                for j in (self.sel - 1, self.sel + 1):
                    if 0 <= j < len(lv):
                        words, col = self.versus(self.sel, j)
                        cx = self.text("%s vs Level %d" % (words, j + 1) if "%" in words else
                                       "%s as Level %d" % (words, j + 1), (cx, by + 49), col,
                                       font=self.small).right + 14
        for st in self.layout():
            y = st.row.y
            self.text(st.label, (st.row.x, y + 4), TEXT if st.enabled else DIM)
            for box, sign in ((st.minus, "-"), (st.plus, "+")):
                pygame.draw.rect(scr, (36, 40, 66), box, border_radius=4)
                pygame.draw.rect(scr, LINE, box, 1, border_radius=4)
                self.text(sign, box.center, TEXT if st.enabled else DIM, center=True)
            v = (st.fmt(st.get()) if callable(st.fmt)    # (a kind's own way to show it)
                 else st.fmt if "%" not in st.fmt else st.fmt % st.get())
            self.text(v, ((st.minus.right + st.plus.left) // 2, y + 13), TEXT if st.enabled else DIM, center=True)
            if st.note:
                self.text(st.note, (st.plus.right + 10, y + 6), DIM, font=self.small)
        # The preview.
        self.renderer.draw(self.game)
        scr.blit(self.preview_surface, PREVIEW)
        pygame.draw.rect(scr, LINE, PREVIEW.inflate(2, 2), 1)
        if self.cur is not None:
            self.text("Level %d:  %s" % (self.sel + 1, self.caption or "-"), (PREVIEW.x, PREVIEW.bottom + 12))
        else:
            self.text("No difficulty levels for this drone", (PREVIEW.x, PREVIEW.bottom + 12), DIM)
        for b in self.buttons:
            b.draw(self)
        # What the keys do, and the last note.
        hints = ["Click - / + to change a setting (Shift: x10); the wheel too",
                 "Up / Down: level    Shift+Up / Down: move it (asked which gates it keeps)",
                 "A: add level    Delete: remove it    R: new pack    T: surroundings",
                 "Ctrl+Z: undo    Ctrl+S: save    Esc: quit"]
        for i, s in enumerate(hints):
            self.text(s, (PREVIEW.x, PREVIEW.bottom + 90 + i * 22), DIM, font=self.small)
        title = "%s%s" % (os.path.basename(self.path), "  (unsaved)" if self.dirty else "")
        self.text(title, (PREVIEW.x, H - 30), WARN if self.dirty else DIM)
        if self.note_t > 0:
            self.text(self.note, (PREVIEW.x + 260, H - 30), WARN)
        if self.asking is not None:
            self.draw_question()

    def run(self, frames=None, screenshot=None, script=None):
        """script: {frame: function(editor)} to drive it in tests."""
        count = 0
        while True:
            dt = 1 / 60 if frames else min(0.05, self.clock.tick(60) / 1000.0)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT and self.try_quit():
                    return
                if ev.type == pygame.KEYDOWN and self.on_key(ev):
                    return
                if ev.type == pygame.MOUSEBUTTONDOWN:
                    self.on_mouse_down(ev)
            if script and count in script:
                script[count](self)
            self.note_t -= dt
            self.quit_armed = max(0.0, self.quit_armed - dt)
            self.step(dt)
            self.draw()
            pygame.display.flip()
            count += 1
            if frames and count >= frames:
                if screenshot:
                    pygame.image.save(self.screen, screenshot)
                return


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DIFFICULTY_FILE
    try:
        editor = DroneEditor(path)
    except (OSError, ValueError) as e:
        sys.exit("Can't edit %s: %s" % (path, e))
    try:
        editor.run()
    finally:
        pygame.quit()
