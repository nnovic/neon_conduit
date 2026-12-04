#!/usr/bin/env python3
"""Look at one kind of drone, as the game draws it, in the tube or in the open.

    python3 tools/drone_viewer.py [drone]

The sled stands still on a long straight; the drone hangs in front of it, at the distance
and angle round the tube you set, going on with its own animation (pulsing, spinning,
blinking) but not moving. Space lets it loose instead: the sled cruises on its own (not
firing) and the drone does what it does in a race (a stinger overtakes and cuts across, a
hauler flies ahead and drops its mine...), again and again until Space is pressed again.

    Tab            the next kind of drone (Shift+Tab: the one before); 1 to 6 pick one
    T              the surroundings: tube, ground-level run, or air run (see-through tube)
    N              the next wall pattern (tube) or outdoor theme
    B              bend the track: straight, to the right, to the left
    Up / Down      the drone nearer / further (still view)
    Left / Right   the drone round the tube, left / right (still view); A / D too
    Space          still view / live: the drone doing its moves, the sled cruising
    R              live: start the run again
    S              save a screenshot (drone_<kind>_<surroundings>.png, in the current folder)
    Esc            quit
"""
import math
import os
import random
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from neon_conduit import drones  # noqa: E402
from neon_conduit.audio import Silent  # noqa: E402
from neon_conduit.config import PLAYER_D, SCREEN, SEG  # noqa: E402
from neon_conduit.game import Game  # noqa: E402
from neon_conduit.level import Level, new_object, new_section  # noqa: E402
from neon_conduit.patterns import PATTERNS  # noqa: E402
from neon_conduit.render import Renderer  # noqa: E402
from neon_conduit.themes import of_kind  # noqa: E402

SURROUNDINGS = ("tube", "ground", "air")
BENDS = (0.0, 0.3, -0.3)        # the track's bend for B: straight, right, left (level scale)
COURSE_SEGS = 400               # segments in each of the course's sections...
SECTIONS = 3                    # ...and how many sections (a long run for the live view)
SLED_SEG = 20                   # the still view's sled sits at this segment
DIST = (18.0, 6.0, 250.0, 1.0)  # the drone's distance ahead of the sled: start, least,
                                # most, and step per frame held (world units)
TURN = 1.5                      # how fast Left / Right move it round the tube (radians a second)
LIVE_AHEAD = 60                 # live: the drone is placed this many segments ahead...
LIVE_MAX = 14.0                 # ...and the run starts again after this many seconds, or
LIVE_BEHIND = 40.0              # once every drone is this far behind the sled (world units)
TEXT, DIM, ACCENT = (230, 235, 250), (150, 156, 185), (255, 80, 160)
KINDS = list(drones.TYPES)      # wisp, stinger, chain, warden, hauler, mine


def level_kind(name):
    """The level object kind (level.py) of drone type name: a wisp is a plain "drone"."""
    return "drone" if name == "wisp" else name


def blurbs():
    """One line about each kind of drone, from the list in drones/__init__.py's docstring."""
    out = {}
    for line in drones.__doc__.splitlines():
        parts = line.split(None, 1)
        if line.startswith("    ") and len(parts) == 2 and parts[0] in drones.TYPES:
            out[parts[0]] = parts[1].strip()
    return out


