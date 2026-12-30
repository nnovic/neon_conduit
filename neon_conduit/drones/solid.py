"""Drawing drones as solid bodies: flat faces painted together, smooth even far off (shared by
the warden and the hauler; not a drone itself)."""
import math

import pygame

SMOOTH = 3                      # a drone far off is drawn this many times bigger, then shrunk, smooth...
SMOOTH_MAX = 90                 # ...up to this size on screen (pixels); nearer, drawn straight


def area(pts):
    """Twice the signed area of a screen polygon: its sign says which way round it goes."""
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))


def paint(scr, shapes):
    """Draws the shapes, in order: (colour, points, width), a filled polygon if width is 0,
    else a closed outline (or a line, for two points) that many pixels wide. A small one is
    drawn SMOOTH times bigger on a scratch surface and shrunk: far off, its thin rim would
    otherwise break up and flicker as it falls on whole pixels."""
    xs = [x for _, pts, _ in shapes for x, _ in pts]
    ys = [y for _, pts, _ in shapes for _, y in pts]
    x0, y0 = math.floor(min(xs)) - 2, math.floor(min(ys)) - 2
    w, h = math.ceil(max(xs)) + 3 - x0, math.ceil(max(ys)) + 3 - y0
    if max(w, h) > SMOOTH_MAX:
        n, x0, y0, surf = 1, 0, 0, scr
    else:
        n, surf = SMOOTH, pygame.Surface((w * SMOOTH, h * SMOOTH), pygame.SRCALPHA)
    for col, pts, width in shapes:
        pts = [(round((x - x0) * n), round((y - y0) * n)) for x, y in pts]
        width = max(1, round(width * n)) if width else 0
        if len(pts) == 2:
            pygame.draw.line(surf, col, *pts, width)
        else:
            pygame.draw.polygon(surf, col, pts, width)
    if n > 1:       # (shrunk over nothing, its edge colours come out multiplied by their alpha)
        scr.blit(pygame.transform.smoothscale(surf, (w, h)), (x0, y0),
                 special_flags=pygame.BLEND_PREMULTIPLIED)
