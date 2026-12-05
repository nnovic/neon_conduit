"""Voyage's victory lap, past its last gate: festive decorations.

Fireworks burst in the sky over the ground-level runs, an aurora ripples across the sky of
the runs in the air, and strings of coloured lightbulbs line the walls of the tunnels.
All of it is cheap flat drawing (dots, lines, small polygons), laid in the renderer's own
view: the sky's effects turn with the backdrop (heading, roll, rise of the horizon), the
bulbs sit on the tube's rings and fade into its fog.
"""
import math
import random

import pygame

from .geometry import SIDE_MID, SIDES
from .config import FLOOR_A
from .palette import fogged, mix

# ---------------------------------------------------------------- fireworks
SHELL_GAP = (0.25, 0.75)    # seconds between two rockets going up, at random in this range
SHELL_RISE = 0.9            # seconds a rocket climbs before it bursts...
SHELL_BURST = 2.2           # ...and its sparks then fly and fade
SHELL_HIGH = (170, 320)     # pixels above the horizon it bursts (at the game's usual focal)
SHELL_WIDE = (320, 520)     # pixels the burst grows to, across
SHELL_SPARKS = 64           # sparks in a burst
SHELL_FALL = 70.0           # pixels per second squared the sparks sag as they fade
SHELL_SPREAD = 0.45         # rockets go up within this share of the screen's width either side
                            # of the way ahead...
SHELL_FOLLOW = 0.25         # ...and slide across the sky by this share of the view's turning
                            # (1: fixed in the backdrop, but a bend swings them off screen
                            # before they burst; 0: fixed on the screen)
# The sparks shimmer: each one flickers on its own, catching white glints or blinking out for
# an instant, more and more as the burst fades (a crackle of glitter at the end).
SHELL_TWINKLE = 24.0        # times a second each spark's flicker changes
SHELL_GLINT = 0.18          # share of the sparks flashing white at any moment...
SHELL_BLINK = 0.45          # ...and, at the end of the burst, blinked out (none at its start)
SHELL_COLS = (((255, 90, 90), (255, 220, 120)), ((120, 200, 255), (255, 255, 255)),
              ((120, 255, 140), (255, 255, 160)), ((255, 120, 240), (255, 220, 255)),
              ((255, 200, 60), (255, 120, 40)))     # (spark, its bright head) of each kind

# ------------------------------------------------------------------- aurora
AURORA_STEP = 6             # pixels between two columns of the aurora's curtain
AURORA_LOW = 45             # pixels above the horizon of the curtain's lower edge, on average...
AURORA_TALL = 230           # ...and its height, on average (both wave along it and with time)
# Its colours: pure, in rainbow order (red, yellow, green, cyan, blue, magenta, then red
# again), flowing along the curtain and blending into one another as they go, like the
# lightbulbs' chase. Each band, bottom to top: (how much white it has, how strongly it shows
# over the sky): a thin glowing lower edge, solid colour, then fading out at the top.
AURORA_COLS = ((255, 0, 40), (255, 220, 0), (0, 255, 60), (0, 230, 255), (40, 80, 255), (255, 0, 230))
AURORA_HUES = 3.0           # how many colours along the screen's width, about
AURORA_FLOW = 0.6           # how many colours a second flow past a point of the curtain
AURORA_BANDS = ((0.35, 1.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0), (0.0, 0.9),
                (0.0, 0.7), (0.0, 0.45), (0.0, 0.2))
AURORA_DIM = 0.6            # its brightness waves along it down to this at the dimmest (1: even)
AURORA_RAYS = 0.25          # how strongly fine upright rays streak it (0: an even glow)

# -------------------------------------------------------------- lightbulbs
BULB_EVERY = 2              # a string of bulbs round the tube on every this many rings
BULB_COLS = ((255, 70, 70), (255, 210, 50), (70, 235, 100), (70, 150, 255), (235, 90, 255))
BULB_SIZE = 0.09            # a bulb's radius, as a share of the width of its wall panel
BULB_BLINK = 3.0            # the bulbs blink in a chase, stepping this many times a second
BULB_DIM = 0.3              # a bulb that is off still shows this much of its colour
BULB_WIRE = (25, 25, 30)    # the wire they hang on
BULB_WALLS = [s for s in range(SIDES) if abs(SIDE_MID[s]) >= FLOOR_A]   # none on the floor


