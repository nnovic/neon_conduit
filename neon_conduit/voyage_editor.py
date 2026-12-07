"""The Voyage planner: a calendar of which difficulty level each drone comes at, gate by gate.

    python3 edit_voyage.py [difficulty-file]        (default: neon_conduit/difficulty.json)

Laid out like a week in a calendar: a column for each kind of drone, and down the page,
instead of the hours, Voyage's gates from 1 to 100 (the row of gate N is the run up to it).
A block in a column is a span of gates at one of that drone's difficulty levels, as defined
in edit_drones.py; where no block is, that drone doesn't come. Drones without levels (no
packs yet) come from a fixed gate on, shown greyed. Like a calendar's hours, the gates have
their times: when each is reached at the pace Voyage's clock asks for (the time each gate
gives is the next run at that pace), from the start line (the tutorial left out); the
header gives the whole Voyage's, and at plain cruising speed for comparison.

    drag in an empty part of a column      a new block, at the level chosen at the top
    drag a block / its top or bottom edge  move it / stretch it (it overwrites what it covers)
    click a block, then 1 to 9 or a level at the top   change its level
    right-click a block, or Delete         remove it
    wheel                                  scroll;  Ctrl+wheel, + / -  zoom;  0  the whole Voyage
    Ctrl+Z  undo;  Ctrl+S  save;  Esc  quit (twice if there are unsaved changes)

It saves only the plan: the levels themselves stay as edit_drones.py saved them, and the
planner picks up their changes as that editor saves them.
"""
import copy
import os
import sys

import pygame

from . import difficulty, drones
from .config import DIFFICULTY_FILE
from .config import GATE_SEGS, SEG
from .editor import BG, DIM, LINE, PANEL, TEXT, WARN
from .game import cruise_speed, run_time

W, H = 1280, 800
GUTTER = 118                    # the gates' labels and times, left of the grid (pixels)
TOP = 112                       # top of the grid: the header is above it...
BOTTOM = 36                     # ...and the status line below it
EDGE = 5                        # pixels from a block's top or bottom edge that stretch it
ZOOMS = (0.0, 10, 16, 24, 34)   # row heights to zoom through (pixels; 0: the whole Voyage)
# One colour per level, as a calendar colours its kinds of event (then round again).
LEVEL_COLS = ((70, 130, 255), (60, 190, 110), (255, 160, 40), (225, 70, 150), (150, 100, 255),
              (40, 190, 210), (235, 85, 65), (190, 190, 70), (120, 140, 160))
RELOAD_EVERY = 1.0              # seconds between looks at the file, for edit_drones.py's saves


