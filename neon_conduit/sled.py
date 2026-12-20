"""The racer's sled: everything about it but its guns, in one place, as each kind of drone
has its module in drones/.

Its state lives on the Game, as fields (theta, speed, boost...: see reset); the functions
here take the game and work on them:

    reset(game)        the sled at rest, on the floor, at the start of a race
    move(game, dt)     boost and shield wearing off, speed easing to its target, and on
                       along the track
    stop_engine(game)  time is up: the engine cuts out and the sled glides to a stop
    steer(game, dt, steer, pz, seg)
                       steering and gravity round the tube wall, kerbs in the open, and
                       the fast line (being off it costs speed)
    scrape(game, ...)  grinding along a kerb: speed lost and sparks thrown
    crash(game, keep)  hitting a drone: speed lost, boost and shield gone
    rush(game), view_rush(game)
                       how far over cruising speed it goes, and how much of that the view
                       shows (Game.rush, Game.view_rush)
    draw(r, game)      its look, with the Renderer r: its shadow, the ship model, banked
                       and hovering, its exhaust flames, and its rainbow shimmer while
                       invincible

The guns (beams, aim) are in Game._shoot and the crashes into drones in Game._objects:
they are shared with the drones.
"""
import colorsys
import math
import random

import pygame

from .config import (ALARM_TIME, BASE_SPEED, BOOST_CHAIN, BOOST_CHAIN_EASE, BOOST_MULT, DIVE_SETTLE,
                     FLAT_MAX, FLOOR_A, LINE_FALLOFF, LINE_SLOW, LINE_TOL,
                     SCRAPE_DRAG, SCRAPE_FLOOR, SEG, SLED_HW, SPEED_CAP)
from .geometry import bank, floor_limit, lat_dist, wrap
from .model import DEFAULT, MATERIALS, load_obj
from .palette import mix

# ------------------------------------------------------------------ its model
SHIP = load_obj("ship.obj")     # built by tools/make_ship.py
SHIP_HOVER = 0.15               # gap between the ship and the surface
SHIP_PIVOT = 0.5                # height the ship banks round
SHIP_WINDING = 1                # sign of a face's screen-space area when it faces the camera
SHIP_WINDING_N = 1              # sign that turns the model's face normals outward
_l = (-0.45, 0.8, -0.4)         # light: from above, a little left and behind
SHIP_LIGHT = tuple(c / math.sqrt(sum(c * c for c in _l)) for c in _l)


def _outline(pts):
    """The convex outline of 2D points, in order round it."""
    pts = sorted(set(pts))

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    return half(pts)[:-1] + half(reversed(pts))[:-1]


# Its shadow on the surface under it (Renderer.shadow): its outline seen from above,
# (along the track, across) in world units.
SHADOW = tuple(_outline([(round(z, 3), round(x, 3)) for x, _, z in SHIP.verts]))
BANK = 0.35                     # how far it banks into the steering at full lock (radians)
BOB = 0.05                      # it bobs up and down this much (world units)...
BOB_RATE = 7.0                  # ...this fast (radians a second)
FLAME = (60, 150, 255)          # its exhaust flames' blue...
FLAME_HOT = (60, 255, 140)      # ...green while it boosts
FLAME_BASE = 0.4                # exhaust flame length when standing still
FLAME_STRETCH = 3.0             # ...plus this much at top cruising speed
FLAME_BOOST = 2.2               # ...and the stretch is this much longer while boosting
FLAME_CLEAR = 4.5               # flame tips never come closer to the camera than this
# Flame layers, drawn outermost first: (length, width, how far towards white).
FLAME_LAYERS = ((1.15, 1.9, 0.0), (1.0, 1.0, 0.35), (0.55, 0.45, 0.85))
# While invincible the hull shimmers: each face tinted along the rainbow, the hues rippling.
SHIMMER_SPEED = 1.5             # turns of the rainbow per second
SHIMMER_SPREAD = 0.27           # hue step from one face to the next
SHIMMER_TINT = 0.6              # how far each face's colour goes towards its hue
SHIMMER_ALPHA = 100             # hull opacity (0 .. 255)...
SHIMMER_PULSE = 30              # ...give or take this much, pulsing
SHIMMER_OUTLINE = 4             # width of the ship's outline, in pixels
# While the alarm rings (the clock's last seconds in Voyage) the hull blinks red, in a red
# halo: at first in step with the alarm sound, ALARM_BLINKS blinks to each ring, the first at
# the ring's loudest; then faster and faster as the clock runs down, up to ALARM_FASTEST
# blinks a second at zero. Each blink swells then fades, dark in between.
ALARM_RED = (255, 30, 40)       # the colour the hull and its edges glow towards
ALARM_TINT = 0.75               # how far they go towards it at a blink's brightest, 0 .. 1
ALARM_LOOP = 1.707              # seconds in one loop of assets/alarm.wav (one ring)
ALARM_PEAK = 0.45               # seconds into the loop the ring is at its loudest
ALARM_BLINKS = 4                # blinks to each ring, evenly spaced (at first)
ALARM_FASTEST = 8.0             # blinks a second as the clock reaches zero...
ALARM_RUSH = 2.0                # ...the pace rising with the share of the alarm gone to this
                                # power (more than 1: slowly at first, then faster and faster)