class Sky:
    """The fireworks going on: the rockets up, each a launch time, a place in the backdrop,
    a height, a size and colours. Kept from frame to frame, with its own random numbers."""

    def __init__(self):
        self.rng = random.Random(1)
        self.shells = []
        self.next_t = None      # game time the next rocket goes up

    def fireworks(self, r, pano, heading, t):
        """Launch rockets as they are due, and draw them for renderer r over backdrop pano."""
        rng = self.rng
        if self.next_t is None or self.next_t > t + SHELL_GAP[1]:   # a new race: start afresh
            self.shells, self.next_t = [], t
        ahead = heading * pano.ppu                  # the backdrop's column straight ahead
        k = r.focal / 600.0
        while self.next_t <= t:
            self.shells.append((self.next_t, ahead, rng.uniform(-SHELL_SPREAD, SHELL_SPREAD) * r.w,
                                rng.uniform(*SHELL_HIGH) * k, rng.uniform(*SHELL_WIDE) * k,
                                rng.choice(SHELL_COLS), rng.uniform(0, 2 * math.pi)))
            self.next_t += rng.uniform(*SHELL_GAP)
        self.shells = [s for s in self.shells if t - s[0] < SHELL_RISE + SHELL_BURST]
        sky = pano.top
        cr, sr, pcx, pcy = r.cr, r.sr, r.pcx, r.pcy
        scr = r.screen

        def at(x, y):                               # off the vanishing point, rolled with the view
            return pcx + x * cr - y * sr, pcy + x * sr + y * cr

        for t0, ahead0, x0, high, wide, (c, head), spin in self.shells:
            age = t - t0
            turned = (ahead - ahead0 + pano.w / 2) % pano.w - pano.w / 2
            x = x0 - SHELL_FOLLOW * turned
            y0 = r.rise                             # the horizon
            if age < SHELL_RISE:                    # the rocket climbing, easing off at the top
                u = age / SHELL_RISE
                y = y0 - high * (1 - (1 - u) ** 2)
                yt = y0 - high * (1 - (1 - max(0.0, u - 0.12)) ** 2)
                pygame.draw.line(scr, head, at(x, yt), at(x, y), 2)
                pygame.draw.circle(scr, (255, 255, 255), at(x, y), 3)
                continue
            u = (age - SHELL_RISE) / SHELL_BURST    # the burst: sparks fly out, slow, sag and fade
            spread = wide * (1 - math.exp(-4 * u)) / 2
            sag = SHELL_FALL * (age - SHELL_RISE) ** 2
            fade = u ** 3
            spark = mix(c, sky, fade)
            tip = mix(head, sky, fade)
            size = 4 if u < 0.3 else 3 if u < 0.6 else 2
            glint = mix((255, 255, 255), sky, fade)
            blink = SHELL_BLINK * u                 # the share blinked out grows as it fades
            cy = y0 - high + sag
            tick = int(t * SHELL_TWINKLE)
            seed = int(t0 * 1000)                   # each shell flickers in its own way
            for j in range(SHELL_SPARKS):
                # A cheap hash of shell, spark and moment: 0 .. 1, new every flicker.
                h = ((seed + j * 7919 + tick * 104729) * 2654435761 % 4294967296) / 4294967296
                if h < blink:
                    continue                        # blinked out for now
                a = spin + 2 * math.pi * j / SHELL_SPARKS
                ca, sa = math.cos(a), math.sin(a)
                p0 = at(x + ca * spread * 0.65, cy + sa * spread * 0.65)
                p1 = at(x + ca * spread, cy + sa * spread)
                flash = h > 1 - SHELL_GLINT
                pygame.draw.line(scr, glint if flash else spark, p0, p1, size)
                pygame.draw.circle(scr, glint if flash else tip, p1, size + (1 if flash else 0))


