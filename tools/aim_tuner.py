#!/usr/bin/env python3
"""Fine-tune the guns and their auto-aim (lock-on) on a test bench.

    python3 tools/aim_tuner.py

The sled stands still in a stretch of tube that curves as the bend and slope sliders say
(the same ranges as the level editor's sections, but held all along). Ahead of it hangs a
ring of drones, at the depth and with as many drones as the ring sliders say. Every drone
the auto-aim could hit from where the sled is, as the game itself decides it, wears a green
crosshair; the one the guns are locked on to also gets the game's pink brackets.

Under the race, a top view and a side view, forward to the right: the tube's walls, the sled,
the auto-aim's lock tube (from the front of the crash box to the lock range, as wide as the
lock width) or, with free shots, the path each gun's shots would fly (also drawn in the
race; the drones a volley fired now would down get the green crosshair; in grey, the path
they would fly with no bend make-up), how far a shot
reaches in its life, the drones (green: can be hit) and the shots in flight. They are drawn
as a shot sees them: straight ahead from the guns, the tube curving away.

Drones on a collision course (close enough to the sled's line round the tube to hit it as
it passes, CRASH_WIDTH) are marked with a red X, and red in the views, where the ship and the
drones are drawn to scale and the sled's crash box (CRASH_BACK, CRASH_FRONT, CRASH_WIDTH)
shows in red. Set the ring depth inside the box (0: right on the sled) and those drones hit
the sled: it shows red with "HIT" (on the bench nothing crashes, so the ring stays to look at).

The other sliders are the guns' settings in neon_conduit/config.py, in three pages picked
with a switch: general (shot speed, life and rate, the guns' spread, how close a shot must
pass to down a drone, and the crash box), free shot (no lock-on, Up / Down aim: its max
angles up and down, swing, and how much of the tunnel's bend and slope the shots make up,
over how far, tilting them up and down by how much at most) and auto aim (the guns lock
on: lock range and width). Picking free shot or auto aim also switches the guns to that
way of aiming; on the general page it stays as it was, outlined in pink. Every change is
used at once.

Left / Right move the sled round the tube, Up / Down aim, Space fires, F fires on its own.
Enter brings back the drones shot down. Click or drag the sliders. S saves the guns'
settings into config.py; R puts back the saved ones. Esc quits.
"""
import math
import random

import pygame

import tuner
from tuner import Setting, Switch
from neon_conduit import game as game_mod
from neon_conduit.config import FLOOR_HW, FLOOR_Y, FOCAL, HORIZON, R, SCREEN, SEG
from neon_conduit.game import Controls, Game
from neon_conduit.geometry import lat_dist, wall_xy, wrap
from neon_conduit.render import SHIP, SHIP_HOVER, Renderer
from neon_conduit.track import Track
from neon_conduit.tutorial import Tutorial

PANEL_W = 460               # pixels of sliders right of the race...
BAND_H = 250                # ...and of top and side views under it
TRACK_SEGS = 200            # segments of tube on the bench, the sled near its start...
SLED_SEG = 20               # ...at this segment
MOVE_RATE = 1.6             # how fast Left / Right move the sled round the tube, radians a second
GREEN = (90, 255, 140)
GREY = (120, 125, 150)
PINK = (255, 80, 160)
WALL = (90, 140, 255)
CONE = (255, 210, 90)
SHOT = (255, 255, 160)
BARE = (175, 175, 190)      # free shots' paths as they would be with no bend make-up
MIN_LOCK_RANGE = 20.0       # the lock range slider's lowest value, world units (see main)...
MAX_LOCK_RANGE = 60.0       # ...and its highest
PATH_STEP = 2.5            # free shots' paths are drawn as lines between points this far apart
DRONE_R = 1.0               # a drone's half-size as the game draws it (world units)
RED = (255, 60, 60)


def bench_track(bend, slope):
    """A stretch of tube curving evenly all along, with nothing on it."""
    tr = Track(random.Random(0), ())
    tr.ensure(TRACK_SEGS, 0)
    n = len(tr.curv)
    tr.curv, tr.pitch = [bend] * n, [slope] * n
    tr.open, tr.air, tr.width, tr.stretch = [False] * n, [False] * n, [FLOOR_HW] * (n + 1), [0] * n
    tr.objects, tr.doors, tr.no_star = [], set(), set(range(n))   # no gates, drones or stars
    return tr


