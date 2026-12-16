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
POP = 0.8                       # seconds a count's pop lasts after it goes up: the count
                                # glows white and swells, its icon swells and sends out a ring
POP_RISE = 0.18                 # ...the fraction of it spent swelling, the rest settling back
POP_NUM = 1.45                  # the count's size at the top of the pop, times its normal size...
POP_ICON = 1.5                  # ...and the icon's
RING_R = (0.5, 1.3)             # the ring's radius, in icon sizes, as it starts and as it fades out
RING_W = 3                      # ...and its thickness, in pixels
MARGIN = 20                     # room round the panel for the pop to spill into, in pixels
SHADOW = (0, 0, 0)

STAR_COL = (240, 200, 60)       # the hint stars' gold...
STAR_CORE = (255, 245, 170)     # ...and their bright middle
BOOST_COL = (60, 255, 120)      # the boost pads' green...
BOOST_ARROW = (10, 60, 30)      # ...and the dark arrow on them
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
    """A drone as the race shows it: a wisp, seen from above: four rotors, each faint
    copies of its blades (in its ring), on arms in an X round
    its orange body and black camera ball."""
    from .drones import wisp
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size / 2
    rr = size * 0.22                                # a rotor's radius...
    off = size * 0.5 - rr - 1                       # ...its middle this far out, either way
    hubs = [(c + sx * off, c + sy * off) for sx in (-1, 1) for sy in (-1, 1)]
    for h in hubs:
        pygame.draw.line(s, wisp.ARM, (c, c), h, max(2, int(size * 0.09)))
    for h in hubs:
        # Its blades' faint copies, still, as lines (see-through, as in the race).
        for g in range(wisp.GHOSTS):
            d = math.pi / 6 + g * math.pi / wisp.GHOSTS
            e = (rr * 0.9 * math.cos(d), rr * 0.9 * math.sin(d))
            pygame.draw.line(s, wisp.BLADE + (wisp.GHOST_ALPHA[1],), (h[0] - e[0], h[1] - e[1]),
                             (h[0] + e[0], h[1] + e[1]), max(1, int(size * 0.035)))
        pygame.draw.circle(s, wisp.DUCT, h, rr, max(2, int(size * 0.07)))      # its ring
    body = pygame.Rect(0, 0, size * 0.36, size * 0.36)
    body.center = (c, c)
    pygame.draw.rect(s, wisp.COL, body, border_radius=max(1, int(size * 0.06)))
    pygame.draw.circle(s, wisp.BALL_RIM, (c, c), size * 0.11)
    pygame.draw.circle(s, wisp.BALL, (c + size * 0.01, c + size * 0.01), size * 0.095)
    pygame.draw.circle(s, wisp.BALL_SHINE, (c - size * 0.04, c - size * 0.04), max(1, size * 0.03))
    return s


class Tally:
    """The panel of counts: stars, boosts, drones."""

    def __init__(self):
        self.font = pygame.font.Font(NUM_FONT, NUM_SIZE)
        self.big_font = pygame.font.Font(NUM_FONT, round(NUM_SIZE * POP_NUM))   # counts at the top of a pop
        big = ICON * ICON_AA
        self.big_icons = [make(big) for make in (_star, _boost, _drone)]
        self.icons = [pygame.transform.smoothscale(i, (ICON, ICON)) for i in self.big_icons]
        # The panel, once, with room round it for pops to spill into; icons go on per frame.
        self.base = pygame.Surface((W + int(H * SLANT) + 1 + 2 * MARGIN, H + 2 * MARGIN), pygame.SRCALPHA)
        pygame.draw.polygon(self.base, BG, [(x + MARGIN, y + MARGIN) for x, y in PANEL])
        self.counts = None              # the counts last drawn...
        self.surf = None                # ...and the panel with them on
        self.raised = [-POP] * 3        # when each count last went up (game seconds)
        self.glowed = False             # a count was glowing last frame (draw it once more, settled)
        self.race = None

    def _slot(self, k):
        """Top-left x of slot k's icon, and the y of the slot's middle line: on the lean."""
        y = H / 2 + 1
        return int(SLOT_X + k * SLOT_W + (H - y) * SLANT) + MARGIN, int(y) + MARGIN

    def _counts(self, game):
        return game.stars_got, game.boosts_got, game.drones_down

    def draw(self, screen, pos, game, alpha):
        """The panel at pos, alpha (0 to 1) opaque. A count that has just gone up pops: it
        glows white and swells, its icon swells and sends out a ring, then both settle back."""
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
        screen.blit(self.surf, (pos[0] - MARGIN, pos[1] - MARGIN))

    def _pop(self, k, t):
        """How far slot k is into its pop: 0 at rest, up to 1 at its peak (eased), and the
        time since it started as a fraction of POP (1 or more once over)."""
        u = (t - self.raised[k]) / POP
        if u >= 1:
            return 0.0, u
        if u < POP_RISE:
            v = u / POP_RISE
            return math.sin(v * math.pi / 2), u              # quick swell...
        v = (u - POP_RISE) / (1 - POP_RISE)
        return (1 - v) ** 2, u                                # ...slower settle

    def _build(self, counts, t):
        s = self.base.copy()
        late = []                       # popping counts, drawn last so they spill over the others
        for k, n in enumerate(counts):
            x, y = self._slot(k)
            p, u = self._pop(k, t)
            # The icon: swollen while popping, with a ring in its colour spreading and fading.
            cx, cy = x + ICON / 2, y
            if p > 0:
                size = round(ICON * (1 + (POP_ICON - 1) * p))
                icon = pygame.transform.smoothscale(self.big_icons[k], (size, size))
                r = ICON * (RING_R[0] + (RING_R[1] - RING_R[0]) * u)
                ring = (*NUM_COLS[k], int(255 * (1 - u)))
                pygame.draw.circle(s, ring, (round(cx), round(cy)), round(r), RING_W)
            else:
                icon = self.icons[k]
            s.blit(icon, icon.get_rect(center=(round(cx), round(cy))))
            # The count: white-hot and big at the peak, its own colour and size at rest.
            col = tuple(int(c + (255 - c) * p) for c in NUM_COLS[k])
            text = str(n)
            if p > 0:
                img = self.big_font.render(text, True, col)
                shadow = self.big_font.render(text, True, SHADOW)
                scale = (1 + (POP_NUM - 1) * p) / POP_NUM
                size = (round(img.get_width() * scale), round(img.get_height() * scale))
                img, shadow = pygame.transform.smoothscale(img, size), pygame.transform.smoothscale(shadow, size)
            else:
                img, shadow = self.font.render(text, True, col), self.font.render(text, True, SHADOW)
            ty = y - img.get_height() // 2
            draw = [(shadow, (x + ICON + GAP + 2, ty + 2)), (img, (x + ICON + GAP, ty))]
            if p > 0:
                late += draw
            else:
                for surf, at in draw:
                    s.blit(surf, at)
        for surf, at in late:
            s.blit(surf, at)
        return s
