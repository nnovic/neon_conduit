"""3D drawing of the world: tube, open and in-the-air sections, doors, objects, the sled
and its sparks.

Everything is projected by hand with a simple pinhole camera and painted back to
front, segment by segment, so nearer walls hide what lies behind them.
"""
import math
import random

import pygame

from . import config
from .config import (SHADOW_H, SHADOW_LIGHT, BOOST_FOCAL, BOOST_WARP, FLOOR_HW, PLAYER_D, BOOST_HW, CAM_H, CAM_LAG, DOOR_OPEN_AT, DOOR_SLIDE, DRAW, FLOOR_A, FLOOR_Y,
                     FOCAL, HORIZON, LINE_HW, MUZZLE, NEAR, R, SEG, SIDES,
                     SKY_RISE_GAIN, SKY_RISE_MAX, SLED_HW, STAR_R,
                     STAR_REACH, STAR_STRETCH, WALL_H, WALL_T)
from .geometry import (FLOOR_SIDES, OPEN_X, SIDE_A, SIDE_COS, SIDE_LIGHT, SIDE_MID, SIDE_R, SIDE_SIN,
                       TUBE_XS, WALL_COLUMN, bank, clip, wall_xy, wrap)
from . import decor, drones, festive, sled
from .themes import THEMES
from .palette import DOOR_COL, DOOR_EDGE, FLOOR_COLS, FOG, GATE_GLOW, fogged, mix, tube_palette
from .patterns import BY_NAME

# Developer mode: a crosshair on each drone a volley fired now would down.
# A gate's blast as the sled crosses it: shockwaves, the gate's ring rushing on down the track
# ahead, light streaking out from the vanishing point, and a short golden flash
BLAST_TIME = 0.6                    # seconds it lasts
BLAST_RINGS = (0.0, 0.09)           # the shockwaves set off this many seconds after the crossing...
BLAST_AHEAD = 3.0                   # ...from this far ahead of the sled (world units)...
BLAST_SPEED = 170.0                 # ...rushing on this much faster than the sled (units a second)
BLAST_HOT = (255, 255, 225)         # white-hot as they set off...
BLAST_COOL = (255, 140, 30)         # ...cooling to orange as they fade
BLAST_STREAKS = 22                  # streaks of light flying out from the vanishing point...
BLAST_REACH = 760.0                 # ...this many pixels out by the end
BLAST_FLASH = 80                    # the flash: brightness added to the screen at its height (0-255)...
BLAST_FLASH_TIME = 0.22             # ...fading out over this many seconds
HIT_MARK = (90, 255, 140)           # its green ring
HIT_MARK_SIZE = 1.6                 # ring radius, times the drone's projected scale
HIT_MARK_MIN = 7.0                  # smallest ring radius, in pixels (far drones)
# The bulkhead round a door at the end of an outdoor run: a thick slab with the door set
# in it. (x, y) in the door's plane, y down, from the tube's centre;
# depths in units beyond the door (negative: towards the camera).
GATE_W = 1.7 * R            # slab half-width
GATE_TOP = -1.8 * R         # slab top...
GATE_CHAMFER = 0.5 * R      # ...with its upper corners cut off this much
GATE_BOTTOM = 1.8 * R       # the slab reaches this far down, below the road
GATE_DEPTH = 8.0           # slab thickness
GATE_SLAB = [(-GATE_W, GATE_BOTTOM), (-GATE_W, GATE_TOP + GATE_CHAMFER), (-GATE_W + GATE_CHAMFER, GATE_TOP),
             (GATE_W - GATE_CHAMFER, GATE_TOP), (GATE_W, GATE_TOP + GATE_CHAMFER), (GATE_W, GATE_BOTTOM)]
GATE_COLLAR = 1.2          # the door's collar, as a multiple of the tube's cross-section
GATE_METAL = (40, 44, 64)
GATE_HAZE = 0.7            # the haze dims it less than the track: it looms out of it
GATE_LIGHTS = 5             # warning lights over the door, flashing in turn while it slides


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _ray_hit(outer, d):
    """Where the ray from (0, 0) along d leaves the convex polygon outer round (0, 0)."""
    best = None
    for p, q in zip(outer, outer[1:] + outer[:1]):
        e = (q[0] - p[0], q[1] - p[1])
        den = _cross(d, e)
        if abs(den) < 1e-12:
            continue
        t, u = _cross(p, e) / den, _cross(p, d) / den
        if t > 0 and -1e-9 <= u <= 1 + 1e-9 and (best is None or t < best):
            best = t
    return (d[0] * best, d[1] * best)


def _inside(pt, poly):
    """True if point pt is inside polygon poly (even-odd rule)."""
    x, y, ins = pt[0], pt[1], False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            ins = not ins
    return ins


def ring_around(inner, outer):
    """The area between polygon inner and the convex polygon outer round it, as polygons
    pygame can fill: one per edge of inner, out along the rays from the centre (0, 0)
    through its ends to outer, taking in outer's corners in between."""
    polys = []
    for a, b in zip(inner, inner[1:] + inner[:1]):
        a0 = math.atan2(a[1], a[0])
        span = wrap(math.atan2(b[1], b[0]) - a0)
        turn = [(wrap(math.atan2(c[1], c[0]) - a0) * math.copysign(1, span), c) for c in outer]
        corners = [c for t, c in sorted(turn, key=lambda tc: -tc[0]) if 0 < t < abs(span)]
        polys.append([a, b, _ray_hit(outer, b)] + corners + [_ray_hit(outer, a)])
    return polys


GATE_FACE = ring_around(TUBE_XS, GATE_SLAB)                     # the slab's face, mouth cut out
GATE_COLLAR_RING = ring_around(TUBE_XS, [(x * GATE_COLLAR, y * GATE_COLLAR) for x, y in TUBE_XS])
BEAM_GLOW = (255, 200, 50)  # a laser beam's glow...
BEAM_CORE = (255, 255, 220) # ...and its white-hot core
BEAM_R = 0.12               # a beam's glow's half-width, in world units: drawn in perspective,
                            # wide at the guns, a hairline far off (the core's: a third of it);
                            # it thins to nothing as the beam fades (BEAM_TIME)
BEAM_PIECES = 16            # a beam is drawn as this many pieces, narrowing with depth...
BEAM_FOG = 0.8              # ...and fading into the fog like the tube, but at most this far
                            # (0 none, 1 all): its far end still shows, faint
