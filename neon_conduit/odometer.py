"""The distance counter, bottom middle between the tally and the speedometer: bare slanted
segment digits like the speedometer's, then "m", no panel, counting the race's metres."""
import os

import pygame

from .speedo import DIGITS, KMH, SLANT, segment

METRES = KMH / 3.6              # world units to metres, on the speedometer's scale (about 110 m/s cruising)
DW, DH, DT = 16, 30, 6          # digit width, height, stroke, in pixels
DSTEP = 25                      # from one digit to the next
COL = (235, 240, 255)
SHADOW = (0, 0, 0)              # a drop shadow, so the digits read on any wall...
SHADOW_OFF = 2                  # ...this many pixels down and right
UNIT_FONT = os.path.join(os.path.dirname(__file__), "assets", "RussoOne-Regular.ttf")
UNIT_SIZE = 22                  # the "m" after the digits: font size, in points...
UNIT_GAP = 9                    # ...and pixels between it and the last digit


def _digit(x, y):
    """The seven segment polygons of a digit with its top-left corner at x, y, leaned."""
    m, b, r = y + DH / 2, y + DH, x + DW
    segs = {"a": segment(x, y, r, y, DT), "b": segment(r, y, r, m, DT), "c": segment(r, m, r, b, DT),
            "d": segment(x, b, r, b, DT), "e": segment(x, m, x, b, DT), "f": segment(x, y, x, m, DT),
            "g": segment(x, m, r, m, DT)}
    return {k: [(px + (b - py) * SLANT, py) for px, py in p] for k, p in segs.items()}


class Odometer:
    def __init__(self):
        self.shape = _digit(0, 0)
        font = pygame.font.Font(UNIT_FONT, UNIT_SIZE)
        self.unit = font.render("m", True, COL)
        self.unit_shadow = font.render("m", True, SHADOW)
        # The font's box has room above and below the letter: sit the letter itself on the
        # digits' baseline.
        self.unit_drop = self.unit.get_bounding_rect().bottom

    def draw(self, screen, right, bottom, game):
        """The distance in metres, the "m" ending at right and the digits' bottom at bottom
        (screen pixels)."""
        text = str(int(game.distance * METRES))
        ux = right - self.unit.get_width()
        uy = bottom - self.unit_drop
        screen.blit(self.unit_shadow, (ux + SHADOW_OFF, uy + SHADOW_OFF))
        screen.blit(self.unit, (ux, uy))
        x0 = ux - UNIT_GAP - (len(text) - 1) * DSTEP - DW
        y0 = bottom - DH
        for col, off in ((SHADOW, SHADOW_OFF), (COL, 0)):
            for i, ch in enumerate(text):
                dx, dy = x0 + i * DSTEP + off, y0 + off
                for k in DIGITS[ch]:
                    pygame.draw.polygon(screen, col, [(x + dx, y + dy) for x, y in self.shape[k]])