def aurora(r, pano, heading, t):
    """An aurora rippling across the sky of backdrop pano, for renderer r: a curtain of
    light in columns, bright along its lower edge and fading upwards, its pure colours
    flowing along it like the lightbulbs' chase,
    folding and shimmering as time t goes. It is painted over the sky in colours mixed with
    it, so it shows as light over the backdrop."""
    cr, sr, pcx, pcy = r.cr, r.sr, r.pcx, r.pcy
    k = r.focal / 600.0
    reach = math.hypot(r.w, r.h) / 2 + AURORA_STEP  # enough columns for any roll of the view
    ahead = heading * pano.ppu
    turn = 2 * math.pi / pano.w                     # waves in whole numbers per turn: seamless
    low, tall = AURORA_LOW * k, AURORA_TALL * k
    top, haze = pano.top, pano.fog
    cols = []
    x = -reach
    while x <= reach + AURORA_STEP:
        p = (x + ahead) * turn
        base = low * (1 + 0.35 * math.sin(3 * p + 0.3 * t) + 0.2 * math.sin(8 * p - 0.5 * t))
        height = tall * (1 + 0.3 * math.sin(5 * p + 0.4 * t))
        glow = 0.62 + 0.38 * math.sin(11 * p + 1.3 * t) * math.sin(4 * p - 0.7 * t + 1.0)
        glow *= 1 - AURORA_RAYS * (0.5 + 0.5 * math.sin(97 * p + 2.1 * t) * math.sin(61 * p - 1.7 * t))
        hue = ((x + ahead) / r.w * AURORA_HUES + 0.4 * math.sin(2 * p + 0.2 * t)
               - AURORA_FLOW * t) % len(AURORA_COLS)
        glow = AURORA_DIM + (1 - AURORA_DIM) * max(0.0, min(1.0, glow))
        cols.append((x, r.rise - base, height, glow, hue))
        x += AURORA_STEP
    scr = r.screen
    n, m = len(AURORA_BANDS), len(AURORA_COLS)
    for (x0, y0, h0, g0, hue), (x1, y1, h1, g1, _) in zip(cols, cols[1:]):
        g = (g0 + g1) / 2
        if g < 0.05:
            continue
        base = mix(AURORA_COLS[int(hue)], AURORA_COLS[(int(hue) + 1) % m], hue - int(hue))
        for b, (white, strength) in enumerate(AURORA_BANDS):
            c = mix(base, (255, 255, 255), white)
            f0, f1 = b / n, (b + 1) / n
            quad = ((x0, y0 - h0 * f0), (x1, y1 - h1 * f0), (x1, y1 - h1 * f1), (x0, y0 - h0 * f1))
            up = min(1.0, (r.rise - quad[0][1]) / (r.h * 0.6))
            sky = mix(haze, top, up)                # roughly the sky's colour behind it
            pts = [(pcx + qx * cr - qy * sr, pcy + qx * sr + qy * cr) for qx, qy in quad]
            pygame.draw.polygon(scr, mix(sky, c, g * strength), pts)


def bulbs(r, si, ring, fog):
    """A string of coloured lightbulbs round the tube on the far ring of segment si (screen
    points ring), every BULB_EVERY rings, on the walls but not the floor: a dark wire from
    bulb to bulb, the bulbs blinking in a chase, fading into the fog like the tube."""
    k = si + 1                                      # the far ring's number
    if k % BULB_EVERY or fog >= 1.0:
        return
    scr, fc = r.screen, r.fog_col
    n = k // BULB_EVERY
    step = int(r.game.t * BULB_BLINK)
    pts = []
    for s in BULB_WALLS:
        (ax, ay), (bx, by) = ring[s], ring[s + 1]
        pts.append((s, ((ax + bx) / 2, (ay + by) / 2), math.hypot(bx - ax, by - ay) * BULB_SIZE))
    wire = fogged(BULB_WIRE, 1.0, fog, fc)
    for (s0, p0, _), (s1, p1, _) in zip(pts, pts[1:]):
        if s1 == s0 + 1:                            # no wire across the floor
            pygame.draw.line(scr, wire, p0, p1)
    for s, p, rad in pts:
        c = BULB_COLS[(s + n) % len(BULB_COLS)]
        lit = (s + 2 * n + step) % 4 != 0
        core = fogged(c, 1.0 if lit else BULB_DIM, fog * 0.7, fc)
        if rad < 1.0:
            scr.set_at((int(p[0]), int(p[1])), core)
            continue
        if lit and rad >= 1.5:                      # a soft glow round a lit bulb
            pygame.draw.circle(scr, mix(fc, core, 0.45), p, rad * 2.0)
        pygame.draw.circle(scr, core, p, rad)