FLARE_R = 1.3               # where a beam hits a drone it flares, this big round its middle
                            # (world units, so smaller further off), shrinking as the beam fades
BEAM_SPAN = 40.0            # a beam's line on screen is read from two of its points this far
                            # apart (world units, within the tube drawn)...
BEAM_FAR = 1e5              # ...and drawn on to this depth: as good as its vanishing point
def star_fan(radius):
    """A five-pointed star pointing ahead, stretched along the track, in surface coordinates
    (along the track, sideways along the wall) around its centre: five convex kites, one per
    point (centre, inner corner, tip, inner corner), each with its reach along the track."""
    pts = []
    for j in range(10):
        ang = j * math.pi / 5
        rr = radius if j % 2 == 0 else radius * 0.42
        pts.append((STAR_STRETCH * rr * math.cos(ang), rr * math.sin(ang)))
    kites = []
    for j in range(0, 10, 2):
        kite = ((0.0, 0.0), pts[(j - 1) % 10], pts[j], pts[j + 1])
        us = [u for u, _ in kite]
        kites.append((kite, min(us), max(us)))
    return kites


FLOOR_EDGES = set(FLOOR_SIDES) | {s + 1 for s in FLOOR_SIDES}    # vertices on the floor

STAR_GLOW = star_fan(STAR_R * 1.4)
STAR_CORE = star_fan(STAR_R)



def _to_line(line, p):
    """Screen distance from point p to the polyline line (a list of (x, y))."""
    best = math.inf
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy = bx - ax, by - ay
        n = dx * dx + dy * dy
        t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n))
        best = min(best, math.hypot(p[0] - ax - dx * t, p[1] - ay - dy * t))
    return best


