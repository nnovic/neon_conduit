"""The race's tally, bottom left: hint stars picked up, boost pads run over and drones
downed, each a count beside a picture of the thing (no words). It shares its corner with
the now-playing panel (nowplaying.py): the HUD swaps the two, see Hud.draw."""
import math
import os

import pygame

from .nowplaying import BG
from .speedo import SLANT

NUM_FONT = os.path.join(os.path.dirname(__file__), "assets", "RussoOne-Regular.ttf")
W, H = 312, 52                  # panel size, before the lean: smaller than the speedometer's,
                                # leaving room between the two
NUM_SIZE = 21                   # the counts' font size, in points
ICON = 28                       # icon size, in pixels (square)
ICON_AA = 3                     # icons are drawn this many times bigger, then scaled down smooth
SLOT_X = 12                     # left edge of the first slot, before the lean, in pixels...
SLOT_W = 100                    # ...and the width of each of the three slots
GAP = 6                         # pixels between an icon and its count
POP = 0.5                       # seconds a count glows white after it goes up
SHADOW = (0, 0, 0)

STAR_COL = (240, 200, 60)       # the hint stars' gold...
STAR_CORE = (255, 245, 170)     # ...and their bright middle
BOOST_COL = (60, 255, 120)      # the boost pads' green...
BOOST_ARROW = (10, 60, 30)      # ...and the dark arrow on them
DRONE_COL = (255, 120, 30)      # the drones' orange...
DRONE_CORE = (255, 240, 200)    # ...and their pale eye
# The counts' colours: the icon's, lightened to read well on the dark panel.
NUM_COLS = ((255, 225, 110), (130, 255, 170), (255, 165, 90))


def lean(pts):
    """Lean points right by the speedometer's SLANT, measured from the panel's bottom edge."""
    return [(x + (H - y) * SLANT, y) for x, y in pts]


# The panel's outline: the now-playing panel's shape (tab on top at the left, corner cut
# bottom right), at this panel's size.
PANEL = lean([(W - 2, 2), (56, 2), (44, 0), (0, 0), (0, H - 2), (W - 12, H - 2), (W, H - 12)])


def _star(size):
    """A five-pointed gold star with a bright middle."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size / 2

    def points(r_out, r_in):
        return [(c + (r_out if k % 2 == 0 else r_in) * math.sin(k * math.pi / 5),
                 c - (r_out if k % 2 == 0 else r_in) * math.cos(k * math.pi / 5) + size * 0.03)
                for k in range(10)]
    pygame.draw.polygon(s, STAR_COL, points(size * 0.47, size * 0.2))
    pygame.draw.polygon(s, STAR_CORE, points(size * 0.25, size * 0.11))
    return s


def _boost(size):
    """A boost pad as the race draws it (Renderer._object), seen from the racer's seat: a
    green slab narrowing away, with a solid dark triangle on it pointing ahead (across 3/5 of
    the slab's width, from 3/10 to 8/10 of its length)."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    u = size / 100
    near, far = 94, 6                   # the slab's near and far ends (y)...
    near_hw, far_hw = 42, 24            # ...and its half-widths there

    def at(along, across):
        """Point along (0 near .. 1 far) the slab and across it (-1 .. 1), in perspective."""
        y = near + (far - near) * along
        return (50 + across * (near_hw + (far_hw - near_hw) * along)) * u, y * u
    pygame.draw.polygon(s, BOOST_COL, [at(0, -1), at(0, 1), at(1, 1), at(1, -1)])
    pygame.draw.polygon(s, BOOST_ARROW, [at(0.8, 0), at(0.3, -0.59), at(0.3, 0.59)])
    return s


def _drone(size):
    """A drone as the race shows it: an orange diamond with a pale eye."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c, r = size / 2, size * 0.48
    pygame.draw.polygon(s, DRONE_COL, [(c - r, c), (c, c - r * 0.6), (c + r, c), (c, c + r * 0.6)])
    pygame.draw.circle(s, DRONE_CORE, (c, c), r * 0.3)
    return s


class Tally:
    """The panel of counts: stars, boosts, drones."""

    def __init__(self):
        self.font = pygame.font.Font(NUM_FONT, NUM_SIZE)
        big = ICON * ICON_AA
        self.icons = [pygame.transform.smoothscale(make(big), (ICON, ICON)) for make in (_star, _boost, _drone)]
        self.base = pygame.Surface((W + int(H * SLANT) + 1, H), pygame.SRCALPHA)  # the panel and its icons, once
        pygame.draw.polygon(self.base, BG, PANEL)
        for k, icon in enumerate(self.icons):
            x, y = self._slot(k)
            self.base.blit(icon, (x, y - ICON // 2))
        self.counts = None              # the counts last drawn...
        self.surf = None                # ...and the panel with them on
        self.raised = [-POP] * 3        # when each count last went up (game seconds)
        self.glowed = False             # a count was glowing last frame (draw it once more, settled)
        self.race = None

    def _slot(self, k):
        """Top-left x of slot k's icon, and the y of the slot's middle line: on the lean."""
        y = H / 2 + 1
        return int(SLOT_X + k * SLOT_W + (H - y) * SLANT), int(y)

    def _counts(self, game):
        return game.stars_got, game.boosts_got, game.drones_down

    def draw(self, screen, pos, game, alpha):
        """The panel at pos, alpha (0 to 1) opaque. A count that has just gone up glows white
        for a moment, then settles back to its icon's colour."""
        counts = self._counts(game)
        if self.counts is None or game is not self.race or any(c < o for c, o in zip(counts, self.counts)):
            self.race, self.counts = game, counts      # a new race: nothing to make glow
            self.raised = [-POP] * 3
            self.surf = None
        for k, (c, o) in enumerate(zip(counts, self.counts)):
            if c > o:
                self.raised[k] = game.t
        glowing = any(game.t - t < POP for t in self.raised)
        if self.surf is None or counts != self.counts or glowing or self.glowed:
            self.surf = self._build(counts, game.t)
        self.glowed = glowing
        self.counts = counts
        if alpha <= 0:
            return
        self.surf.set_alpha(int(255 * alpha))
        screen.blit(self.surf, pos)

    def _build(self, counts, t):
        s = self.base.copy()
        for k, n in enumerate(counts):
            x, y = self._slot(k)
            glow = max(0.0, 1.0 - (t - self.raised[k]) / POP)
            col = tuple(int(c + (255 - c) * glow) for c in NUM_COLS[k])
            text = str(n)
            img, shadow = self.font.render(text, True, col), self.font.render(text, True, SHADOW)
            ty = y - img.get_height() // 2
            s.blit(shadow, (x + ICON + GAP + 2, ty + 2))
            s.blit(img, (x + ICON + GAP, ty))
        return s
