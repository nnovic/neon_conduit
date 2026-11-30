"""A panel of sliders for the tuning tools (engine_sound.py, sound_mix.py, aim_tuner.py).

Each slider shows one setting: a constant of neon_conduit/config.py, or a value of the
tool's own (not saved). Resting the pointer on a setting's row pops up its help: what it
does in the game, and the value saved in config.py. A setting can also be a switch between a
few choices, each a page of sliders shown with it (show), and most also a value of a True /
False constant. A config setting is changed live in every module of the game that has
imported it, so the game uses the new value at once; save() writes the values back into
config.py, rounded to the slider's step, with the comments kept and lined up.
"""
import math
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from neon_conduit import config  # noqa: E402

CONFIG = os.path.join(ROOT, "neon_conduit", "config.py")
COMMENT_COL = 24            # config.py's comments start at this column, or further if need be
ROW = 44                    # pixels from one slider to the next
HEAD_H = 30                 # pixels for a group's heading
LABEL_W = 170               # pixels for the labels, left of the sliders...
VALUE_W = 90                # ...and for the values, right of them...
RESET_W = 22                # ...and, right of those, each setting's small reset button
BACK = (12, 14, 30)
TEXT = (230, 235, 255)
DIM = (130, 140, 180)
ACCENT = (255, 50, 170)
NOTE = (120, 230, 140)
TOOL = (110, 200, 255)      # the tool's own sliders (not saved): their heading, picked slider...
TOOL_DIM = (80, 130, 170)   # ...and the others
TIP_DELAY = 400             # ms the pointer rests on a row before its help pops up...
TIP_W = 380                 # ...in a box this many pixels wide (text wrapped to fit)...
TIP_PAD = 10                # ...with this margin round the text
TIP_BACK = (24, 27, 52)


class Setting:
    """One slider: label, config constant (None: a value of the tool's own, start value
    given), lowest and highest values, step (Left / Right; Shift: x10), and how to show
    the value: a % format or a function of the value. show: a function saying whether the
    slider is shown now (None: always). help: what it does, for the popup on its row."""

    choices = None

    def __init__(self, label, name, lo, hi, step, fmt="%.2f", value=None, show=None, help=""):
        self.label, self.name, self.lo, self.hi, self.step, self.fmt = label, name, lo, hi, step, fmt
        self.value = float(getattr(config, name) if name else value)
        self.show, self.help = show, help

    def text(self):
        return self.fmt(self.value) if callable(self.fmt) else self.fmt % self.value

    def live(self):
        """The value as the game takes it."""
        return self.value

    def visible(self):
        return self.show is None or self.show()


class Switch(Setting):
    """A switch between a few choices, (name, value) each, side by side; the one picked is
    the page shown (other sliders' show tests it). Picking one with a value (True / False)
    also sets the config constant to it; one with None only shows its page, the constant kept
    as it was (and outlined among the choices). Clicking a choice picks it; Left / Right step."""

    def __init__(self, label, name, choices, page=0, show=None, help=""):
        super().__init__(label, name, 0.0, 1.0, 1.0, show=show, help=help)
        self.value = 1.0 if self.value else 0.0         # the config constant, as 0 / 1
        self.choices, self.page = choices, page

    def text(self):
        return self.choices[self.page][0]

    def live(self):
        return bool(self.value)

    def on(self, name):
        """True while the choice of that name is the page shown."""
        return self.choices[self.page][0] == name


def apply(name, value):
    """Change a config constant live: in config itself and in every game module that has
    imported it by name."""
    for mod_name, mod in list(sys.modules.items()):
        if (mod_name == "neon_conduit" or mod_name.startswith("neon_conduit.")) and hasattr(mod, name):
            setattr(mod, name, value)


def decimals(step):
    """Decimals that show a value to the nearest step."""
    return max(1, -math.floor(math.log10(step) + 1e-9))


def save_config(values, steps):
    """Write {name: value} into config.py in place of the numbers there, each rounded to its
    step (with no trailing zeros), or True / False for a bool; the comment after it kept and
    lined up at COMMENT_COL."""
    lines = open(CONFIG).read().split("\n")
    for name, v in values.items():
        pat = re.compile(r"^(%s\s*=\s*)(?:[-+0-9.eE]+|True|False)(\s*(#.*))?$" % re.escape(name))
        hits = [i for i, line in enumerate(lines) if pat.match(line)]
        if len(hits) != 1:
            raise RuntimeError("%s: %d lines found in %s" % (name, len(hits), CONFIG))
        m = pat.match(lines[hits[0]])
        if isinstance(v, bool):
            head = m.group(1) + str(v)
        else:
            num = ("%.*f" % (decimals(steps[name]), round(v / steps[name]) * steps[name])).rstrip("0")
            head = m.group(1) + num + ("0" if num.endswith(".") else "")
        if m.group(3):
            head += " " * max(3, COMMENT_COL - len(head)) + m.group(3)
        lines[hits[0]] = head
    open(CONFIG, "w").write("\n".join(lines))