class Renderer:
    def __init__(self, screen, focal=FOCAL, horizon=HORIZON):
        self.screen = screen
        self.w, self.h = screen.get_size()
        self.cx, self.cy = self.w // 2, int(self.h * horizon)
        self.focal = focal
        star_rng = random.Random(7)
        self.stars = [(star_rng.uniform(-900, 900), star_rng.uniform(-900, 900),
                       star_rng.randint(90, 230)) for _ in range(220)]
        self.panoramas = decor.panoramas(THEMES, focal / FOCAL)
        self.festive_sky = festive.Sky()    # the victory lap's fireworks and comets going on

    def draw(self, game):
        """Draw the world as seen from behind game's sled (no HUD)."""
        self.game = game
        game.view = self                    # its beams hit what they are drawn over here
        scr = self.screen
        tr = game.track
        base = int(game.cam_z // SEG)
        frac = game.cam_z / SEG - base
        tr.ensure(base + DRAW + 2, game.level)
        self._camera(game)
        theme, self.fog_col = self._outdoors(tr, base)
        # The track dipping or climbing tilts the view: the horizon rises or sinks.
        k = self.focal / FOCAL
        self.rise = -SKY_RISE_MAX * k * math.tanh(game.dive * SKY_RISE_GAIN / SKY_RISE_MAX)
        self.festive = game.festive         # Voyage's victory lap: festive decorations
        if theme:
            decor.draw(self, theme, game.heading, self.rise)
            if self.festive:                # fireworks over the ground, an aurora and comets in the air
                if tr.outdoor_kind(self.sky_seg) == "air":
                    festive.aurora(self, theme, game.heading, game.t)
                    self.festive_sky.comets(self, theme, game.heading, game.t)
                else:
                    self.festive_sky.fireworks(self, theme, game.heading, game.t)
        else:
            scr.fill(FOG)
            self._stars(game)

        self.base = base
        self._centre_line(tr, base, frac)
        rings, orings, frames = self._rings(tr, base, frac)

        # Bucket objects per segment so nearer walls correctly hide them.
        buckets = {}
        far_z = (base + DRAW) * SEG
        for o in tr.objects:
            if o.get("kind") == "drone":
                for z, piece in drones.pieces(o, game):     # (a chain: each wagon on its own)
                    if z < far_z:
                        buckets.setdefault(int(z // SEG), []).append((o, piece))
            elif o["z"] < far_z:
                si = int(o["z"] // SEG)
                if o.get("kind") == "boost":
                    si = max(base, si)          # a pad half behind the camera: draw what is left
                buckets.setdefault(si, []).append((o, None))
        for e in game.effects:
            if "follow" not in e:                   # bursts riding on the sled are drawn with it
                buckets.setdefault(int(e["z"] // SEG), []).append((e, None))

        # Past the door at the end of an outdoor run, the tube is only seen from inside,
        # through the door's mouth: it is painted on a layer, cut to the mouth.
        gate = next((i for i in range(DRAW) if (i - frac) * SEG > NEAR and tr.is_door(base + i)
                     and base + i > 0 and tr.outdoor(base + i - 1)), None)
        inside = self._inside_begin(frames[gate]) if gate is not None else None

        for i in range(DRAW - 1, -1, -1):
            si = base + i
            if gate is not None and i > gate and inside is False:
                continue                                    # the mouth is off-screen
            if (i + 1 - frac) * SEG > NEAR:
                fog = min(1.0, (max(0.0, i - frac) / DRAW) ** 1.3 * 1.15)
                if tr.open[si]:
                    self._open_segment(tr, si, orings[i], orings[i + 1], fog)
                elif tr.air[si]:
                    self._air_segment(tr, si, rings[i], rings[i + 1], fog)
                else:
                    self._tube_segment(tr, si, rings[i], rings[i + 1], fog)
                if config.DEVELOPER_MODE and tr.bend(si) > 0.25:
                    self._fast_line(tr, si, fog)
                self._hint_stars(tr, si)
            for o, piece in buckets.get(si, ()):
                self._object(o, piece)
            if i == gate and inside:
                self._inside_end(inside)
            if tr.is_door(si) and (i - frac) * SEG > NEAR:
                if si > 0 and tr.outdoor(si - 1):
                    self._bulkhead(frames, i, si, max(0.0, i - frac) / DRAW)
                self._door(frames[i], si, max(0.0, i - frac) / DRAW)

        self._beams(game)
        self._blast(game)
        sled.draw(self, game)
        if config.DEVELOPER_MODE:
            self._hit_marks(game)
        self._sparks(game)
        self._blast_flash(game)
        if game.flash > 0:
            veil = pygame.Surface((self.w, self.h))
            veil.fill((255, 60, 40))
            veil.set_alpha(int(400 * game.flash))
            scr.blit(veil, (0, 0))

    # ------------------------------------------------------------- camera
    def _camera(self, game):
        """Camera position in the cross-section, its roll, and the screen centre."""
        # Camera sits above the surface part of the way round to the sled, rolled to
        # match that spot: level on the floor, banked on the walls. Lagging behind the
        # sled like this lets it swing out towards the sides of the screen. The lag
        # fades out towards the ceiling, so looping right round the tube stays smooth.
        w = wrap(game.roll)
        cam_a = w - CAM_LAG * math.sin(w)
        tilt = cam_a * bank(cam_a) * (1.0 - game.flat)
        self.cr, self.sr = math.cos(tilt), math.sin(tilt)
        self.camx, self.camy = wall_xy(cam_a, 0.0, CAM_H, rigid=True, flat=game.flat)
        ox_s = oy_s = 0
        if game.shake > 0:
            ox_s = random.uniform(-1, 1) * 22 * game.shake
            oy_s = random.uniform(-1, 1) * 22 * game.shake
        self.pcx, self.pcy = self.cx + ox_s, self.cy + oy_s
        self.f = self.focal * (1 + (BOOST_FOCAL - 1) * game.view_rush)   # wider the faster...
        self.warp = BOOST_WARP * game.view_rush                          # ...and bent the more

    def scale(self, d):
        """Screen pixels per world unit at depth d: f / d, bent by the boost's warp (see
        BOOST_WARP), which leaves the sled's depth as it is."""
        if self.warp:
            return self.f / d * (PLAYER_D / d) ** self.warp
        return self.f / d

    def depth(self, k):
        """The depth at which scale is k: scale's inverse."""
        if self.warp:
            return (self.f * PLAYER_D ** self.warp / k) ** (1 / (1 + self.warp))
        return self.f / k

    def _outdoors(self, tr, base):
        """The backdrop to show, and the colour of the fog.

        An outdoor run's backdrop shows while the run is in view; its haze takes over the fog
        gradually as the run comes closer, and gives way again after it's left behind.
        """
        fade_in, fade_out = 30, 12                  # segments
        ahead = next((i for i in range(DRAW) if tr.outdoor(base + i)), None)
        behind = next((j for j in range(1, fade_out + 1) if base >= j and tr.outdoor(base - j)), None)
        theme, haze, amount = None, FOG, 0.0
        self.sky_seg = None                         # the segment whose backdrop shows
        if ahead is not None:
            self.sky_seg = base + ahead
            theme = self.panoramas[tr.outdoor_theme(base + ahead)]
            haze, amount = theme.fog, max(0.0, 1.0 - ahead / fade_in)
        if behind is not None and 1.0 - behind / fade_out > amount:
            haze, amount = self.panoramas[tr.outdoor_theme(base - behind)].fog, 1.0 - behind / fade_out
        return theme, mix(FOG, haze, amount)

    def _stars(self, game):
        """Stars at the far end of the tube, when no outdoor backdrop is in view."""
        cr, sr, pcx, pcy = self.cr, self.sr, self.pcx, self.pcy
        hs = game.heading * 140.0
        for x, y, b in self.stars:
            y += self.rise
            x = (x - hs + 900) % 1800 - 900
            sx = pcx + x * cr - y * sr
            sy = pcy + x * sr + y * cr
            if 0 <= sx < self.w and 0 <= sy < self.h:
                self.screen.set_at((int(sx), int(sy)), (b, b, b))

    def _centre_line(self, tr, base, frac):
        """Tube centre line at each drawn ring, relative to the camera and tangent-aligned.

        The tube turns by curv / pitch[s] at ring s + 1, as straight beams see it (Game._fly):
        segment base + i heads dx, dy off the camera's segment. The camera's heading turns
        smoothly across its segment (frac of the way to the next one's), so passing a ring
        moves nothing on screen: the ship and the beams don't jump there."""
        rcx, rcy = [0.0] * (DRAW + 1), [0.0] * (DRAW + 1)
        x = y = dx = dy = 0.0
        sx0, sy0 = frac * tr.curv[base], frac * tr.pitch[base]
        last = len(tr.curv) - 1
        for i in range(DRAW + 1):
            rcx[i] = x - sx0 * (i - frac)
            rcy[i] = y - sy0 * (i - frac)
            x += dx
            y += dy
            s = min(base + i, last)
            dx += tr.curv[s]
            dy += tr.pitch[s]
        self.rcx, self.rcy = rcx, rcy

    def _centre(self, z):
        f = z / SEG - self.base
        i = max(0, min(DRAW - 1, int(f)))
        t = f - i
        rcx, rcy = self.rcx, self.rcy
        return rcx[i] + (rcx[i + 1] - rcx[i]) * t, rcy[i] + (rcy[i + 1] - rcy[i]) * t

    def proj(self, z, a, lat=0.0, h=0.0, rigid=False, flat=None):
        """Screen point (x, y, scale) at depth z, or None behind the camera; see wall_xy
        for a / lat / h / rigid / flat."""
        game = self.game
        if z - game.cam_z < NEAR:
            return None
        if flat is None:
            flat = 1.0 if game.track.open[int(z // SEG)] else 0.0
        return self.proj_xy(z, *wall_xy(a, lat, h, rigid, flat))

    def shadow(self, z, a, shape, flat=None):
        """A shadow on the surface under something at depth z, angle a round the tube: the
        polygon shape, (along the track, across it) points in world units round (z, a),
        laid on the surface. It darkens what is there (multiplied by SHADOW_LIGHT): the
        floor's lines and colours still show through, only dimmer. Drawn on a scratch
        surface no bigger than its box on screen, so it stays cheap. Nothing if any of it
        is behind the camera."""
        pts = [self.proj(z + dz, a, lat, SHADOW_H, False, flat) for dz, lat in shape]
        if not all(pts):
            return
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        box = pygame.Rect(int(min(xs)), int(min(ys)), 0, 0)
        box.width, box.height = int(max(xs)) - box.x + 2, int(max(ys)) - box.y + 2
        box = box.clip(self.screen.get_rect())
        if not box.width or not box.height:
            return
        dim = round(255 * SHADOW_LIGHT)
        surf = pygame.Surface(box.size)
        surf.fill((255, 255, 255))
        pygame.draw.polygon(surf, (dim, dim, dim), [(x - box.x, y - box.y) for x, y in zip(xs, ys)])
        self.screen.blit(surf, box.topleft, special_flags=pygame.BLEND_RGB_MULT)

    def proj_xy(self, z, wx, wy):
        """Screen point (x, y, scale) of cross-section point (wx, wy) at depth z, or None."""
        d = z - self.game.cam_z
        if d < NEAR:
            return None
        ccx, ccy = self._centre(z)
        px = ccx + wx - self.camx
        py = ccy + wy - self.camy
        k = self.scale(d)
        cr, sr = self.cr, self.sr
        return self.pcx + k * (px * cr - py * sr), self.pcy + k * (px * sr + py * cr), k

    def _rings(self, tr, base, frac):
        """Screen outline of every drawn ring: as tube, as open section, and its frame."""
        cr, sr, pcx, pcy = self.cr, self.sr, self.pcx, self.pcy
        rings, orings, frames = [], [], []
        for i in range(DRAW + 1):
            d = max(NEAR, (i - frac) * SEG)
            k = self.scale(d)
            ox, oy = self.rcx[i] - self.camx, self.rcy[i] - self.camy
            frames.append((ox, oy, k))
            pts = []
            for s in range(SIDES + 1):
                px = ox + SIDE_R[s] * SIDE_SIN[s]
                py = oy + SIDE_R[s] * SIDE_COS[s]
                pts.append((pcx + k * (px * cr - py * sr), pcy + k * (px * sr + py * cr)))
            rings.append(pts)
            # Open-section outline at this ring: floor vertices, then the two kerb tops
            # (inner edges, then outer edges).
            hw = tr.width[base + i]
            py = oy + FLOOR_Y
            opts = [(pcx + k * ((ox + f * hw) * cr - py * sr), pcy + k * ((ox + f * hw) * sr + py * cr))
                    for f in OPEN_X]
            py -= WALL_H
            for f in (-1.0, 1.0, -1.0, 1.0):
                px = ox + f * (hw if len(opts) < len(OPEN_X) + 2 else hw + WALL_T)
                opts.append((pcx + k * (px * cr - py * sr), pcy + k * (px * sr + py * cr)))
            orings.append(opts)
        return rings, orings, frames

    # ----------------------------------------------------------- segments
    def _tube_segment(self, tr, si, r0, r1, fog):
        band = si // 2
        gate_glow = tr.gate_glow(si)
        # One colour scheme and pattern per stretch of tube: they only change out in the open.
        pattern = BY_NAME[tr.tube_style(si)]
        pal = tube_palette(tr.zone(si), pattern.contrast)
        for s in range(SIDES):
            if gate_glow:
                c = GATE_GLOW
            elif abs(SIDE_MID[s]) < FLOOR_A:
                c = FLOOR_COLS[band & 1]
            else:
                c = mix(pal[0], pal[1], pattern.shade(si, WALL_COLUMN[s], self.game.t))
            pygame.draw.polygon(self.screen, fogged(c, SIDE_LIGHT[s], fog, self.fog_col),
                                (r0[s], r0[s + 1], r1[s + 1], r1[s]))
        if self.festive:                    # the victory lap: strings of lightbulbs
            festive.bulbs(self, si, r1, fog)

    def _open_segment(self, tr, si, r0, r1, fog):
        band = si // 2
        gate_glow = tr.gate_glow(si)
        off = FLOOR_SIDES[0]
        for s in FLOOR_SIDES:
            c = GATE_GLOW if gate_glow else FLOOR_COLS[band & 1]
            pygame.draw.polygon(self.screen, fogged(c, SIDE_LIGHT[s], fog, self.fog_col),
                                (r0[s - off], r0[s - off + 1], r1[s - off + 1], r1[s - off]))
        # Upright kerbs at the floor edges: too steep to ride up. Inner face, then top.
        c = GATE_GLOW if gate_glow else tr.kerb_col(si, band)
        nf = len(OPEN_X)
        for c, lt, quads in ((c, 0.72, ((0, nf), (nf - 1, nf + 1))),
                             (mix(c, (255, 250, 225), 0.35), 1.0, ((nf, nf + 2), (nf + 1, nf + 3)))):
            col = fogged(c, lt, fog, self.fog_col)
            for v, t in quads:
                pygame.draw.polygon(self.screen, col, (r0[v], r0[t], r1[t], r1[v]))

    def _air_segment(self, tr, si, r0, r1, fog):
        """A see-through stretch of tube, up in the air: only its edges, as glowing lines,
        so the backdrop shows through. Lines along every edge, a ring every other segment;
        the floor's edges are brighter, to read which way is down."""
        if fog >= 1.0:
            return
        scr = self.screen
        pal = tube_palette(tr.zone(si))
        wall = mix(pal[1], (255, 255, 255), 0.3)
        floor = mix(pal[1], (255, 255, 255), 0.75)
        near = (1.0 - fog) ** 2
        wide = 1 + int(2.5 * near)                  # thicker close up
        halo = wide + 2
        fc = self.fog_col
        gate = tr.gate_glow(si)
        edges = [(r0[s], r1[s], floor if s in FLOOR_EDGES else wall) for s in range(SIDES)]
        if gate or si % 2 == 0:
            ring = GATE_GLOW if gate else wall
            edges += [(r0[s], r0[s + 1], ring) for s in range(SIDES)]
        for p0, p1, c in edges:
            core = fogged(c, 1.0, fog, fc)
            pygame.draw.line(scr, mix(fc, core, 0.4), p0, p1, halo)       # a soft glow...
            pygame.draw.line(scr, core, p0, p1, wide)                     # ...and the line

    def _fast_line(self, tr, si, fog):
        """The fast line (developer mode): cyan while the sled is on it, amber when it has strayed."""
        c = (255, 170, 40) if self.game.off_line > 0.05 else (80, 230, 255)
        col = fogged(c, 0.75 + 0.25 * ((si // 2) & 1), fog, self.fog_col)
        fl = 1.0 if tr.open[si] else 0.0
        z0, a0, a1 = si * SEG, tr.line(si), tr.line(si + 1)
        proj = self.proj
        q = (proj(z0, a0, -LINE_HW, 0.06, False, fl), proj(z0, a0, LINE_HW, 0.06, False, fl),
             proj(z0 + SEG, a1, LINE_HW, 0.06, False, fl), proj(z0 + SEG, a1, -LINE_HW, 0.06, False, fl))
        if all(q):
            pygame.draw.polygon(self.screen, col, [p[:2] for p in q])

    # ------------------------------------------------------------ objects
    def _object(self, o, piece=None):
        scr, proj = self.screen, self.proj
        kind = o.get("kind")
        z = o["z"]
        if kind == "boost":
            a, hw = o["a"], BOOST_HW
            z0 = max(z, self.game.cam_z + NEAR + 0.05)          # cut off where it passes the camera
            if z0 >= z + 10:
                return
            q = [proj(z0, a, -hw, 0.15), proj(z0, a, hw, 0.15),
                 proj(z + 10, a, hw, 0.15), proj(z + 10, a, -hw, 0.15)]
            if all(q):
                pulse = 0.6 + 0.4 * math.sin(self.game.t * 12)
                pygame.draw.polygon(scr, (int(60 * pulse), int(255 * pulse), int(120 * pulse)),
                                    [p[:2] for p in q])
                tip, l, r_ = proj(z + 8, a, 0, 0.2), proj(z + 3, a, -1.3, 0.2), proj(z + 3, a, 1.3, 0.2)
                if tip and l and r_:
                    pygame.draw.polygon(scr, (10, 60, 30), (tip[:2], l[:2], r_[:2]))
        elif kind == "drone":
            drones.shadow(self, o, piece)
            drones.draw(self, o, piece)
        elif kind == "gate":
            tr = self.game.track
            if tr.open[int(z // SEG)]:
                # No tube to ring: a goalpost arch from kerb to kerb.
                hw = tr.hw_at(z)
                pts = [proj(z, 0.0, x, h) for x, h in ((-hw, 0.0), (-hw, 9.0), (hw, 9.0), (hw, 0.0))]
            else:
                pts = [proj(z, a, 0.0, 0.3) for a in SIDE_A]
            if all(pts):
                pygame.draw.lines(scr, (255, 255, 160), False, [p[:2] for p in pts],
                                  max(2, int(pts[0][2] * 0.5)))
        elif kind == "finish":
            # A level's finish line: a chequered band across the floor, under a ring.
            tr = self.game.track
            flat = 1.0 if tr.open[int(z // SEG)] else 0.0
            hw = tr.hw_at(z) if flat else FLOOR_HW
            cells = 8
            for row in range(2):
                for c in range(cells):
                    x0, x1 = -hw + 2 * hw * c / cells, -hw + 2 * hw * (c + 1) / cells
                    z0, z1 = z + row * 1.5, z + (row + 1) * 1.5
                    q = [proj(z0, 0.0, x0, 0.12, False, flat), proj(z0, 0.0, x1, 0.12, False, flat),
                         proj(z1, 0.0, x1, 0.12, False, flat), proj(z1, 0.0, x0, 0.12, False, flat)]
                    if all(q):
                        col = (240, 240, 250) if (c + row) % 2 else (20, 20, 30)
                        pygame.draw.polygon(scr, col, [p[:2] for p in q])
            if not flat:
                pts = [proj(z, a, 0.0, 0.3) for a in SIDE_A]
                if all(pts):
                    pygame.draw.lines(scr, (120, 255, 160), False, [p[:2] for p in pts],
                                      max(2, int(pts[0][2] * 0.5)))
        elif "age" in o:                                      # explosion (or exhaust burst)
            p = proj(z, o["a"], 0.0, o.get("h", 1.5), True)
            if p:
                t = o["age"] / o.get("life", 0.45)
                c0, c1 = o.get("cols", ((255, 255, 200), (255, 60, 0)))
                k = p[2] * o.get("size", 1.0)
                pygame.draw.circle(scr, mix(c0, c1, t), p[:2],
                                   max(2, k * (0.6 + 3.5 * t)), max(1, int(k * 0.5 * (1 - t)) + 1))

    def _blast(self, game):
        """A gate's blast, just crossed: shockwaves (the gate's ring, round the tube or an
        arch over the road) rushing on down the track and fading, and streaks of light flying
        out from the vanishing point. Lines only: cheap."""
        if game.blast_t is None or not 0 <= game.t - game.blast_t < BLAST_TIME:
            return
        age = game.t - game.blast_t
        scr, tr = self.screen, game.track
        for delay in BLAST_RINGS:
            t = (age - delay) / (BLAST_TIME - delay)
            if not 0 <= t < 1:
                continue
            z = game.sled_z + BLAST_AHEAD + BLAST_SPEED * (age - delay)
            if int(z // SEG) + 1 >= len(tr.curv):
                continue
            if tr.open[int(z // SEG)]:
                hw = tr.hw_at(z)
                pts = [self.proj(z, 0.0, x, h) for x, h in ((-hw, 0.0), (-hw, 9.0), (hw, 9.0), (hw, 0.0))]
            else:
                pts = [self.proj(z, a, 0.0, 0.3) for a in SIDE_A]
            if all(pts):
                pygame.draw.lines(scr, mix(BLAST_HOT, BLAST_COOL, t), False, [p[:2] for p in pts],
                                  max(1, int(pts[0][2] * 0.9 * (1 - t))))
        # The streaks: the same pattern all through one blast (seeded by its time), each
        # flying out at its own pace, shortening and thinning as it goes
        t = age / BLAST_TIME
        rng = random.Random(int(game.blast_t * 1000))
        col = mix(BLAST_HOT, BLAST_COOL, t)
        for _ in range(BLAST_STREAKS):
            ang = rng.uniform(0, 2 * math.pi)
            pace = rng.uniform(0.5, 1.0)
            r0 = 30 + BLAST_REACH * pace * t ** 0.6
            r1 = r0 + (90 * pace + 20) * (1 - t)
            c, s = math.cos(ang), math.sin(ang)
            pygame.draw.line(scr, col, (self.pcx + c * r0, self.pcy + s * r0),
                             (self.pcx + c * r1, self.pcy + s * r1), max(1, round(3 * (1 - t))))

    def _blast_flash(self, game):
        """The golden flash of a gate's blast, added over the whole screen as it is crossed."""
        if game.blast_t is None:
            return
        age = game.t - game.blast_t
        if 0 <= age < BLAST_FLASH_TIME:
            v = BLAST_FLASH * (1 - age / BLAST_FLASH_TIME) ** 2
            self.screen.fill((int(v), int(v * 0.8), int(v * 0.35)), special_flags=pygame.BLEND_ADD)

    def _beams(self, game):
        """The laser beams glowing from the guns, drawn over the world: each from its gun's
        muzzle, as the guns are now, to the drone it hit or on to its vanishing point. For
        depth, a beam narrows in perspective (as wide as a real one of half-width BEAM_R) and
        fades into the fog with distance; it flares where it hits a drone."""
        z0 = game.sled_z + MUZZLE
        scr = self.screen
        for b in game.beams:
            x, y = wall_xy(game.theta, b["side"], 1.0, True, game.flat)
            ends = self.beam_ends(z0, x, y, b["vx"], b["vy"], b["end"])
            if not ends:
                continue
            ((sx, sy), da), ((ex, ey), far) = ends
            if b["end"] is None:
                # Its vanishing point stays where it was on screen as it was fired, while the
                # beam glows: in a turn the view swings, and the beams' meeting point would
                # slide. (A beam that hit a drone ends on it, where it explodes.)
                ex, ey = b.setdefault("vp", (ex, ey))
            left = 1 - b["age"] / b["life"]                 # it thins out as it fades
            length = math.hypot(ex - sx, ey - sy) or 1.0
            nx, ny = -(ey - sy) / length, (ex - sx) / length    # across the beam, on screen
            # Pieces evenly spread in depth (more of them near, where it is wide). On a
            # straight line in perspective, depth d lies t of the way along, t as below.
            span = 1 / da - 1 / far
            prev = None
            for j in range(BEAM_PIECES + 1):
                d = da * (far / da) ** (j / BEAM_PIECES)
                t = (1 / da - 1 / d) / span if span else 0.0
                h = BEAM_R * self.scale(d) * left
                cur = (sx + (ex - sx) * t, sy + (ey - sy) * t, h, d)
                if prev:
                    fog = BEAM_FOG * self._fog_at((prev[3] * cur[3]) ** 0.5)
                    for col, k in ((BEAM_GLOW, 1.0), (BEAM_CORE, 1 / 3)):
                        c = fogged(col, 1.0, fog, self.fog_col)
                        h0, h1 = prev[2] * k, cur[2] * k
                        if h0 < 0.6:                        # thinner than a pixel: a hairline
                            pygame.draw.line(scr, c, prev[:2], cur[:2], 1)
                        else:
                            pygame.draw.polygon(scr, c, (
                                (prev[0] + nx * h0, prev[1] + ny * h0), (cur[0] + nx * h1, cur[1] + ny * h1),
                                (cur[0] - nx * h1, cur[1] - ny * h1), (prev[0] - nx * h0, prev[1] - ny * h0)))
                prev = cur
            if b["end"] is not None:                        # the flare on the drone hit
                r = FLARE_R * self.scale(far) * left
                fog = BEAM_FOG * self._fog_at(far)
                if r >= 1:
                    pygame.draw.circle(scr, fogged(BEAM_GLOW, 1.0, fog, self.fog_col), (ex, ey), r)
                    pygame.draw.circle(scr, fogged(BEAM_CORE, 1.0, fog, self.fog_col), (ex, ey), r * 0.5)

    @staticmethod
    def _fog_at(d):
        """How far into the fog (0 to 1) something d ahead of the camera is, as the tube's
        segments are fogged (see draw)."""
        return min(1.0, (max(0.0, d / SEG) / DRAW) ** 1.3 * 1.15)

    def beam_target(self, x, y, vx, vy, z0, gone=()):
        """The nearest drone a beam from (x, y) at depth z0 with drift (vx, vy), drawn on to
        its vanishing point as _beams draws it, lies over on screen: the beam's glow touches
        the drone's drawn shape (a disc as wide as the drone, at least 2 pixels), wherever the
        two are in depth. Seen as last drawn. Drones whose ids are in gone are skipped, and so
        are those the guns can't hit as aimed (Game.beam_can_hit); hidden ones (in a bend,
        behind the wall) count too."""
        game = self.game
        line = self.beam_line(z0, x, y, vx, vy)
        if len(line) < 2:
            return None
        far = game.cam_z + DRAW * SEG                   # drones further are not drawn
        best = None
        for o in game.track.objects:
            z = o["z"]
            if (o["kind"] != "drone" or not z0 < z < far or (best and z >= best["z"])
                    or id(o) in gone or not drones.shootable(o) or not game.beam_can_hit(o)):
                continue
            p = self.proj(z, o["a"], 0.0, drones.height(o), True)
            if p and _to_line(line, p) < max(2.0, p[2] * (1.0 + drones.reach(o))) + BEAM_R * p[2]:
                best = o
        return best

    def beam_line(self, z0, x, y, vx, vy, end=None):
        """The two screen points of beam_ends, [] if it can't be seen."""
        ends = self.beam_ends(z0, x, y, vx, vy, end)
        return [p for p, _ in ends] if ends else []

    def beam_ends(self, z0, x, y, vx, vy, end=None):
        """The ends on screen, with their depths ahead of the camera, ((x, y), d) twice, of a
        straight beam from cross-section point (x, y) at depth z0 with
        drift (vx, vy), up to depth end, or with end None on to its vanishing point; None if
        it can't be seen. The view draws the tube's centre turning just as the beam drifts back
        from it, so in the camera's frame the beam is a straight line: read from two points,
        its place at any depth d is drawn at scale(d) times it. Only its two ends are drawn,
        joined straight: the boost's warp (see scale) would bend it, and a laser stays straight."""
        game = self.game
        za = max(z0, game.cam_z + NEAR + 0.5)
        zb = za + BEAM_SPAN
        q = []
        for z in (za, zb):
            p = self.proj_xy(z, *game._beam_at(x, y, vx, vy, z0, z))
            if not p:
                return None
            q.append(((p[0] - self.pcx) / p[2], (p[1] - self.pcy) / p[2]))
        da = za - game.cam_z
        far = end - game.cam_z if end is not None else BEAM_FAR
        if far <= da:
            return None
        pts = []
        for d in (da, far):
            u, k = (d - da) / BEAM_SPAN, self.scale(d)
            pts.append(((self.pcx + k * (q[0][0] + (q[1][0] - q[0][0]) * u),
                         self.pcy + k * (q[0][1] + (q[1][1] - q[0][1]) * u)), d))
        return pts

    def _hint_stars(self, tr, si):
        """The parts of hint stars that lie on segment si, painted on its surface.

        Stars are longer than a segment, so each is sliced at segment boundaries and
        every slice is drawn in its own segment's turn: nearer surfaces then hide
        exactly what they should, no more.
        """
        lo, hi = si * SEG, (si + 1) * SEG
        if hi - self.game.cam_z < NEAR:
            return                                  # all of it behind the camera
        draw, proj_xy = pygame.draw.polygon, self.proj_xy
        for k in range(int((lo - STAR_REACH) // SEG), int((hi + STAR_REACH) // SEG) + 1):
            if k < 0 or not tr.has_star(k):
                continue
            zk, a = k * SEG, tr.line(k)
            fl = 1.0 if tr.open[k] else 0.0
            # The slice of the star on this segment, a little past the far boundary, over
            # the seam the surface leaves there.
            u0, u1 = lo - zk, hi + 0.4 - zk
            tw = 0.5 + 0.5 * math.sin(self.game.t * 8 + k)               # twinkle, 0 .. 1
            for fan, h, col in ((STAR_GLOW, 0.04, mix((110, 80, 15), (170, 125, 25), tw)),
                                (STAR_CORE, 0.08, mix((240, 200, 60), (255, 245, 170), tw))):
                seen = {}                           # surface point -> screen point, this slice
                for kite, ku0, ku1 in fan:
                    if ku1 <= u0 or ku0 >= u1:
                        continue                    # none of this point on the slice
                    piece = kite
                    if ku0 < u0:
                        piece = clip(piece, u0, False)
                    if ku1 > u1:
                        piece = clip(piece, u1, True)
                    if len(piece) < 3:
                        continue
                    pts = []
                    for uv in piece:
                        p = seen.get(uv)
                        if p is None:
                            p = seen[uv] = proj_xy(zk + uv[0], *wall_xy(a, uv[1], h, False, fl))
                        if p is None:
                            break
                        pts.append(p[:2])
                    else:
                        draw(self.screen, col, pts)

    def _inside_begin(self, frame):
        """Start painting on the layer for the inside of the tube beyond a door at frame:
        the box round the door's mouth on screen, or False if the mouth is off-screen."""
        ox, oy, k = frame
        cr, sr, pcx, pcy = self.cr, self.sr, self.pcx, self.pcy
        mouth = [(pcx + k * ((ox + x) * cr - (oy + y) * sr), pcy + k * ((ox + x) * sr + (oy + y) * cr))
                 for x, y in TUBE_XS]
        xs, ys = [p[0] for p in mouth], [p[1] for p in mouth]
        box = pygame.Rect(int(min(xs)) - 1, int(min(ys)) - 1, int(max(xs) - min(xs)) + 3,
                          int(max(ys) - min(ys)) + 3).clip(self.screen.get_rect())
        if not box.w or not box.h:
            return False
        if getattr(self, "_inside", None) is None or self._inside.get_size() != self.screen.get_size():
            self._inside = pygame.Surface(self.screen.get_size())
            self._inside.set_colorkey((0, 0, 0))
            self._inside_mask = pygame.Surface(self.screen.get_size())
        layer = self._inside
        layer.set_clip(box)
        layer.fill(FOG)
        self._real_screen, self.screen = self.screen, layer
        return box, mouth

    def _inside_end(self, inside):
        """Cut the inside of the tube to the door's mouth and lay it on the screen."""
        box, mouth = inside
        layer, mask = self.screen, self._inside_mask
        self.screen = self._real_screen
        mask.set_clip(box)
        mask.fill((0, 0, 0))
        pygame.draw.polygon(mask, (255, 255, 255), mouth)
        layer.blit(mask, box, box, special_flags=pygame.BLEND_MULT)   # black outside the mouth...
        self.screen.blit(layer, box, box)                             # ...which is see-through
        layer.set_clip(None)

    def _bulkhead(self, frames, i, si, depth):
        """The structure round a door at the end of an outdoor run: a slab with the tube's
        mouth cut through it, neon trim in the colours of the tube beyond, and warning
        lights that flash in turn while the door slides."""
        scr = self.screen
        cr, sr, pcx, pcy = self.cr, self.sr, self.pcx, self.pcy
        ox, oy, k = frames[i]
        d = self.depth(k)
        # Built straight along the track's heading at the door, whatever it does beyond.
        j0, j1 = (i, i + 1) if i + 1 < len(frames) else (i - 1, i)
        dox, doy = (frames[j1][0] - frames[j0][0]) / SEG, (frames[j1][1] - frames[j0][1]) / SEG
        fog = GATE_HAZE * min(1.0, depth ** 1.3 * 1.15)
        fc = self.fog_col
        if depth >= 1.0:
            return

        def at(pts, n):
            kk = self.scale(d + n)
            cx, cy = ox + dox * n, oy + doy * n
            return [(pcx + kk * ((cx + x) * cr - (cy + y) * sr), pcy + kk * ((cx + x) * sr + (cy + y) * cr))
                    for x, y in pts]

        # Close up the mouth fills the screen and all of this is out of sight.
        mouth = at(TUBE_XS, 0.0)
        if all(_inside(c, mouth) for c in ((0, 0), (self.w, 0), (0, self.h), (self.w, self.h))):
            return

        def fill(col, pts):
            """Fill a polygon, cut to the screen first: close up the bulkhead's are huge."""
            for c, below, axis in ((-2, False, 0), (self.w + 2, True, 0), (-2, False, 1), (self.h + 2, True, 1)):
                pts = clip(pts, c, below, axis)
                if len(pts) < 3:
                    return
            pygame.draw.polygon(scr, col, pts)

        def area(poly):
            return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]))

        def sides(outline, n0, n1, col):
            """The sides of outline pushed from depth n0 back to n1 (only those facing the camera)."""
            front, back = at(outline, n0), at(outline, n1)
            facing = area(front)
            m = len(outline)
            for a in range(m):
                b = (a + 1) % m
                quad = [front[a], front[b], back[b], back[a]]
                if area(quad) * facing >= 0:
                    continue
                (x0, y0), (x1, y1) = outline[a], outline[b]
                ln = math.hypot(x1 - x0, y1 - y0) or 1.0
                up = max(0.0, (x1 - x0) / ln)           # outward normal pointing up: lit from above
                fill(fogged(col, 0.55 + 0.6 * up, fog, fc), quad)
            return front

        pal = tube_palette(self.game.track.zone(si))
        neon = mix(pal[1], (255, 255, 255), 0.35)

        def glow_line(surf, pts, width, closed=False):
            """A neon tube: a wide soft halo, then a bright core."""
            core = fogged(neon, 1.0, fog * 0.6, fc)
            draw = (lambda c, w: pygame.draw.lines(surf, c, True, pts, w)) if closed else \
                   (lambda c, w: pygame.draw.line(surf, c, pts[0], pts[1], w))
            draw(mix(fogged(GATE_METAL, 1.0, fog, fc), core, 0.45), max(3, int(width * 2.6)))
            draw(core, max(1, int(width)))

        dist = si * SEG - self.game.sled_z
        sliding = 0.0 < DOOR_OPEN_AT - dist < DOOR_SLIDE
        wide = k * 0.45
        sides(GATE_SLAB, 0.0, GATE_DEPTH, GATE_METAL)
        col = fogged(GATE_METAL, 1.0, fog, fc)
        for piece in GATE_FACE:
            fill(col, at(piece, 0.0))
        # A neon bar under the lintel.
        bar = at([(-GATE_W + GATE_CHAMFER, GATE_TOP + 0.2 * R), (GATE_W - GATE_CHAMFER, GATE_TOP + 0.2 * R)], 0.0)
        glow_line(scr, bar, k * 0.6)
        # Warning lights over the door: dim at rest, a chase of flashes while it slides.
        for n in range(GATE_LIGHTS):
            x = (n - (GATE_LIGHTS - 1) / 2) * 0.45 * R
            lit = sliding and (int(self.game.t * 14) - n) % 3 == 0
            c = (255, 210, 70) if lit else (120, 80, 20)
            p = at([(x, -1.38 * R)], 0.0)[0]
            pygame.draw.circle(scr, fogged(c, 1.0, fog * (0.5 if lit else 1.0), fc), p, max(1, int(k * 0.6)))
        # The collar round the door, with neon on its outer edge.
        col = fogged(GATE_METAL, 1.7, fog, fc)
        for piece in GATE_COLLAR_RING:
            fill(col, at(piece, 0.0))
        glow_line(scr, at([(x * GATE_COLLAR, y * GATE_COLLAR) for x, y in TUBE_XS], 0.0), wide, closed=True)

    def _door(self, frame, i, depth):
        """Sliding door across the mouth of segment i; it parts as the sled draws near.

        The panels are laid out in the door's own frame, tilted by its random angle:
        they split along that frame's vertical and slide apart along its horizontal.
        """
        ox, oy, k = frame
        cr, sr, pcx, pcy = self.cr, self.sr, self.pcx, self.pcy
        phi = self.game.track.door_angle(i)
        dc, ds = math.cos(phi), math.sin(phi)

        def to_screen(pts):
            out = []
            for u, v in pts:
                x, y = ox + u * dc - v * ds, oy + u * ds + v * dc
                out.append((pcx + k * (x * cr - y * sr), pcy + k * (x * sr + y * cr)))
            return out

        shape = [(x * dc + y * ds, -x * ds + y * dc) for x, y in TUBE_XS]   # tube in the door's frame
        fog = 0.6 * min(1.0, depth ** 1.3 * 1.15)   # lit doorway: shows through the haze

        def door_fog(c, lt=1.0):
            fc = self.fog_col
            return (int(c[0] * lt * (1 - fog) + fc[0] * fog),
                    int(c[1] * lt * (1 - fog) + fc[1] * fog),
                    int(c[2] * lt * (1 - fog) + fc[2] * fog))

        dist = i * SEG - self.game.sled_z
        u = max(0.0, min(1.0, (DOOR_OPEN_AT - dist) / DOOR_SLIDE))
        u = u * u * (3 - 2 * u)
        gap = u * R * 1.05          # each panel has slid this far into the wall
        strip = 0.9                 # width of the warning strip along each leading edge
        for side in (-1.0, 1.0):
            left = side < 0
            edge = side * gap
            body = clip(shape, edge, left)
            if len(body) < 3:
                continue
            pygame.draw.polygon(self.screen, door_fog(DOOR_COL), to_screen(body))
            # Lighter ribs across the panel, then a warning strip on its leading edge.
            inner = clip(body, edge + side * strip, left)
            for y in (-5.0, -1.5, 2.0, 5.5):
                rib = clip(clip(inner, y - 0.3, False, 1), y + 0.3, True, 1)
                if len(rib) >= 3:
                    pygame.draw.polygon(self.screen, door_fog(DOOR_COL, 1.6), to_screen(rib))
            lip = clip(body, edge + side * strip, not left)
            if len(lip) >= 3:
                pygame.draw.polygon(self.screen, door_fog(DOOR_EDGE), to_screen(lip))
        # Glowing frame around the tube mouth.
        pygame.draw.lines(self.screen, door_fog((255, 80, 160)), True, to_screen(shape), max(1, int(k * 0.35)))

    def _hit_marks(self, game):
        """A green ring on every drone a volley fired now would down (developer mode)."""
        hits = game.volley_hits()
        for o in game.track.objects:
            if o["kind"] != "drone" or id(o) not in hits:
                continue
            p = self.proj(o["z"], o["a"], 0.0, drones.height(o), True)
            if p:
                r = max(HIT_MARK_MIN, p[2] * HIT_MARK_SIZE)
                pygame.draw.circle(self.screen, HIT_MARK, (int(p[0]), int(p[1])), int(r), 2)

    def _sparks(self, game):
        proj = self.proj
        for p in game.sparks:
            q0 = proj(p["z"], 0.0, p["x"], p["h"])
            q1 = proj(p["z"] + 1.6, 0.0, p["x"] + 0.02 * p["vx"], p["h"] + 0.02 * p["vh"])
            if q0 and q1:
                t = p["age"] / p["life"]
                pygame.draw.line(self.screen, mix((255, 250, 200), (255, 110, 20), t), q0[:2], q1[:2],
                                 max(1, int(q0[2] * 0.14 * (1 - 0.5 * t))))