def bench_game():
    """The game on the bench: the sled still, near the start of the bench track."""
    game = Game(1)
    game.reset()
    game.tutorial = Tutorial(())
    game.track = bench_track(0.0, 0.0)
    game.state = "play"
    game.cam_z = SLED_SEG * SEG
    game.prev_z = game.sled_z
    game.speed = 0.0
    return game


def hittable(game, o, dt):
    """True if the auto-aim could hit drone o from where the sled is: in lock range, and
    a straight shot from the sled's middle meets it inside the lock tube, in its life,
    with nothing in the way (the game's own test, Game._target and Game._intercept).
    Never with free shots: nothing is locked on to."""
    pz = game.sled_z
    if not game_mod.AUTO_AIM:
        return False
    if not pz + game_mod.CRASH_FRONT < o["z"] < pz + game_mod.LOCK_RANGE:
        return False
    x, y = wall_xy(game.theta, 0.0, 1.0, True, game.flat)
    return bool(game._intercept(o, x, y, pz + game_mod.MUZZLE, game.speed + game_mod.BULLET_SPEED, dt))


def free_hits(game, dt):
    """With free shots: the drones a volley fired now would down, as ids. Drone by drone, the
    nearest first (in the track's order when level, as Game._objects goes through them): the
    first shot still flying whose place, when it reaches the drone's depth (the drone moving
    on meanwhile, as in Game._intercept), is within the hit radius of the drone's middle downs
    it and is spent; the other flies on. A shot ends at a wall or when its life runs out."""
    z0 = game.sled_z + game_mod.MUZZLE
    v = game.speed + game_mod.BULLET_SPEED
    objs = game.track.objects
    drones = sorted((k for k, o in enumerate(objs) if o["kind"] == "drone" and o["z"] > z0),
                    key=lambda k: (objs[k]["z"], k))
    shots = []                                  # each gun's shot, in the order they are fired
    for side in (-game_mod.GUN_SPREAD, game_mod.GUN_SPREAD):
        x, y = wall_xy(game.theta, side, 1.0, True, game.flat)
        vx, vy = game.free_aim(side, x, y)
        shots.append({"z": z0, "x": x, "y": y, "vx": vx, "vy": vy, "life": 1.0})
    hits = set()
    for k in drones:
        o = objs[k]
        closing = v - o.get("v", game_mod.DRONE_SPEED) * game.max_speed
        if closing <= 0:
            continue
        wait = (o["z"] - z0) / closing
        if wait >= game_mod.BULLET_LIFE:
            continue                            # out of the shots' reach
        z1, (tx, ty) = game._drone_later(o, wait, dt)
        for b in shots:
            while b["z"] < z1 and b["life"] > 0:
                game._fly(b, min(SEG, z1 - b["z"]))
        for b in shots:
            if b["life"] > 0 and math.hypot(b["x"] - tx, b["y"] - ty) < game_mod.DRONE_HIT_R:
                hits.add(id(o))
                b["life"] = 0                   # spent on this drone
                break
    return hits


def free_paths(game, make_up=True):
    """The paths free shots fired now would fly, one per gun: (z, x, y) points (cross-section
    frame) every few units, from the muzzle to where a shot hits a wall or fizzles out.
    Without make_up: as they would fly with no bend make-up (AIM_BEND at 0)."""
    share = game_mod.AIM_BEND
    if not make_up:
        game_mod.AIM_BEND = 0.0
    try:
        return _paths(game)
    finally:
        game_mod.AIM_BEND = share


def _paths(game):
    pz = game.sled_z
    z0 = pz + game_mod.MUZZLE
    end = z0 + (game.speed + game_mod.BULLET_SPEED) * game_mod.BULLET_LIFE
    paths = []
    for side in (-game_mod.GUN_SPREAD, game_mod.GUN_SPREAD):
        x, y = wall_xy(game.theta, side, 1.0, True, game.flat)
        vx, vy = game.free_aim(side, x, y)
        b = {"z": z0, "x": x, "y": y, "vx": vx, "vy": vy, "life": 1.0}
        pts = [(z0, x, y)]
        while b["z"] < end and b["life"] > 0:
            game._fly(b, min(PATH_STEP, end - b["z"]))
            pts.append((b["z"], b["x"], b["y"]))
        paths.append(pts)
    return paths