class Panel:
    """The sliders, drawn in rect (a pygame.Rect) and worked with the mouse (click or drag
    one) and, if keys is on, the keyboard: Up / Down pick, Left / Right move (Shift: x10),
    Home / End to the lowest / highest. on_change(setting) is called after each change.

    The sliders come in two groups, each under its heading (titles): the tool's own, which
    only change what is shown or heard and are not saved (in blue), then the game's settings,
    which S saves into config.py. Sliders hidden for now (Setting.show) leave no gap: the
    others close up. Each slider (not a switch) has a small reset button at the end of its
    row, lit while it is off its default: a click puts it back (a game setting to its saved
    value, one of the tool's own to the value it started with)."""

    def __init__(self, settings, rect, keys=True, on_change=None,
                 titles=("THE TOOL'S OWN  -  not saved", "GAME SETTINGS  -  S saves them in config.py")):
        own = [s for s in settings if not s.name]
        self.settings = own + [s for s in settings if s.name]
        self.rect, self.keys, self.on_change = rect, keys, on_change
        self.sel, self.dragging = 0, None
        self.saved = {s.name: s.value for s in settings if s.name}     # as in config.py
        self.start = {id(s): s.value for s in settings if not s.name}  # the tool's own, at first
        self.font, self.head_font = pygame.font.Font(None, 25), pygame.font.Font(None, 22)
        self.tip_font = pygame.font.Font(None, 22)
        self.hover = None           # (row, since when, in ms) the pointer rests on, if any
        self.titles = titles
        self._layout()

    def _layout(self):
        """Where each shown slider sits (ys: None if hidden), and each group's heading (only
        for groups with sliders shown)."""
        self.heads, self.ys, y, last = [], [], self.rect.y, None
        for s in self.settings:
            if not s.visible():
                self.ys.append(None)
                continue
            own = s.name is None
            if last is None or last != own:
                self.heads.append((y, self.titles[0] if own else self.titles[1], own))
                y += HEAD_H
            last = own
            self.ys.append(y + 16)
            y += ROW
        if self.ys[self.sel] is None:                   # the picked slider got hidden
            self.sel = next(i for i, sy in enumerate(self.ys) if sy is not None)

    def shown(self):
        """The indices of the sliders shown now."""
        return [i for i, sy in enumerate(self.ys) if sy is not None]

    @property
    def selected(self):
        return self.settings[self.sel]

    def set(self, s, v):
        """Move slider s to value v (kept in its range), and apply it."""
        s.value = max(s.lo, min(s.hi, v))
        if s.choices:
            s.value = float(round(s.value))
            if s.choices[s.page][1] is not None and s.choices[s.page][1] != bool(s.value):
                # back to a value its page does not have: show the page that has it
                s.page = next(k for k, (_, cv) in enumerate(s.choices) if cv == bool(s.value))
        if s.name:
            apply(s.name, s.live())
        if self.on_change:
            self.on_change(s)
        self._layout()                                  # a switch may show or hide others

    def changed(self, s):
        return s.name is not None and abs(s.value - self.saved[s.name]) > 1e-9

    def default(self, s):
        """Where s's reset button puts it: its saved value, or the tool's own start value."""
        return self.saved[s.name] if s.name else self.start[id(s)]

    def off_default(self, s):
        return abs(s.value - self.default(s)) > 1e-9

    def save(self):
        """Write the changed settings into config.py; afterwards they are the saved ones."""
        changed = [s for s in self.settings if self.changed(s)]
        save_config({s.name: s.live() for s in changed}, {s.name: s.step for s in changed})
        for s in self.settings:
            if s.name:
                self.set(s, round(s.value / s.step) * s.step)   # as written
        self.saved = {s.name: s.value for s in self.settings if s.name}

    def revert(self):
        """Put back the settings as last saved."""
        for s in self.settings:
            if s.name:
                self.set(s, self.saved[s.name])

    def _track(self, i):
        """The slider's ends (x) and height (y) for setting i."""
        x0 = self.rect.x + LABEL_W
        return x0, self.rect.right - RESET_W - VALUE_W - 12, self.ys[i]

    def _reset_box(self, i):
        """The reset button of setting i: a small square at the end of its row."""
        return pygame.Rect(self.rect.right - RESET_W, self.ys[i] - RESET_W // 2, RESET_W, RESET_W)

    def pick(self, s, k):
        """Show switch s's choice k, and set its value if it has one."""
        s.page = k % len(s.choices)
        value = s.choices[s.page][1]
        self.set(s, s.value if value is None else float(value))

    def _boxes(self, s, x0, x1, y):
        """A switch's choices' boxes, side by side over the slider's track and value."""
        n, w = len(s.choices), (x1 + VALUE_W - x0) / len(s.choices)
        return [pygame.Rect(int(x0 + k * w), y - 13, int(w) - 4, 26) for k in range(n)]

    def _value_at(self, i, x):
        s, (x0, x1, _) = self.settings[i], self._track(i)
        return s.lo + (x - x0) / (x1 - x0) * (s.hi - s.lo)

    def handle(self, ev):
        """Deal with a pygame event if it is for the panel; True if it was."""
        if ev.type == pygame.MOUSEMOTION:           # the row under the pointer, for its help
            i = self.row_at(ev.pos[1]) if self.rect.x <= ev.pos[0] <= self.rect.right else None
            if i is None:
                self.hover = None
            elif not self.hover or self.hover[0] != i:
                self.hover = (i, pygame.time.get_ticks(), ev.pos)
            else:
                self.hover = (i, self.hover[1], ev.pos)
        if ev.type == pygame.KEYDOWN and self.keys:
            s = self.selected
            step = s.step * (10 if ev.mod & pygame.KMOD_SHIFT else 1)
            shown = self.shown()
            if ev.key == pygame.K_UP:
                self.sel = shown[(shown.index(self.sel) - 1) % len(shown)]
            elif ev.key == pygame.K_DOWN:
                self.sel = shown[(shown.index(self.sel) + 1) % len(shown)]
            elif s.choices and ev.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.pick(s, s.page + (1 if ev.key == pygame.K_RIGHT else -1))
            elif ev.key == pygame.K_RIGHT:
                self.set(s, s.value + step)
            elif ev.key == pygame.K_LEFT:
                self.set(s, s.value - step)
            elif ev.key == pygame.K_HOME:
                self.set(s, s.lo)
            elif ev.key == pygame.K_END:
                self.set(s, s.hi)
            else:
                return False
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for i in self.shown():
                if not self.settings[i].choices and self._reset_box(i).collidepoint(ev.pos):
                    s = self.settings[i]
                    if self.off_default(s):             # back to its default
                        self.sel = i
                        self.set(s, self.default(s))
                    return True
                x0, x1, y = self._track(i)
                right = x1 + (VALUE_W if self.settings[i].choices else 12)   # a switch reaches further
                if abs(ev.pos[1] - y) < ROW // 2 - 4 and x0 - 12 <= ev.pos[0] <= right:
                    self.sel, s = i, self.settings[i]
                    if s.choices:                       # a switch: the choice clicked
                        w = (right - x0) / len(s.choices)
                        self.pick(s, min(len(s.choices) - 1, max(0, int((ev.pos[0] - x0) // w))))
                        return True
                    self.dragging = i
                    self.set(s, self._value_at(i, ev.pos[0]))
                    return True
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and self.dragging is not None:
            self.dragging = None
            return True
        elif ev.type == pygame.MOUSEMOTION and self.dragging is not None:
            self.set(self.settings[self.dragging], self._value_at(self.dragging, ev.pos[0]))
            return True
        return False

    def x_of(self, i, v):
        """The x of value v on slider i (to draw marks on it)."""
        s, (x0, x1, _) = self.settings[i], self._track(i)
        return x0 + int((v - s.lo) / (s.hi - s.lo) * (x1 - x0))

    def y_of(self, i):
        return self._track(i)[2]

    def row_at(self, y):
        """The slider at height y, or None."""
        for i, sy in enumerate(self.ys):
            if sy is not None and abs(y - sy) < ROW // 2 - 4:
                return i
        return None

    @property
    def bottom(self):
        """Just below the last slider shown."""
        return max(sy for sy in self.ys if sy is not None) + ROW // 2

    def draw(self, screen):
        for y, title, own in self.heads:
            col = TOOL if own else ACCENT
            img = self.head_font.render(title, True, col)
            screen.blit(img, (self.rect.x, y + 6))
            pygame.draw.line(screen, col, (self.rect.x + img.get_width() + 10, y + 13),
                             (self.rect.right, y + 13), 1)
        for i in self.shown():
            s = self.settings[i]
            x0, x1, y = self._track(i)
            on = i == self.sel and self.keys
            if s.name is None:
                col = TOOL if on else TOOL_DIM
            else:
                col = TEXT if on else DIM
            label = s.label + (" *" if self.changed(s) else "")
            screen.blit(self.font.render(label, True, col), (self.rect.x, y - 8))
            if s.choices:                               # a switch: no reset button
                self._draw_switch(screen, s, x0, x1, y, col)
                continue
            pygame.draw.line(screen, col, (x0, y), (x1, y), 3 if on else 2)
            self._draw_reset(screen, i, self.off_default(s))
            pygame.draw.circle(screen, ACCENT if on or self.dragging == i else col,
                               (self.x_of(i, s.value), y), 8)
            screen.blit(self.font.render(s.text(), True, col), (x1 + 14, y - 8))

    def draw_tip(self, screen):
        """The help of the row the pointer has rested on for TIP_DELAY: a box by the pointer,
        kept on screen. Draw it last, over everything."""
        if not self.hover or self.dragging is not None:
            return
        i, since, pos = self.hover
        s = self.settings[i]
        if pygame.time.get_ticks() - since < TIP_DELAY or not s.help or self.ys[i] is None:
            return
        width = TIP_W - 2 * TIP_PAD
        lines = [(line, TEXT) for line in wrap(s.help, self.tip_font, width)]
        if s.name:
            saved = "%s   saved in config.py: %s" % (s.name, fmt_value(s, self.saved[s.name]))
            lines += [("", DIM)] + [(line, DIM) for line in wrap(saved, self.tip_font, width)]
        h = self.tip_font.get_linesize()
        box = pygame.Rect(0, 0, TIP_W, len(lines) * h + 2 * TIP_PAD)
        # Just under the row (or over it, near the bottom), never hiding the row itself.
        box.centerx = pos[0]
        box.top = self.ys[i] + ROW // 2 - 4
        if box.bottom > screen.get_height():
            box.bottom = self.ys[i] - ROW // 2 + 4
        box.clamp_ip(screen.get_rect())
        pygame.draw.rect(screen, TIP_BACK, box, border_radius=6)
        pygame.draw.rect(screen, TOOL if s.name is None else ACCENT, box, 1, border_radius=6)
        for k, (line, col) in enumerate(lines):
            screen.blit(self.tip_font.render(line, True, col),
                        (box.x + TIP_PAD, box.y + TIP_PAD + k * h))

    def _draw_reset(self, screen, i, live):
        """A reset button: a circling arrow, bright while the setting is off its default,
        faint otherwise (nothing to reset)."""
        box = self._reset_box(i)
        col = ACCENT if live else (45, 50, 75)
        pygame.draw.rect(screen, col, box, 1, border_radius=5)
        c, r = box.center, RESET_W // 2 - 6
        pygame.draw.arc(screen, col, (c[0] - r, c[1] - r, 2 * r, 2 * r), 0.6, 5.6, 2)
        tip = (c[0] + r * math.cos(0.6), c[1] - r * math.sin(0.6))   # the arrow's head, at the arc's start
        pygame.draw.polygon(screen, col, (tip, (tip[0] + 5, tip[1] - 1), (tip[0] + 1, tip[1] - 6)))

    def _draw_switch(self, screen, s, x0, x1, y, col):
        """A switch: its choices side by side, the page shown lit up in a filled box; the
        choice whose value the constant has, if another page is shown, outlined in pink."""
        for k, box in enumerate(self._boxes(s, x0, x1, y)):
            name, value = s.choices[k]
            shown = k == s.page
            current = value is not None and value == bool(s.value)
            if shown:
                pygame.draw.rect(screen, ACCENT, box, border_radius=6)
            pygame.draw.rect(screen, ACCENT if shown or current else col, box, 2, border_radius=6)
            img = self.head_font.render(name, True, BACK if shown else ACCENT if current else col)
            screen.blit(img, img.get_rect(center=box.center))


def wrap(text, font, width):
    """text in lines no wider than width pixels, broken between words."""
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            test = (line + " " + word).strip()
            if font.size(test)[0] <= width or not line:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def fmt_value(s, v):
    """Value v as setting s shows it (a switch: True / False)."""
    if s.choices:
        return str(bool(v))
    return s.fmt(v) if callable(s.fmt) else s.fmt % v


def hints(screen, font, lines, y):
    """Key hints, one line each, from height y down."""
    for k, line in enumerate(lines):
        screen.blit(font.render(line, True, DIM), (20, y + 20 * k))