ALARM_UP = 0.14                 # share of a blink spent brightening to its peak...
ALARM_DOWN = 0.42               # ...and fading out after it (the rest, dark)
HALO_RED = (255, 40, 30)        # the red halo round the sled, added to what is behind it...
HALO_SIZE = 1.8                 # ...its radius this many times the sled's half-size on screen...
HALO_GAIN = 1.6                 # ...this bright (its colour times this, capped at full)
HALO_LEVELS = 8                 # (its brightness drawn in this many steps, each picture kept)

# ------------------------------------------------------------------ its moves
COAST_TIME = 3.5                # once time is up, the engine off, it glides to a stop in this
                                # many seconds from whatever speed it had, slowing less and less
                                # (its speed falls as (1 - t / COAST_TIME) squared)
ACCEL = 70.0                    # how fast it speeds up towards its target speed...
DECEL = 55.0                    # ...and slows down to it (world units a second, each second)
STEER_ACC = 16.0                # sideways acceleration at full lock (radians a second, each second)
GRAVITY = 14.0                  # how hard gravity pulls it back down a tube wall...
DAMPING = 3.5                   # ...and how fast its sideways swing dies away (per second)
FLAT_EASE = 8.0                 # how fast it switches to and from the flat floor's frame (per second)
KERB_SLIDE = 10.0               # how fast it slides down to a kerb, arriving up a tube wall (per second)
ROLL_FOLLOW = 9.0               # how fast the camera follows it round the tube (per second)
SCRAPE_EVERY = 0.11             # seconds between two scrape sounds
SPARKS_GRIND = 2                # sparks thrown per frame grinding a kerb...
SPARKS_HIT = 3                  # ...hitting it hard (sideways speed over 0.5 radians a second)
SCRAPE_SHAKE = (0.07, 0.15, 0.25)   # screen shake scraping: least, more per unit of impact, most
CRASH_SHAKE = 0.4               # screen shake hitting a drone (seconds)...
CRASH_FLASH = 0.25              # ...and the white flash


def rainbow(hue):
    """Bright colour at hue (0 .. 1, wrapping round)."""
    return tuple(int(255 * c) for c in colorsys.hsv_to_rgb(hue % 1.0, 0.65, 1.0))