def clock(secs):
    """secs as minutes and seconds, like 12:05 (hours too past one: 1:02:05)."""
    m, s = divmod(int(round(secs)), 60)
    h, m = divmod(m, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def level_col(n):
    return LEVEL_COLS[(n - 1) % len(LEVEL_COLS)]


class VoyageEditor:
    def __init__(self, path=DIFFICULTY_FILE):
        pygame.init()
        pygame.display.set_caption("Neon Conduit - Voyage planner")
        self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 24)
        self.small = pygame.font.Font(None, 19)
        self.big = pygame.font.Font(None, 32)
        self.path = path
        self.data = difficulty.load(path)
        self.mtime = os.path.getmtime(path) if os.path.exists(path) else 0
        self.reload_t = 0.0
        # A column per drone the random track brings: those with levels, and the others it
        # brings from a gate on (not the mine: only haulers drop them).
        self.kinds = [k for k, m in drones.TYPES.items() if k in self.data or m.UNLOCK]
        self.col = next((i for i, k in enumerate(self.kinds) if k in self.data), 0)
        self.brush = {k: 1 for k in self.data}  # the level a new block gets, per drone
        self.sel = None                 # the chosen block: (kind, first row, last row), rows from 0
        self.drag = None                # a block being made, moved or stretched
        self.zoom = 0
        self.top_row = 0.0              # the first row shown, zoomed in
        self.undo_stack = []
        self.dirty = False
        self.note, self.note_t = "", 0.0
        self.quit_armed = 0.0
        # When each gate is reached from the start line: at the clock's pace, and at plain
        # cruising speed (seconds; row N: gate N + 1).
        runs = [run_time(g) for g in range(difficulty.ROWS)]
        self.reached = [sum(runs[:n + 1]) for n in range(difficulty.ROWS)]
        self.reached_cruising = sum(GATE_SEGS * SEG / cruise_speed(g) for g in range(difficulty.ROWS))

    # ------------------------------------------------------------- the grid
    @property
    def row_h(self):
        return ZOOMS[self.zoom] or (H - BOTTOM - TOP) / difficulty.ROWS

    def rows_shown(self):
        return (H - BOTTOM - TOP) / self.row_h

    def scroll(self, top):
        self.top_row = max(0.0, min(difficulty.ROWS - self.rows_shown(), top))

    def set_zoom(self, z, about=None):
        """Zoom to ZOOMS[z], keeping the row under screen height about (or the middle) still."""
        about = (TOP + H - BOTTOM) / 2 if about is None else about
        row = self.row_at(about, clamp=False)
        self.zoom = max(0, min(len(ZOOMS) - 1, z))
        self.scroll(row - (about - TOP) / self.row_h)

    def col_rect(self, i):
        cw = (W - GUTTER - 16) / len(self.kinds)
        return pygame.Rect(int(GUTTER + i * cw), TOP, int(cw), H - BOTTOM - TOP)

    def col_at(self, x):
        for i in range(len(self.kinds)):
            if self.col_rect(i).left <= x < self.col_rect(i).right:
                return i
        return None

    def row_y(self, row):
        return TOP + (row - self.top_row) * self.row_h

    def row_at(self, y, clamp=True):
        row = self.top_row + (y - TOP) / self.row_h
        return max(0, min(difficulty.ROWS - 1, int(row))) if clamp else row

    def block_rect(self, i, a, b):
        """Screen box of the block of rows a to b (from 0, both in) in column i."""
        c = self.col_rect(i)
        y0, y1 = self.row_y(a), self.row_y(b + 1)
        return pygame.Rect(c.x + 4, int(y0) + 1, c.w - 8, max(2, int(y1) - int(y0) - 2))

    def blocks(self, kind, plan=None):
        """The blocks of drone kind: [(first row, last row, level)], rows from 0."""
        plan = plan if plan is not None else self.data[kind]["plan"]
        return [(a - 1, b - 1, n) for a, b, n in difficulty.spans(plan)]

    def block_at(self, i, row):
        kind = self.kinds[i]
        if kind not in self.data:
            return None
        return next(((a, b, n) for a, b, n in self.blocks(kind) if a <= row <= b), None)

    # ------------------------------------------------------------ editing
    def change(self):
        self.undo_stack.append((copy.deepcopy({k: e["plan"] for k, e in self.data.items()}), self.sel))
        del self.undo_stack[:-200]
        self.dirty = True

    def undo(self):
        if self.undo_stack:
            plans, self.sel = self.undo_stack.pop()
            for k, plan in plans.items():
                if k in self.data:
                    self.data[k]["plan"] = plan
            self.dirty = True
            self.say("Undone")

    def say(self, msg, secs=3.0):
        self.note, self.note_t = msg, secs

    @staticmethod
    def painted(plan, a, b, n):
        """plan with rows a to b (either way round) set to level n (0: emptied)."""
        plan = list(plan)
        for row in range(min(a, b), max(a, b) + 1):
            plan[row] = n
        return plan

    def set_level(self, n):
        """Level n for the chosen block (and for new blocks in its column)."""
        kind = self.kinds[self.col]
        if kind not in self.data:
            return
        if not 1 <= n <= len(self.data[kind]["levels"]):
            self.say("%s has %d level%s: add more with edit_drones.py"
                     % (kind.capitalize(), len(self.data[kind]["levels"]), "s" * (len(self.data[kind]["levels"]) > 1)))
            return
        self.brush[kind] = n
        if self.sel and self.sel[0] == kind:
            _, a, b = self.sel
            self.change()
            e = self.data[kind]
            e["plan"] = self.painted(e["plan"], a, b, n)

    def delete_block(self, kind, a, b):
        self.change()
        e = self.data[kind]
        e["plan"] = self.painted(e["plan"], a, b, 0)
        self.sel = None
        self.say("Gates %d-%d: no %s" % (a + 1, b + 1, kind))

    def drag_plan(self):
        """The plan of the column being dragged in, as the drag would leave it."""
        d = self.drag
        plan, row = d["plan"], d["row"]
        if d["mode"] == "new":
            return self.painted(plan, d["anchor"], row, d["level"])
        a, b, n = d["block"]
        plan = self.painted(plan, a, b, 0)
        if d["mode"] == "move":
            shift = max(-a, min(difficulty.ROWS - 1 - b, row - d["grab"]))
            return self.painted(plan, a + shift, b + shift, n)
        return self.painted(plan, d["anchor"], row, n)     # stretched

    def drag_span(self):
        """The rows the block being dragged covers now."""
        d = self.drag
        if d["mode"] == "move":
            a, b, _ = d["block"]
            shift = max(-a, min(difficulty.ROWS - 1 - b, d["row"] - d["grab"]))
            return a + shift, b + shift
        return min(d["anchor"], d["row"]), max(d["anchor"], d["row"])

    # ----------------------------------------------------------- the file
    def save(self):
        difficulty.save(self.data, self.path, parts=("plan",))
        self.mtime = os.path.getmtime(self.path)
        self.dirty = False
        self.say("Saved %s" % os.path.basename(self.path))

    def reload_levels(self):
        """Pick up the levels as edit_drones.py last saved them (the plan too, unless it has
        unsaved changes here)."""
        if not os.path.exists(self.path) or os.path.getmtime(self.path) == self.mtime:
            return
        self.mtime = os.path.getmtime(self.path)
        fresh = difficulty.load(self.path)
        for kind, e in fresh.items():
            if self.dirty and kind in self.data:
                n = len(e["levels"])
                e["plan"] = [k if k <= n else 0 for k in self.data[kind]["plan"]]
            self.brush[kind] = min(self.brush.get(kind, 1), len(e["levels"]))
        self.data = fresh
        self.say("Levels reloaded from %s" % os.path.basename(self.path))

    def try_quit(self):
        if not self.dirty or self.quit_armed > 0:
            return True
        self.quit_armed = 2.0
        self.say("Unsaved changes: Esc again to quit without saving, Ctrl+S to save", 2.0)
        return False

    # ------------------------------------------------------------- input
    def chips(self):
        """The level chips at the top, for the chosen column's drone: [(rect, level)]."""
        kind = self.kinds[self.col]
        if kind not in self.data:
            return []
        out, x = [], 170
        for n in range(1, len(self.data[kind]["levels"]) + 1):
            r = pygame.Rect(x, 44, 84, 26)
            out.append((r, n))
            x += 92
        return out

    def on_key(self, ev):
        """Handle a key; True to quit."""
        ctrl = ev.mod & pygame.KMOD_CTRL
        if ev.key == pygame.K_ESCAPE:
            return self.try_quit()
        if ctrl and ev.key == pygame.K_s:
            self.save()
        elif ctrl and ev.key == pygame.K_z:
            self.undo()
        elif pygame.K_1 <= ev.key <= pygame.K_9:
            self.set_level(ev.key - pygame.K_0)
        elif ev.key in (pygame.K_DELETE, pygame.K_BACKSPACE) and self.sel:
            self.delete_block(*self.sel)
        elif ev.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
            self.set_zoom(self.zoom + 1)
        elif ev.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.set_zoom(self.zoom - 1)
        elif ev.key in (pygame.K_0, pygame.K_HOME):
            self.set_zoom(0)
        return False

    def on_mouse_down(self, ev):
        x, y = ev.pos
        if ev.button in (4, 5):
            d = 1 if ev.button == 4 else -1
            if pygame.key.get_mods() & pygame.KMOD_CTRL:
                self.set_zoom(self.zoom + d, y)
            else:
                self.scroll(self.top_row - d * max(1.0, self.rows_shown() / 10))
            return
        for r, n in self.chips():
            if r.collidepoint(ev.pos) and ev.button == 1:
                self.set_level(n)
                return
        i = self.col_at(x)
        if i is None or not TOP <= y < H - BOTTOM:
            return
        self.col = i
        kind = self.kinds[i]
        if kind not in self.data:
            self.sel = None
            return
        row = self.row_at(y)
        blk = self.block_at(i, row)
        if ev.button == 3:
            if blk:
                self.delete_block(kind, blk[0], blk[1])
            return
        if ev.button != 1:
            return
        plan = list(self.data[kind]["plan"])
        if blk:
            a, b, n = blk
            self.sel = (kind, a, b)
            self.brush[kind] = n
            r = self.block_rect(i, a, b)
            if y - r.top < EDGE and r.h > 2 * EDGE:
                mode, anchor = "stretch", b             # the top edge: the bottom stays
            elif r.bottom - y < EDGE and r.h > 2 * EDGE:
                mode, anchor = "stretch", a
            else:
                mode, anchor = "move", None
            self.drag = {"mode": mode, "kind": kind, "plan": plan, "block": blk, "anchor": anchor,
                         "grab": row, "row": row, "moved": False}
        else:
            self.sel = None
            self.drag = {"mode": "new", "kind": kind, "plan": plan, "anchor": row, "row": row,
                         "level": self.brush[kind], "moved": False}

    def on_mouse_move(self, ev):
        if self.drag:
            row = self.row_at(ev.pos[1])
            if row != self.drag["row"]:
                self.drag["row"], self.drag["moved"] = row, True

    def on_mouse_up(self, ev):
        d = self.drag
        if ev.button != 1 or not d:
            return
        if d["moved"]:                                  # (a click only chose a block, or nothing)
            plan, (a, b) = self.drag_plan(), self.drag_span()
            self.change()
            self.data[d["kind"]]["plan"] = plan
            self.sel = (d["kind"], a, b)
            self.say("%s: Level %d on gates %d-%d" % (d["kind"].capitalize(), plan[a], a + 1, b + 1))
        self.drag = None

    # -------------------------------------------------------------- draw
    def text(self, s, pos, col=TEXT, center=False, font=None):
        img = (font or self.font).render(s, True, col)
        r = img.get_rect(center=pos) if center else img.get_rect(topleft=pos)
        self.screen.blit(img, r)
        return r

    def draw(self):
        scr = self.screen
        scr.fill(BG)
        rh = self.row_h
        # The header: the title, the file, the chosen drone's levels.
        self.text("Voyage planner", (16, 12), font=self.big)
        title = "%s%s" % (os.path.basename(self.path), "  (unsaved)" if self.dirty else "")
        self.text(title, (W - 16 - self.small.size(title)[0], 18), WARN if self.dirty else DIM, font=self.small)
        total = "Whole Voyage: %s at the clock's pace  (%s at cruising speed)" % (
            clock(self.reached[-1]), clock(self.reached_cruising))
        self.text(total, (W - 16 - self.font.size(total)[0], 48), TEXT)
        kind = self.kinds[self.col]
        if kind in self.data:
            self.text("New %s blocks:" % kind, (16, 50), DIM, font=self.small)
            for r, n in self.chips():
                c = level_col(n)
                pygame.draw.rect(scr, c if n == self.brush[kind] else PANEL, r, border_radius=6)
                pygame.draw.rect(scr, c, r, 2, border_radius=6)
                self.text("Level %d" % n, r.center, TEXT, center=True, font=self.small)
        else:
            self.text("%s: no difficulty levels (no packs yet)" % kind.capitalize(), (16, 50), DIM,
                      font=self.small)
        # The grid: rows (a line every gate, stronger every 10), labels in the gutter.
        grid = pygame.Rect(GUTTER, TOP, W - GUTTER - 16, H - BOTTOM - TOP)
        pygame.draw.rect(scr, PANEL, grid)
        scr.set_clip(pygame.Rect(0, TOP, W, H - BOTTOM - TOP))
        every = next(k for k in (1, 2, 5, 10) if k * rh >= 18)
        first = int(self.top_row)
        for row in range(first, min(difficulty.ROWS, first + int(self.rows_shown()) + 2) + 1):
            y = int(self.row_y(row))
            if row % 10 == 0:
                pygame.draw.line(scr, LINE, (GUTTER, y), (grid.right, y))
            elif rh >= 8:
                pygame.draw.line(scr, (34, 38, 62), (GUTTER, y), (grid.right, y))
            if row < difficulty.ROWS and (row + 1) % every == 0 or row == 0:
                ly = y + min(rh, 18) / 2 - 7
                self.text("gate %d" % (row + 1), (8, ly), DIM, font=self.small)
                t = clock(self.reached[row])
                self.text(t, (GUTTER - 8 - self.small.size(t)[0], ly), DIM, font=self.small)
        # The columns and their blocks.
        for i, name in enumerate(self.kinds):
            c = self.col_rect(i)
            pygame.draw.line(scr, LINE, (c.x, TOP), (c.x, H - BOTTOM))
            if name not in self.data:
                a = min(difficulty.ROWS - 1, drones.TYPES[name].UNLOCK[0])
                r = self.block_rect(i, a, difficulty.ROWS - 1)
                pygame.draw.rect(scr, (44, 48, 70), r, border_radius=5)
                self.text("from gate %d" % (a + 1), (r.x + 8, max(r.y, TOP) + 6), DIM, font=self.small)
                self.text("(no levels yet)", (r.x + 8, max(r.y, TOP) + 24), DIM, font=self.small)
                continue
            plan = self.drag_plan() if self.drag and self.drag["kind"] == name else None
            for a, b, n in self.blocks(name, plan):
                self.draw_block(i, name, a, b, n)
        scr.set_clip(None)
        # The columns' heads.
        for i, name in enumerate(self.kinds):
            c = self.col_rect(i)
            head = pygame.Rect(c.x, TOP - 30, c.w, 28)
            if i == self.col:
                pygame.draw.rect(scr, (48, 54, 88), head, border_radius=4)
            self.text(name.capitalize(), head.center, TEXT if name in self.data else DIM, center=True)
        # The status line: what is under the pointer.
        self.text(self.status(), (GUTTER, H - BOTTOM + 10), DIM, font=self.small)
        if self.note_t > 0:
            self.text(self.note, (W - 16 - self.small.size(self.note)[0], H - BOTTOM + 10), WARN, font=self.small)

    def draw_block(self, i, kind, a, b, n):
        scr = self.screen
        r = self.block_rect(i, a, b)
        c = level_col(n)
        chosen = self.sel == (kind, a, b) or (self.drag and self.drag["kind"] == kind and self.drag["moved"]
                                               and (a, b) == self.drag_span())
        fill = tuple(int(v * 0.45 + 20) for v in c)
        pygame.draw.rect(scr, fill, r, border_radius=5)
        pygame.draw.rect(scr, c, (r.x, r.y, 5, r.h), border_top_left_radius=5, border_bottom_left_radius=5)
        if chosen:
            pygame.draw.rect(scr, TEXT, r, 2, border_radius=5)
        top = max(r.y, TOP) + 3                     # labels stay in view when the block starts above
        if r.bottom - top >= 16:
            self.text("Level %d" % n, (r.x + 12, top), TEXT, font=self.font)
            if r.bottom - top >= 36:
                self.text("gates %d-%d" % (a + 1, b + 1), (r.x + 12, top + 20), TEXT, font=self.small)
            levels = self.data[kind]["levels"]
            if r.bottom - top >= 54 and n <= len(levels):
                words = difficulty.summary(kind, levels[n - 1])
                while self.small.size(words)[0] > r.w - 18 and len(words) > 4:
                    words = words[:-4] + "..."
                self.text(words, (r.x + 12, top + 37), DIM, font=self.small)

    def status(self):
        x, y = pygame.mouse.get_pos()
        i = self.col_at(x)
        if i is None or not TOP <= y < H - BOTTOM:
            return "Drag in a column: a new block.  Drag a block or its edge: move or stretch it.  " \
                   "1-9: its level.  Right-click: remove.  Wheel: scroll, Ctrl+wheel: zoom"
        kind, row = self.kinds[i], self.row_at(y)
        where = "%s, the run to gate %d (%.1f s, reached at %s): " % (
            kind.capitalize(), row + 1, run_time(row), clock(self.reached[row]))
        if kind not in self.data:
            return where + "comes from gate %d on (no levels yet)" % (drones.TYPES[kind].UNLOCK[0] + 1)
        blk = self.block_at(i, row)
        if not blk:
            return where + "doesn't come"
        n = blk[2]
        levels = self.data[kind]["levels"]
        return where + "Level %d: %s" % (n, difficulty.summary(kind, levels[n - 1]) if n <= len(levels) else "?")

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
                elif ev.type == pygame.MOUSEBUTTONUP:
                    self.on_mouse_up(ev)
                elif ev.type == pygame.MOUSEMOTION:
                    self.on_mouse_move(ev)
            if script and count in script:
                script[count](self)
            self.note_t -= dt
            self.quit_armed = max(0.0, self.quit_armed - dt)
            self.reload_t += dt
            if self.reload_t >= RELOAD_EVERY:
                self.reload_t = 0.0
                self.reload_levels()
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
        editor = VoyageEditor(path)
    except (OSError, ValueError) as e:
        sys.exit("Can't edit %s: %s" % (path, e))
    try:
        editor.run()
    finally:
        pygame.quit()