class Viewer:
    def __init__(self, screen, kind="wisp"):
        self.screen = screen
        self.renderer = Renderer(screen)
        self.font = pygame.font.Font(None, 26)
        self.big = pygame.font.Font(None, 48)
        self.blurb = blurbs()
        self.kind = KINDS.index(kind) if kind in KINDS else 0
        self.where = 0              # index in SURROUNDINGS
        self.looks = {w: 0 for w in SURROUNDINGS}   # index in each one's patterns / themes
        self.bend = 0
        self.dist = DIST[0]
        self.angle = 0.0
        self.live = False
        self.live_t = 0.0
        self.t = 0.0
        self.build()

    # ------------------------------------------------------------ the course
    def look_names(self):
        w = SURROUNDINGS[self.where]
        return [p.name for p in PATTERNS] if w == "tube" else of_kind(w)[0]

    def look(self):
        names = self.look_names()
        return names[self.looks[SURROUNDINGS[self.where]] % len(names)] if names else None

    def build(self):
        """A fresh game on a course all of the chosen surroundings, the sled at its start.
        Live, the drone is a level object ahead, as a level would place it; still, it is
        posed by hand each frame (pose)."""
        w = SURROUNDINGS[self.where]
        look = {"pattern": self.look()} if w == "tube" else {"theme": self.look()}
        sections = [new_section(length=COURSE_SEGS, kind=w, bend=BENDS[self.bend], **look)
                    for _ in range(SECTIONS)]
        objects = []
        name = KINDS[self.kind]
        if self.live:
            o = new_object(level_kind(name), SLED_SEG + LIVE_AHEAD, self.angle)
            objects.append(o)
        lv = Level("drone viewer", 999.0, sections, objects)
        g = self.game = Game(None, Silent(), lv)
        g.state = "play"
        g.t = self.t
        g.cam_z = SLED_SEG * SEG - PLAYER_D
        g.prev_z = g.sled_z
        g.speed = g.max_speed if self.live else 0.0
        g.flat = 0.0 if w == "tube" else 1.0
        g.theta = g.roll = g.omega = 0.0
        self.live_t = 0.0
        if not self.live:
            self.drone = drones.new(name, g.sled_z + self.dist, random.Random(1))
            g.track.objects = [self.drone]

    def pose(self):
        """The still view's drone where Up / Down and Left / Right put it, in a state that shows it
        (a stinger cutting across, not waiting unseen; a mine landed)."""
        o, z = self.drone, self.game.sled_z + self.dist
        o.update(z=z, a=self.angle, a0=self.angle)
        name = o["type"]
        if name == "chain":
            o["zb"] = z
        elif name == "stinger":
            o["phase"] = "cut"
        elif name == "hauler":
            o["phase"] = "hold"

    # ------------------------------------------------------------ input
    def key(self, ev):
        k = ev.key
        if k == pygame.K_TAB:
            self.kind = (self.kind + (-1 if ev.mod & pygame.KMOD_SHIFT else 1)) % len(KINDS)
        elif pygame.K_1 <= k < pygame.K_1 + len(KINDS):
            self.kind = k - pygame.K_1
        elif k == pygame.K_t:
            self.where = (self.where + 1) % len(SURROUNDINGS)
        elif k == pygame.K_n:
            self.looks[SURROUNDINGS[self.where]] += 1
        elif k == pygame.K_b:
            self.bend = (self.bend + 1) % len(BENDS)
        elif k == pygame.K_SPACE:
            self.live = not self.live
        elif k == pygame.K_r:
            pass                                    # rebuilt below: the run starts again
        elif k == pygame.K_s:
            path = "drone_%s_%s.png" % (KINDS[self.kind], SURROUNDINGS[self.where])
            pygame.image.save(self.screen, path)
            print("saved", os.path.abspath(path))
            return
        else:
            return
        self.build()

    def step(self, dt):
        self.t += dt
        g = self.game
        if self.live:
            g.update(dt, g.autopilot()._replace(fire=False))
            g.time_left = 999.0
            self.live_t += dt
            gone = all(o["z"] < g.sled_z - LIVE_BEHIND
                       for o in g.track.objects if o["kind"] == "drone")
            if g.state != "play" or self.live_t > LIVE_MAX or gone:
                self.build()
            return
        keys = pygame.key.get_pressed()
        lo, hi, rate = DIST[1], DIST[2], DIST[3] * 60
        self.dist = max(lo, min(hi, self.dist + (keys[pygame.K_DOWN] - keys[pygame.K_UP]) * rate * dt))
        self.angle = math.remainder(self.angle + (keys[pygame.K_RIGHT] + keys[pygame.K_d] - keys[pygame.K_LEFT] - keys[pygame.K_a]) * TURN * dt,
                                    2 * math.pi)
        g.t = self.t
        self.pose()

    # ------------------------------------------------------------ draw
    def text(self, s, pos, col=TEXT, font=None):
        font = font or self.font
        for c, off in (((0, 0, 0), 2), (col, 0)):
            self.screen.blit(font.render(s, True, c), (pos[0] + off, pos[1] + off))

    def draw(self):
        self.renderer.draw(self.game)
        name = KINDS[self.kind]
        self.text(name.upper(), (16, 12), ACCENT, self.big)
        self.text(self.blurb.get(name, ""), (16, 52))
        w = SURROUNDINGS[self.where]
        bend = ("straight", "bending right", "bending left")[self.bend]
        self.text("%s  -  %s  -  %s" % (w, self.look() or "random", bend), (16, 78), DIM)
        if self.live:
            state = "LIVE: the drone doing its moves (Space: still view, R: again)"
        else:
            state = "still: %.0f units ahead, %+.0f deg round the tube (Space: live)" % (
                self.dist, math.degrees(self.angle))
        self.text(state, (16, 104), DIM)
        self.text("Tab / 1-6 drone   T surroundings   N pattern/theme   B bend   "
                  "Up/Down distance   Left/Right angle   S screenshot   Esc quit",
                  (16, SCREEN[1] - 28), DIM)


def main():
    pygame.init()
    screen = pygame.display.set_mode(SCREEN)
    pygame.display.set_caption("Neon Conduit - drone viewer")
    viewer = Viewer(screen, sys.argv[1] if len(sys.argv) > 1 else "wisp")
    clock = pygame.time.Clock()
    while True:
        dt = min(0.05, clock.tick(60) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if ev.type == pygame.KEYDOWN:
                viewer.key(ev)
        viewer.step(dt)
        viewer.draw()
        pygame.display.flip()


if __name__ == "__main__":
    main()