def on_course(game, o):
    """True if drone o is close enough to the sled's line round the tube to hit it as the
    sled passes (as Game._objects decides it)..."""
    return lat_dist(o["a"], game.theta, game.flat) < game_mod.CRASH_WIDTH


def touching(game, o):
    """...and true if it is hitting it now: inside the crash box (as Game._objects decides it)."""
    return on_course(game, o) and -game_mod.CRASH_BACK < o["z"] - game.sled_z < game_mod.CRASH_FRONT


def hull(pts):
    """The convex outline of 2D points (to draw the ship's shadow in a view)."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    return half(pts)[:-1] + half(reversed(pts))[:-1]


def red_x(screen, renderer, o):
    """A red X over drone o in the race view: on a collision course."""
    p = renderer.proj(o["z"], o["a"], 0.0, 1.5, True)
    if not p:
        return
    x, y, s = p[0], p[1], max(7.0, p[2] * 1.6)
    pygame.draw.line(screen, RED, (x - s, y - s), (x + s, y + s), 3)
    pygame.draw.line(screen, RED, (x - s, y + s), (x + s, y - s), 3)


def crosshair(screen, renderer, o):
    """A green crosshair over drone o in the race view."""
    p = renderer.proj(o["z"], o["a"], 0.0, 1.5, True)
    if not p:
        return
    x, y, s = p[0], p[1], max(8.0, p[2] * 2.0)
    pygame.draw.circle(screen, GREEN, (int(x), int(y)), int(s), 2)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        pygame.draw.line(screen, GREEN, (x + dx * s * 0.5, y + dy * s * 0.5),
                         (x + dx * s * 1.4, y + dy * s * 1.4), 2)


class Views:
    """The top view (axis 0: sideways) and side view (axis 1: up and down) of the bench, in
    the frame of a straight shot from the guns: a point at depth z, at (x, y) in the tube's
    cross-section there, is drawn at (x, y) minus how far the tube has turned by z."""

    def __init__(self, rect):
        self.rect = rect
        self.font = pygame.font.Font(None, 20)

    def draw(self, screen, game, ring_depth, can_hit, course, paths):
        pz = game.sled_z
        z0 = pz + game_mod.MUZZLE
        reach = (game.speed + game_mod.BULLET_SPEED) * (game_mod.BULLET_LIFE - 0.05)
        zmin, zmax = pz - 10.0, pz + max(game_mod.LOCK_RANGE, ring_depth) + 15.0
        zs = [zmin + (zmax - zmin) * k / 48 for k in range(49)]
        centre = {z: game._drift(z0, z) for z in zs}            # how far the tube has turned
        gx, gy = wall_xy(game.theta, 0.0, 1.0, True, game.flat)  # the guns
        half_w = self.rect.w // 2
        for axis, name in ((0, "top view (right is down)"), (1, "side view (floor is down)")):
            r = pygame.Rect(self.rect.x + axis * half_w, self.rect.y, half_w, self.rect.h)
            pygame.draw.rect(screen, (8, 10, 22), r)
            pygame.draw.rect(screen, (40, 45, 70), r, 1)
            # One scale both ways, so angles show true: the whole depth, and the tube across
            # (as far as it turns, within reason).
            span = min(60.0, max(R + 2.0, max(abs(c[axis]) for c in centre.values()) + R + 2.0))
            scale = min((r.w - 24) / (zmax - zmin), (r.h - 34) / (2 * span))

            def at(z, v):
                return r.x + 12 + (z - zmin) * scale, r.centery + 10 + v * scale

            def clip(pt):
                return (pt[0], max(r.y + 20, min(r.bottom - 2, pt[1])))

            # The tube: its walls, as the tube turns away from the straight line.
            lo, hi = (-R, R) if axis == 0 else (-R, FLOOR_Y)
            for side in (lo, hi):
                pygame.draw.lines(screen, WALL, False, [clip(at(z, side - centre[z][axis])) for z in zs], 2)
            # The auto-aim's lock tube, from the crash box's front to the lock range (none
            # with free shots), and how far a shot reaches.
            if game_mod.AUTO_AIM:
                g, w = (gx, gy)[axis], game_mod.LOCK_WIDTH
                base, end = pz + game_mod.CRASH_FRONT, pz + game_mod.LOCK_RANGE
                cone = [at(base, g - w), at(base, g + w), at(end, g + w), at(end, g - w)]
                layer = pygame.Surface(r.size, pygame.SRCALPHA)
                pygame.draw.polygon(layer, CONE + (50,), [(x - r.x, y - r.y) for x, y in cone])
                screen.blit(layer, r.topleft)
                pygame.draw.polygon(screen, CONE, cone, 1)
            if z0 + reach < zmax:
                x = at(z0 + reach, 0)[0]
                pygame.draw.line(screen, SHOT, (x, r.y + 20), (x, r.bottom - 4), 1)
                screen.blit(self.font.render("shot reach", True, SHOT), (x + 4, r.bottom - 18))
            # The sled, the drones and the shots.
            # The ship, to scale: the outline of its model seen from above or from the side.
            ship = [at(pz + z, wall_xy(game.theta, x, y + SHIP_HOVER, True, game.flat)[axis])
                    for x, y, z in SHIP.verts]
            pygame.draw.polygon(screen, (230, 235, 255), hull([(round(x, 1), round(y, 1)) for x, y in ship]))
            # The crash box: a drone's middle inside it hits the sled. Across, CRASH_WIDTH along
            # the wall either side (drawn straight: near enough round a sled's width of tube);
            # in the side view, over a drone's height range.
            across = [wall_xy(game.theta, lat, h, True, game.flat)[axis]
                      for lat in (-game_mod.CRASH_WIDTH, game_mod.CRASH_WIDTH) for h in (0.0, 3.0)]
            x0, y0 = at(pz - game_mod.CRASH_BACK, min(across))
            x1, y1 = at(pz + game_mod.CRASH_FRONT, max(across))
            pygame.draw.rect(screen, RED, (x0, y0, max(2, x1 - x0), max(2, y1 - y0)), 1)
            for o in game.track.objects:
                if o["kind"] != "drone":
                    continue
                c = wall_xy(o["a"], 0.0, 1.5, True, 0.0)[axis] - game._drift(z0, o["z"])[axis]
                p = clip(at(o["z"], c))
                pt = (int(p[0]), int(p[1]))
                rad = max(3, int(DRONE_R * scale))      # to scale
                pygame.draw.circle(screen, RED if id(o) in course else GREY, pt, rad)
                if id(o) in can_hit:
                    pygame.draw.circle(screen, GREEN, pt, rad + 2, 2)
                if o is game.lock:
                    pygame.draw.circle(screen, PINK, pt, rad + 5, 2)
            for pts, col in paths:              # free shots' paths, one per gun (and bare)
                line = [clip(at(z, (x, y)[axis] - game._drift(z0, z)[axis])) for z, x, y in pts
                        if z <= zmax]
                if len(line) > 1:
                    pygame.draw.lines(screen, col, False, line, 1)
            for b in game.bullets:
                c = (b["x"], b["y"])[axis] - game._drift(z0, b["z"])[axis]
                p = clip(at(b["z"], c))
                pygame.draw.circle(screen, SHOT, (int(p[0]), int(p[1])), 2)
            title = name + ("" if z0 + reach < zmax else "      shot reach %.0f: further right" % reach)
            screen.blit(self.font.render(title, True, tuner.DIM), (r.x + 8, r.y + 4))


def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN[0] + PANEL_W, SCREEN[1] + BAND_H))
    pygame.display.set_caption("Neon Conduit - auto-aim bench")
    view = screen.subsurface(pygame.Rect((0, 0), SCREEN))
    renderer = Renderer(view, FOCAL, HORIZON)
    views = Views(pygame.Rect(0, SCREEN[1], SCREEN[0], BAND_H))
    game = bench_game()

    bend = Setting("tube bend", None, -0.6, 0.6, 0.05, "%+.2f", value=0.0,
                help=("How sharply the bench's tube turns, held all along: + to the right, - to"
                      " the left (the same scale as a level section's bend). Only what you look"
                      " at: not saved."))
    slope = Setting("tube slope", None, -0.3, 0.3, 0.05, "%+.2f", value=0.0,
                help=("How steeply the bench's tube climbs (+) or dives (-), held all along. "
                      "Not saved."))
    depth = Setting("ring depth", None, 0.0, 250.0, 1.0, "%.0f", value=50.0,
                help=("How far ahead of the sled the ring of drones hangs, in world units. "
                      "Under 5.5 (inside the crash box) its drones touch the sled. Not saved."))
    count = Setting("drones in ring", None, 1.0, 24.0, 1.0, "%.0f", value=12.0,
                help=("How many drones hang in the ring, evenly round the tube. Not saved."))

    def make_ring():
        """The ring of drones, evenly round the tube from the floor's middle, hanging still."""
        n, z = int(round(count.value)), game.sled_z + depth.value
        game.track.objects = [o for o in game.track.objects if o["kind"] != "drone"]
        for k in range(n):
            a = 2 * math.pi * k / n
            game.track.objects.append({"kind": "drone", "z": z, "v": 0.0, "a0": a, "a": a,
                                       "amp": 0.0, "w": 0.0, "ph": 0.0})

    def changed(s):
        if s is bend or s is slope:
            tr = game.track
            tr.curv[:] = [bend.value] * len(tr.curv)
            tr.pitch[:] = [slope.value] * len(tr.pitch)
        elif s is depth or s is count:
            make_ring()

    # The gameplay settings come in three pages: the guns and the crash box in general, then
    # each way of aiming; picking free shot or auto aim also switches the guns to it.
    aiming = Switch("page", "AUTO_AIM",
                    (("general", None), ("free shot", False), ("auto aim", True)),
                help=("Which settings show. General: the shots and the crash box. Free shot and"
                      " auto aim: that way of aiming's own settings, and picking one also "
                      "switches the guns to it in the game (AUTO_AIM). On general, the aiming "
                      "in force is outlined in pink."))

    def page(name):
        return lambda: aiming.on(name)

    general, free, auto = page("general"), page("free shot"), page("auto aim")
    panel = tuner.Panel([
        bend, slope, depth, count, aiming,
        Setting("shot speed", "BULLET_SPEED", 50.0, 600.0, 5.0, "%.0f", show=general,
                help=("How much faster than the sled a shot flies, in world units a second. "
                      "Faster shots reach a drone sooner: less lead needed, and far or swaying "
                      "drones are easier to hit.")),
        Setting("shot life", "BULLET_LIFE", 0.2, 2.0, 0.05, "%.2f s", show=general,
                help=("How long a shot flies before it fizzles out, in seconds. With the speed "
                      "it sets how far shots reach ('shot reach' in the views). A drone further"
                      " than that can't be locked on to.")),
        Setting("fire interval", "FIRE_INTERVAL", 0.04, 0.5, 0.01, "%.2f s", show=general,
                help=("Seconds between two volleys while Space is held (a volley: one shot from"
                      " each gun). Lower fires faster. At top speed a drone closes about 11 "
                      "units per volley at 0.16 s.")),
        Setting("gun spread", "GUN_SPREAD", 0.0, 3.0, 0.05, show=general,
                help=("How far each of the twin guns sits left and right of the sled's middle, "
                      "in world units. Wider covers more of the tube, but the two shots of a "
                      "volley are further apart.")),
        Setting("hit radius", "DRONE_HIT_R", 0.5, 6.0, 0.1, "%.1f", show=general,
                help=("How close to a drone's middle a shot must pass to down it, in world "
                      "units. A drone is drawn 1 across each way, so above about 1.1 shots that"
                      " visibly miss still count.")),
        Setting("crash box behind", "CRASH_BACK", 0.0, 8.0, 0.1, "%.1f", show=general,
                help=("The crash box: a drone whose middle gets inside it hits the sled. This "
                      "is how far it reaches back from the sled's position, in world units (the"
                      " ship's tail is 1.5 back, plus a drone's size).")),
        Setting("crash box ahead", "CRASH_FRONT", 0.0, 10.0, 0.1, "%.1f", show=general,
                help=("How far forward of the sled's position the crash box reaches, in world "
                      "units (the ship's nose is 4.5 ahead, plus a drone's size). The auto-"
                      "aim's lock tube starts here.")),
        Setting("crash box width", "CRASH_WIDTH", 0.5, 8.0, 0.1, "%.1f", show=general,
                help=("How far the crash box reaches to either side, along the wall round the "
                      "tube, in world units (the ship is 1.5 wide each way, plus a drone's "
                      "size).")),
        Setting("max angle up", "AIM_UP", 0.0, 45.0, 0.5, "%.1f deg", show=free,
                help=("How far holding Down raises free shots above the surface the sled rides "
                      "on, in degrees. The aim glides there at the swing rate, and back when "
                      "let go.")),
        Setting("max angle down", "AIM_DOWN", 0.0, 45.0, 0.5, "%.1f deg", show=free,
                help=("How far holding Up lowers free shots, in degrees. Keep it small: lowered"
                      " much, shots hit the floor just ahead of the sled.")),
        Setting("free aim swing", "AIM_RATE", 0.5, 10.0, 0.1, "%.1f / s", show=free,
                help=("How fast the free aim moves when Up / Down is pressed or let go, in full"
                      " ranges a second: at 4, level to full takes 0.25 s. Higher is snappier, "
                      "lower smoother.")),
        Setting("bend make-up", "AIM_BEND", 0.0, 1.0, 0.05, "%.2f", show=free,
                help=("Free shots fly straight, so in a bend or on a slope the tunnel turns "
                      "away under them and they hit a wall or the floor early. This is the "
                      "share of that turn they are aimed to make up: 0 none, 1 all (see the "
                      "grey 'without' paths). Above about 0.6, steep climbs push shots into the"
                      " floor unless the tilt cap down holds them.")),
        Setting("make-up over", "AIM_AHEAD", 10.0, 120.0, 1.0, "%.0f", show=free,
                help=("How far ahead of the guns the tunnel's turn is measured for the bend "
                      "make-up, in world units. Further looks further round a long bend and "
                      "turns the shots more.")),
        Setting("tilt cap up", "AIM_BEND_UP", 0.0, 30.0, 0.5, "%.1f deg", show=free,
                help=("The most the bend make-up may tilt free shots upward, away from the "
                      "surface the sled rides on, in degrees. Its sideways part is never "
                      "capped.")),
        Setting("tilt cap down", "AIM_BEND_DOWN", 0.0, 30.0, 0.5, "%.1f deg", show=free,
                help=("The most the bend make-up may tilt free shots downward, towards the "
                      "surface the sled rides on, in degrees. Past about 8, shots on steep "
                      "slopes hit the floor.")),
        # Below 20 a lone drone can reach the sled before a locked volley downs it, at top
        # cruising speed with the fire held (a worst case found by simulation): no lower.
        Setting("lock range", "LOCK_RANGE", MIN_LOCK_RANGE, MAX_LOCK_RANGE, 1.0, "%.0f", show=auto,
                help=("How far ahead of the sled the lock tube reaches, in world units: the "
                      "guns lock on to the nearest drone inside it. Under 20 a drone can reach "
                      "the sled at top speed before a locked volley downs it; each more drone "
                      "arriving together needs about 11 more.")),
        Setting("lock width", "LOCK_WIDTH", 0.5, 20.0, 0.5, "%.1f", show=auto,
                help=("The lock tube's radius round the line of fire, in world units: how far "
                      "off dead ahead a drone may be and still be locked on to. Wider locks on "
                      "more readily, also to drones that would have passed by.")),
    ], pygame.Rect(SCREEN[0] + 16, 12, PANEL_W - 24, 16 * tuner.ROW), keys=False, on_change=changed,
        titles=("BENCH  -  what you look at, not saved", "GAMEPLAY  -  S saves it in config.py"))
    make_ring()
    font, small, big = pygame.font.Font(None, 26), pygame.font.Font(None, 21), pygame.font.Font(None, 72)
    clock = pygame.time.Clock()
    autofire, note = False, ""

    while True:
        dt = min(0.05, clock.tick(60) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if panel.handle(ev) or ev.type != pygame.KEYDOWN:
                continue
            if ev.key == pygame.K_f:
                autofire = not autofire
            elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                make_ring()
            elif ev.key == pygame.K_r:
                panel.revert()
                note = "back to the saved settings"
            elif ev.key == pygame.K_s:
                panel.save()
                note = "saved in neon_conduit/config.py"

        # The bench's step: the sled stays put; lock-on, guns, drones and explosions go on.
        keys = pygame.key.get_pressed()
        move = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
        game.theta = game.roll = wrap(game.theta + move * MOVE_RATE * dt)
        controls = Controls(0, autofire or keys[pygame.K_SPACE], keys[pygame.K_DOWN] - keys[pygame.K_UP])
        pz = game.sled_z
        game.t += dt
        rate = game_mod.AIM_RATE * dt
        game.aim += max(-rate, min(rate, controls.aim - game.aim))
        game.lock = game._target(pz, dt)
        game._shoot(dt, controls.fire, pz)
        # Drones hitting the sled are kept out of the game's hands meanwhile: on the bench,
        # nothing crashes; they only show it.
        hitting = [o for o in game.track.objects if o["kind"] == "drone" and touching(game, o)]
        game.track.objects = [o for o in game.track.objects if not any(o is h for h in hitting)]
        game._objects(dt, pz)
        game.track.objects += hitting
        game._effects(dt)
        drones = [o for o in game.track.objects if o["kind"] == "drone"]
        if game_mod.AUTO_AIM:
            can_hit = {id(o) for o in drones if hittable(game, o, dt)}
        else:
            can_hit = free_hits(game, dt)
        course = {id(o) for o in drones if on_course(game, o)}

        renderer.draw(game)
        # With free shots, the paths they would fly, one per gun, in the race and in the views;
        # with a bend make-up, also (in grey, under them) where they would go without it.
        paths = []
        if not game_mod.AUTO_AIM:
            if game_mod.AIM_BEND > 0:
                paths += [(pts, BARE) for pts in free_paths(game, make_up=False)]
            paths += [(pts, SHOT) for pts in free_paths(game)]
        for pts, col in paths:
            line = [p[:2] for p in (renderer.proj_xy(z, x, y) for z, x, y in pts) if p]
            if len(line) > 1:
                pygame.draw.lines(view, col, False, line, 2)
        if not game_mod.AUTO_AIM and game_mod.AIM_BEND > 0:
            legend = (("shots' path", SHOT), ("without the bend make-up", BARE))
            for k, (text, col) in enumerate(legend):
                view.blit(small.render(text, True, col), (16, SCREEN[1] - 46 + 20 * k))
        for o in drones:
            if id(o) in can_hit:
                crosshair(view, renderer, o)
            if id(o) in course:
                red_x(view, renderer, o)
        renderer._reticle(game)                 # the game's brackets on the drone locked on to
        if hitting:                             # the sled hit: a red ring round it, and HIT
            p = renderer.proj(pz, game.theta, 0.0, 1.0, True)
            if p:
                pygame.draw.circle(view, RED, (int(p[0]), int(p[1])), int(max(30, p[2] * 5)), 4)
            img = big.render("HIT", True, RED)
            view.blit(img, ((SCREEN[0] - img.get_width()) // 2, 60))
        views.draw(screen, game, depth.value, can_hit, course, paths)
        if game_mod.AUTO_AIM:
            line = "%d of %d drones can be hit" % (len(can_hit), len(drones))
        else:
            line = "%d of %d drones in the line of fire" % (len(can_hit), len(drones))
        view.blit(font.render(line, True, GREEN if can_hit else tuner.TEXT), (16, 14))
        line = "%d on a collision course%s" % (len(course), ", %d hitting the sled" % len(hitting) if hitting else "")
        view.blit(font.render(line, True, RED if course else tuner.TEXT), (16, 38))
        if autofire:
            view.blit(font.render("AUTO-FIRE", True, GREEN), (16, 62))
        pygame.draw.rect(screen, tuner.BACK, (SCREEN[0], 0, PANEL_W, SCREEN[1] + BAND_H))
        panel.draw(screen)
        screen.blit(font.render(note, True, tuner.NOTE), (SCREEN[0] + 16, panel.bottom + 6))
        for k, h in enumerate(("click / drag the sliders",
                               "Left / Right  move round the tube      Up / Down  aim",
                               "Space  fire      F  auto-fire      Enter  bring the ring back",
                               "S  save      R  revert      Esc  quit")):
            screen.blit(small.render(h, True, tuner.DIM), (SCREEN[0] + 16, SCREEN[1] + BAND_H - 84 + 20 * k))
        panel.draw_tip(screen)                  # the help of the setting the pointer rests on
        pygame.display.flip()


if __name__ == "__main__":
    main()