def reset(game):
    """The sled at rest, on the floor, for a new race."""
    game.theta = 0.0            # its angle on the wall, 0 = floor
    game.omega = 0.0            # ...and how fast that changes (radians a second)
    game.roll = 0.0             # camera position angle, follows theta
    game.speed = 0.0
    game.steer = 0.0            # the steering last asked for, -1 .. 1 (it banks into it)
    game.boost = 0.0            # seconds of boost left
    game.chain = 0              # boost pads hit one after the other, each before the last wore off
    game.chain_k = 0.0          # how much of the boost's view effects that chain earns, eased
    game.invincible = 0.0       # seconds left during which drones can't hurt the sled
    game.flat = 0.0             # 0 in the tube, 1 on the flat floor of an open section
    game.off_line = 0.0         # 0 on the fast line (or on a straight), 1 far off it in a bend
    game.scrape_cd = 0.0        # seconds until the next scrape sound
    game.engine_off = False     # time is up: no more thrust, it glides to a stop...
    game.coast_from = 0.0       # ...from this speed...
    game.coast_t = 0.0          # ...and has been gliding this many seconds


def stop_engine(game):
    """Time is up: the engine cuts out (no thrust, no flames, no hum) and any boost with it,
    and the shield it gave; the sled glides on, slowing less and less, and stands still COAST_TIME seconds later."""
    game.engine_off = True
    game.boost = game.invincible = 0.0
    game.coast_from, game.coast_t = game.speed, 0.0


def restart_engine(game):
    """A gate crossed while gliding after time up: the engine comes back on and the sled
    speeds up again from where its glide had slowed it to."""
    game.engine_off = False
    game.coast_t = 0.0


# ------------------------------------------------------------------ speed
def rush(game):
    """How far the speed is above cruising: 0 at cruising speed or below, 1 at full boost
    speed. It rises as a boost kicks in and falls back as it wears off."""
    over = (game.speed / game.max_speed - 1) / (BOOST_MULT - 1)
    return max(0.0, min(1.0, over))


def view_rush(game):
    """How strongly the view widens and bends: rush, as much of it as the chain of boosts
    earns (see BOOST_CHAIN): barely for one pad, fully for a chain of them."""
    return rush(game) * game.chain_k


def _chain(game, dt):
    """Ease chain_k towards what the chain earns. Once the boost has worn off, the chain is
    over; chain_k is kept while the speed falls back, so the view eases out with it."""
    if game.boost <= 0:
        game.chain = 0
    if game.chain:
        want = BOOST_CHAIN[min(game.chain, len(BOOST_CHAIN)) - 1]
    else:
        want = game.chain_k if rush(game) > 0 else 0.0
    step = dt / BOOST_CHAIN_EASE
    game.chain_k += max(-step, min(step, want - game.chain_k))


def move(game, dt):
    """Boost and shield wear off; the speed eases towards its target (cruising, boosting,
    less off the fast line); then on along the track."""
    game.boost = max(0.0, game.boost - dt)
    _chain(game, dt)
    game.invincible = max(0.0, game.invincible - dt)
    game.scrape_cd -= dt
    if game.engine_off:                     # gliding to a stop, gently (see COAST_TIME)
        game.coast_t += dt
        left = max(0.0, 1.0 - game.coast_t / COAST_TIME)
        game.speed = min(game.speed, game.coast_from * left * left)   # (a crash slows it more)
    else:
        target = game.max_speed * (BOOST_MULT if game.boost > 0 else 1.0)
        target *= 1.0 - LINE_SLOW * game.off_line
        if game.speed < target:
            game.speed = min(target, game.speed + ACCEL * dt)
        else:
            game.speed = max(target, game.speed - DECEL * dt)
    game.prev_z = game.sled_z
    game.cam_z += game.speed * dt
    game.distance += game.speed * dt


# ------------------------------------------------------------------ steering
def steer(game, dt, steer, pz, seg):
    """Steering and gravity round the tube wall, kerbs in the open, and the fast line."""
    tr = game.track
    # Gravity only pulls you back once you are up on the curved wall.
    is_open = tr.open[seg]
    hw = tr.hw_at(pz)
    open_limit = floor_limit(SLED_HW, hw)
    w = abs(wrap(game.theta))
    # Switch to the flat-floor frame once in the open, but only after a sled
    # that arrived up on a tube wall has slid down to the floor.
    if not is_open:
        game.flat = max(0.0, game.flat - FLAT_EASE * dt)
    elif w <= max(FLOOR_A, open_limit) + 0.02:
        game.flat = min(1.0, game.flat + FLAT_EASE * dt)
    slope = bank(w) * (1.0 - game.flat)
    acc = STEER_ACC * steer - GRAVITY * slope * math.sin(game.theta) - DAMPING * game.omega
    game.omega += acc * dt
    step = game.omega * dt
    if w > FLOOR_A:
        # Past the tube's corner a flat floor stretches the angle scale; keep
        # the sideways speed what it is at the corner.
        step *= 1.0 + game.flat * (2.0 * math.cos(min(w, FLAT_MAX)) ** 2 - 1.0)
    game.theta += step
    if is_open:
        w = wrap(game.theta)
        if abs(w) > open_limit:
            lim = math.copysign(open_limit, w)
            # Slide down quickly if we arrived on a tube wall, then stop dead at the kerb.
            w += (lim - w) * min(1.0, KERB_SLIDE * dt)
            touching = abs(w - lim) < 0.1
            game.theta = lim if touching else w
            if game.omega * w > 0:
                if touching:
                    scrape(game, dt, pz, math.copysign(hw, w), abs(game.omega))
                game.omega = 0.0
    game.roll += wrap(game.theta - game.roll) * min(1.0, ROLL_FOLLOW * dt)
    # Bends don't push the sled around; being off the fast line costs speed instead.
    off = lat_dist(game.theta, tr.line(seg), is_open) - LINE_TOL
    game.off_line = tr.bend(seg) * max(0.0, min(1.0, off / LINE_FALLOFF))
    game.heading += tr.curv[seg] * game.speed * dt / SEG
    game.dive += tr.pitch[seg] * game.speed * dt / SEG
    game.dive -= game.dive * min(1.0, dt / DIVE_SETTLE)


# ------------------------------------------------------------------ knocks
def scrape(game, dt, pz, kerb_x, impact):
    """Grinding along the kerb at sideways position kerb_x: bleeds speed and throws sparks."""
    side = math.copysign(1.0, kerb_x)
    floor = SCRAPE_FLOOR * game.max_speed
    if game.speed > floor:
        game.speed = max(floor, game.speed - SCRAPE_DRAG * dt)
    least, more, most = SCRAPE_SHAKE
    game.shake = max(game.shake, min(most, least + more * impact))
    if game.scrape_cd <= 0:
        game.scrape_cd = SCRAPE_EVERY
        game.audio.play("scrape")
    vr = game.speed / BASE_SPEED
    for _ in range(SPARKS_HIT if impact > 0.5 else SPARKS_GRIND):
        game.sparks.append({
            "z": pz + random.uniform(-1.5, 3.5), "x": kerb_x,
            "h": random.uniform(0.2, 1.0), "vz": game.speed * random.uniform(0.35, 0.85),
            "vx": -side * random.uniform(1.0, 9.0) * vr, "vh": random.uniform(2.0, 11.0),
            "age": 0.0, "life": random.uniform(0.15, 0.4),
        })


def crash(game, keep_frac):
    """Hitting a drone: it keeps keep_frac of its speed and loses its boost and shield."""
    game.speed *= keep_frac
    game.boost = 0.0
    game.invincible = 0.0
    game.shake = CRASH_SHAKE
    game.flash = CRASH_FLASH
    game.audio.play("hit")


# ------------------------------------------------------------------ its look
def alarm_rate(game):
    """Blinks a second now: as many as to the alarm's rings at first, more and more as the
    clock runs down, ALARM_FASTEST at zero."""
    slow = ALARM_BLINKS / ALARM_LOOP
    gone = max(0.0, min(1.0, 1.0 - game.time_left / ALARM_TIME))
    return slow + (ALARM_FASTEST - slow) * gone ** ALARM_RUSH


def alarm_beat(game, dt):
    """Move the blinking on dt seconds: game.alarm_beat counts blinks, a peak at each whole
    number; the first one at the first ring's loudest."""
    if not game.alarm:
        game.alarm_beat = None
    elif game.alarm_beat is None:
        game.alarm_beat = -ALARM_PEAK * alarm_rate(game)
    else:
        game.alarm_beat += alarm_rate(game) * dt


def alarm_glow(game):
    """How strongly the hull glows red now, 0 .. 1: blinking faster and faster (0 when the
    alarm is not ringing)."""
    if not game.alarm or game.alarm_beat is None:
        return 0.0
    k = game.alarm_beat % 1.0                   # share of a blink since its peak
    if k > 1.0 - ALARM_UP:
        return (k - (1.0 - ALARM_UP)) / ALARM_UP
    return max(0.0, 1.0 - k / ALARM_DOWN)


_halos = {}                     # the red halo, by radius and brightness step, made once each


def _halo(rad, level):
    """A round red glow fading to nothing at rad pixels, level / HALO_LEVELS bright, to add
    to the screen; kept."""
    pic = _halos.get((rad, level))
    if pic is None:
        pic = pygame.Surface((2 * rad, 2 * rad))
        f0 = level / HALO_LEVELS
        for k in range(rad, 0, -2):
            f = f0 * HALO_GAIN * (1 - k / rad) ** 1.5
            pygame.draw.circle(pic, [min(255, int(c * f)) for c in HALO_RED], (rad, rad), k)
        _halos[(rad, level)] = pic
    return pic


def draw(r, game):
    """The racer: the ship model, banked into the steering and hovering a little,
    projected vertex by vertex and painted far faces first."""
    scr, proj = r.screen, r.proj
    pz, a, fl = game.sled_z, game.theta, game.flat
    roll = -BANK * game.steer
    cr, sr = math.cos(roll), math.sin(roll)
    lift = SHIP_HOVER + BOB * math.sin(game.t * BOB_RATE)
    pts, scr_pts = [], []
    for x, y, z in SHIP.verts:
        y -= SHIP_PIVOT                                       # bank round a point mid-height
        x, y = x * cr - y * sr, x * sr + y * cr
        y += SHIP_PIVOT + lift
        p = proj(pz + z, a, x, y, True, fl)
        if not p:
            return
        pts.append((x, y, z))
        scr_pts.append(p)
    r.shadow(pz, a, SHADOW, fl)

    hot = game.boost > 0
    flame = FLAME_HOT if hot else FLAME
    # Exhaust flames first, one per nozzle: they trail behind the ship, so it covers them.
    # They stretch with speed, much further on boost, and flicker: a wide outer glow,
    # the flame, and a white-hot core.
    s = game.speed / SPEED_CAP
    length = FLAME_BASE + FLAME_STRETCH * s * (FLAME_BOOST if hot else 1.0)
    length *= 1.0 + (0.35 if hot else 0.2) * random.random()
    nearest = game.cam_z + FLAME_CLEAR                       # tails stop short of the camera
    for idx, mat in SHIP.faces:
        if mat != "glow" or game.engine_off:                  # no flames with the engine off
            continue
        cx, cy, cz = (sum(pts[i][c] for i in idx) / len(idx) for c in range(3))
        corners = [scr_pts[i][:2] for i in idx]
        mx = sum(p[0] for p in corners) / len(corners)
        my = sum(p[1] for p in corners) / len(corners)
        for f_len, f_wide, f_white in FLAME_LAYERS:
            tail = proj(max(nearest, pz + cz - length * f_len), a, cx, cy, True, fl)
            if not tail:
                continue
            base = [(mx + (x - mx) * f_wide, my + (y - my) * f_wide) for x, y in corners]
            col = mix(flame, (255, 255, 255), f_white)
            for i in range(len(base)):
                pygame.draw.polygon(scr, col, (base[i], base[i - 1], tail[:2]))

    for e in game.effects:                                   # exhaust bursts, behind the hull
        if "follow" in e:
            r._object(e)

    glow = alarm_glow(game)
    if glow > 0:                                             # the alarm's red halo, behind it
        xs = [p[0] for p in scr_pts]
        ys = [p[1] for p in scr_pts]
        rad = int(HALO_SIZE * max(max(xs) - min(xs), max(ys) - min(ys)) / 2) // 4 * 4 + 4
        level = max(1, round(glow * HALO_LEVELS))
        cx, cy = int((max(xs) + min(xs)) / 2), int((max(ys) + min(ys)) / 2)
        scr.blit(_halo(rad, level), (cx - rad, cy - rad), special_flags=pygame.BLEND_RGB_ADD)

    faces = []
    for idx, mat in SHIP.faces:
        s = [scr_pts[i] for i in idx]
        # Facing the camera? Screen-space winding tells, perspective included.
        area = sum(s[i - 1][0] * s[i][1] - s[i][0] * s[i - 1][1] for i in range(len(s)))
        if area * SHIP_WINDING <= 0:
            continue
        # Glowing nozzles are decals on the hull: paint them last. Otherwise far first
        # (a small projection scale means far away).
        faces.append((mat == "glow", sum(p[2] for p in s) / len(s), idx, mat, s))
    faces.sort(key=lambda f: f[:2])
    # Invincible: the hull shimmers, a rainbow rippling across its faces, and turns a
    # little see-through. It is painted on a layer of its own, then laid over the scene.
    shield = game.invincible > 0
    red = ALARM_TINT * glow
    hull = scr
    if shield:
        xs = [p[0] for p in scr_pts]
        ys = [p[1] for p in scr_pts]
        x0, y0 = int(min(xs)) - 2, int(min(ys)) - 2
        hull = pygame.Surface((int(max(xs)) - x0 + 4, int(max(ys)) - y0 + 4), pygame.SRCALPHA)
    for k, (_, _, idx, mat, s) in enumerate(faces):
        col, lit = MATERIALS.get(mat, DEFAULT)
        if mat == "glow":
            col = flame
        elif red:                                           # the alarm's red glow, shaded too
            col = mix(col, ALARM_RED, red)
        if lit:
            p0, p1, p2 = pts[idx[0]], pts[idx[1]], pts[idx[2]]
            u = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
            v = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]) or 1.0
            d = (n[0] * SHIP_LIGHT[0] + n[1] * SHIP_LIGHT[1] + n[2] * SHIP_LIGHT[2]) / ln
            shade = 0.38 + 0.62 * max(0.0, d * SHIP_WINDING_N)
            col = (int(col[0] * shade), int(col[1] * shade), int(col[2] * shade))
        poly = [p[:2] for p in s]
        if shield:
            hue = (game.t * SHIMMER_SPEED + k * SHIMMER_SPREAD) % 1.0
            col = mix(col, rainbow(hue), SHIMMER_TINT)
            poly = [(x - x0, y - y0) for x, y in poly]
        pygame.draw.polygon(hull, col, poly)
        pygame.draw.polygon(hull, (col[0] // 2, col[1] // 2, col[2] // 2), poly, 1)
    if shield:
        hull.set_alpha(int(SHIMMER_ALPHA + SHIMMER_PULSE * math.sin(game.t * 9)))
        scr.blit(hull, (x0, y0))
        neon = rainbow(game.t * SHIMMER_SPEED)              # edges cycle too, drawn bolder
        # The outline: edges of the faces turned towards us that no other such face
        # shares (the silhouette), opaque and bold, so the see-through ship still reads.
        count = {}
        for _, _, idx, mat, _ in faces:
            if mat != "glow":
                for i, j in zip(idx, idx[1:] + idx[:1]):
                    e = (min(i, j), max(i, j))
                    count[e] = count.get(e, 0) + 1
        for (i, j), c in count.items():
            if c == 1:
                pygame.draw.line(scr, neon, scr_pts[i][:2], scr_pts[j][:2], SHIMMER_OUTLINE)
    for idx, mat in SHIP.lines:                              # neon edges, on top of it all
        col = neon if shield else MATERIALS.get(mat, DEFAULT)[0]
        if red:
            col = mix(col, ALARM_RED, red)
        pygame.draw.lines(scr, col, False, [scr_pts[i][:2] for i in idx], 3 if shield else 2)
