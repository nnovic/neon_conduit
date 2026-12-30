#!/usr/bin/env python3
"""Make a video of a drone's evolution, prompt by prompt, for social networks.

    python3 tools/drone_evolution_video.py wisp|chain|stinger|warden [-o FILE] [--preview]

A vertical video (1080x1920, 30 fps, silent): the drone as it first was, then each step,
the prompt that asked for a change typing itself into a chat bubble, above the drone it led
to, flying live as the game draws it (the stinger, and moves that only show at speed, met
racing), with a line saying what changed. Written to
promo/neon_conduit_<drone>_evolution.mp4 unless -o says; --preview saves a sheet of stills
(the end of each step) instead.

The drone's versions are in tools/drone_history/<drone>/: its module as it stood after each
step, each loaded in place of the game's own while its step is filmed (many of the wisp's,
the chain's and the warden's were tried and replaced the same day, never committed; the
stinger's are as its commits left it). Encoding uses GStreamer (gst-launch-1.0 with
x264enc and mp4mux), as the promo videos do.
"""
import argparse
import importlib.util
import math
import os
import random
import subprocess
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pygame                                                   # noqa: E402

pygame.init()
pygame.display.set_mode((1, 1))

from neon_conduit import drones                                 # noqa: E402
from neon_conduit.audio import Silent                           # noqa: E402
from neon_conduit.config import FOCAL, PLAYER_D, SCREEN, SEG    # noqa: E402
from neon_conduit.game import Controls, Game                    # noqa: E402
from neon_conduit.geometry import lat_angle, lat_pos         # noqa: E402
from neon_conduit.level import Level, new_section               # noqa: E402
from neon_conduit.render import Renderer                        # noqa: E402

HISTORY = os.path.join(ROOT, "tools", "drone_history")
FONT = os.path.join(ROOT, "neon_conduit", "assets", "RussoOne-Regular.ttf")

W, H, FPS = 1080, 1920, 30      # the video: vertical, for Reels, Shorts, TikTok
STEP_T = 3.4                    # seconds a step stays on screen...
INTRO_T = 2.6                   # ...the first version's...
OUTRO_T = 4.0                   # ...and the last step's, longer, with the closing line
FADE_T = 0.45                   # a step's view fades in over the last one's in this long (s)
TYPE_T = 0.9                    # the prompt types itself in this long (s)
K = 2                           # the scene is drawn at twice the game's resolution
VIEW_Y, VIEW_H = 720, 860       # the view's top and height on the video (full width)

BG_TOP, BG_BOT = (10, 12, 30), (4, 5, 14)
ORANGE, CYAN, WHITE, GREY = (255, 140, 40), (90, 220, 255), (240, 242, 255), (140, 150, 180)
BUBBLE = (28, 32, 62)

# Each drone's film: how it is shown, and its steps: (version in drone_history/<drone>/,
# options, prompt (None: the first version), what it gave). Options: "style", a wisp's
# rotors ("ducted" / "open"); "pods", a chain's number of wagons; "scene": "door", the
# drone filmed going from a road through a door into a tube instead of in the tube; "scene":
# "meet", the sled racing up to it (see MeetScene for that scene's own options).
FILMS = {
    "wisp": {
        "subtitle": "The wisp, prompt by prompt",
        "ahead": 7.0,           # the drone this far ahead of the sled (world units)...
        "angle": 0.5,           # ...this far round the tube (radians, right of the floor)...
        "crop": 440,            # ...in this wide a view round it (render pixels)
        "steps": [
            ("00_original", {}, None, "The original wisp: an orange diamond with a pale eye"),
            ("01_gem", {}, "I'd like wisps to be a bit bigger, with a more elaborate design.",
             "A spiked gem in a spinning ring"),
            ("02_quadcopter", {"style": "ducted"},
             "What about a design like these quadcopter photos? Orange. Try ducted, in rings, first...",
             "A little orange quadcopter, its rotors in rings"),
            ("02_quadcopter", {"style": "open"}, "...and then open.", "The same, with bare rotors"),
            ("03_smears", {"style": "open"},
             "The rotors should look much faster: a blurry, trailing, semi-transparent mass, almost flickering.",
             "See-through blurs, trailing smears"),
            ("04_ghost_disc", {"style": "open"},
             "Something more like this video. The ghost disc, with a brighter ring at the tips.",
             "A ghost disc with bright tips"),
            ("05_strobe", {"style": "open"}, "Oh no, try 2.", "Strobe: faint copies of the blades, turning slowly"),
            ("06_rolling_shutter", {"style": "open"}, "Let's try 3?", "Rolling shutter: the blades bent into arcs"),
            ("07_flicker", {"style": "open"}, "Return to v2, but add flickering.",
             "Back to the strobe, each copy flickering"),
            ("07_flicker", {"style": "ducted"}, "Keep the ducted version.", "The rings are back"),
            ("08_blue_light", {}, "Replace the eye with a blue light.", "A pulsing blue light"),
            ("09_camera_ball", {}, "Hmmm, maybe a shiny black ball (like a security camera)?", "A camera dome"),
            ("10_unsteady", {}, "Its flight could be more realistic if it was less steady.",
             "It bobs, drifts, rocks, and leans into its swing"),
            ("11_bigger", {}, "Make the wisps slightly bigger, like 10% maybe?", "10% bigger"),
            ("12_blue_lights", {}, "The four yellow dots (lights?): make them a vivid blue.", "Blue rotor lights"),
            ("13_contrast", {}, "(better contrast)", "Dark rims, bright centres"),
            ("14_halo", {}, "Let's try adding a sort of bright halo.", "A glowing, pulsing halo"),
            ("15_steady_halo", {}, "No blinking, halo is maxed all the time.", "A steady glow"),
            ("16_brighter_halo", {}, "Let's exaggerate the halo even more in brightness.", "Burning white"),
            ("17_no_outline", {}, "Get rid of the black outline of the lightbulbs.", "Pure glow"),
            ("18_bluish_halo", {}, "Good, but just make the halo kind of slightly blueish.", "A blue-white halo"),
            ("19_wasp", {"scene": "meet", "pack": "single", "extras": {"swing": 0.15, "aggressive": 1.0},
                         "ahead": 105.0, "speed": 0.75, "fire": 9.0, "secs": 4.6},
             "When \u201caggressive\u201d is activated, the wisp flies erratically like an aggressive wasp.",
             "Red, darting into the sled's way"),
            ("20_backs_away", {"scene": "meet", "pack": "straight", "ahead": 165.0, "speed": 0.8,
                               "fire": 10.0, "secs": 5.0},
             "I know, let's make it even more dramatic by going backward for a while.",
             "It rushes in, stops, backs away, then comes on again"),
            ("21_halo_by_distance", {"scene": "meet", "pack": "sway", "extras": {"swing": 0.08},
                                     "ahead": 180.0, "speed": 0.78, "fire": 9.0},
             "The halo around the lights should be dimmer and smaller when far away.",
             "Today's wisp: its lights grow as it nears"),
        ],
    },
    "chain": {
        "subtitle": "The chain, prompt by prompt",
        "ahead": 6.0,
        "angle": 0.95,
        "crop": 640,
        "steps": [
            ("00_original", {}, None, "The original chain: three linked magenta pods"),
            ("01_orbs", {}, "Let's modify the look of the chain. Let's make it a bit more elaborate.",
             "Glossy orbs with rings, tied by tethers of light"),
            ("02_gondolas", {}, "Instead of the balls, I imagine something more wagon-looking, "
                                "like gondola lift cabins maybe.", "Gondola cabins hanging from a cable"),
            ("03_photo_gondolas", {}, "Something more like this. [a photo of ski-lift gondolas]",
             "Tinted glass, flared sides, curved hangers"),
            ("04_tethers_back", {}, "Let's restore the twisting tethers between the pods.",
             "The tethers are back"),
            ("05_train", {}, "The pods are not suspended on a cable, they are like wagons of a train.",
             "No more cable: a train"),
            ("06_longer", {}, "Make the pods longer, reducing the distance between them.",
             "Longer wagons, closer together"),
            ("07_freight", {}, "Simplify the design: not a public transportation system, "
                               "but self-driven freight wagons.", "Cargo containers with a sensor bar"),
            ("08_bigger_no_tethers", {}, "30% bigger. Also, remove the twisting tethers: "
                                         "they're hidden from view at all times.", "30% bigger, no tethers"),
            ("09_bigger_again", {}, "A bit bigger.", "15% more"),
            ("10_fewer_ribs", {}, "Reduce the number of vertical lines on the sides.", "Fewer ribs"),
            ("11_door_fix", {"scene": "door"}, "Careful: when the chain gets into the tunnel, "
                                               "the drawing goes through the walls.",
             "Through the door on the road, then up the wall"),
            ("12_plain_sides", {}, "You can remove all the vertical grey lines on the sides.", "Plain sides"),
            ("13_pods_per_level", {"pods": 6}, "Make the number of pods in the chain configurable "
                                               "per difficulty level.", "1 to 8 wagons"),
            ("14_scatter", {"scene": "meet", "pack": "scatter", "extras": {"pods": 5}, "ahead": 120.0,
                            "speed": 0.75, "secs": 4.6},
             "Alternate pattern for the chain: all the pods are separated and go in different directions.",
             "The train uncouples and fans out"),
            ("15_wall", {"scene": "meet", "pack": "train", "extras": {"pods": 3, "aggressive": 1.0},
                         "where": "ground", "ahead": 125.0, "speed": 0.75, "secs": 4.6},
             "Aggressive mode: make the whole chain turn at 90\u00b0 so that it forms a wall.",
             "A red train that turns into a wall"),
            ("15_wall", {"scene": "meet", "pack": "train", "extras": {"pods": 3, "aggressive": 1.0},
                         "ahead": 125.0, "speed": 0.75, "secs": 4.6},
             "The wagons should be trapezoidal, so that the chain can follow the curve of the tunnel.",
             "Its wagons fit the curve of the tunnel"),
            ("16_no_glow", {}, "Remove the glow from the white rectangle.", "A plain sensor bar"),
            ("17_one_shape", {}, "The shape it has on the tunnel walls should be the shape it has all the "
                                 "time: no shape changing.", "Today's chain: one solid shape everywhere"),
        ],
    },
    "stinger": {
        "subtitle": "The stinger, prompt by prompt",
        "race": True,           # filmed racing: the sled at full speed, the stingers coming
        "step_t": 4.6,          # from behind; each step this long (s)
        "steps": [
            ("00_original", {}, None, "The first stinger: it overtakes from behind, then cuts across ahead"),
            ("01_tail_swing", {}, "The stinger has some kind of tail. I'd like that tail to be "
                                  "animated with a gentle swing.", "A gently swinging tail"),
            ("02_turn_round", {}, "When the stinger reaches its return point, it shall turn around "
                                  "and face the sled.", "It turns round to face the sled"),
            ("03_packs", {"pack": "ring"}, "Stingers will usually come in packs. One pattern is when "
                                           "they come all at once, making a circle...",
             "A ring of six, all at once"),
            ("03_packs", {"pack": "ring in turn", "secs": 6.4},
             "...another uses the same circle, but each stinger comes one after the other.",
             "The same ring, one after the other"),
            ("04_ribbon_tail", {}, "When the stinger turns, the tail should turn more elegantly.",
             "The tail curves round like a ribbon"),
            ("05_gap_aggressive", {"pack": "ring", "gap": 1.0, "aggressive": 0.5},
             "Extra behaviours: a gap in the ring (an escape route), and suicidal stingers "
             "(aiming at the sled instead of going straight).", "A gap to slip through, red stingers homing in"),
            ("06_gap_places", {"pack": "ring", "gap": 2},
             "The gap is a stinger removed from the ring, not on the sled's way but one or two "
             "stingers away.", "The gap two places from the sled's line"),
            ("07_spacing", {"pack": "ring", "spacing": 3.0, "where": "ground"},
             "The number of stingers works in tunnels, not on narrow outdoor sections: set the "
             "spacing between stingers instead.", "Today's stinger: rings that fit roads as well as tubes"),
        ],
    },
    "warden": {
        "subtitle": "The warden, prompt by prompt",
        "ahead": 7.0,
        "angle": 0.75,
        "crop": 560,
        "steps": [
            ("00_original", {}, None, "The original warden: a flat, dark hexagon"),
            ("01_sentinel_shield", {}, "Please suggest a more elaborate design. [...] Go with the Sentinel shield.",
             "A sentinel's shield, its eye watching the sled"),
            ("02_thicker", {}, "It's nice, but a bit flat.", "A thicker slab, its plate standing out"),
            ("03_no_eye", {}, "Remove the eye.", "No more eye"),
            ("04_depth", {}, "Add depth.", "Twice as deep, with chamfered edges"),
            ("05_more_depth", {}, "More.", "Deeper still"),
            ("06_flat_face", {}, "The front should be flatter, as it initially was. Only the body needed "
                                 "to be elongated.", "A flat face on a long body"),
            ("07_dark_body", {}, "The body should be the same dark color, not grey.", "Dark all over"),
            ("08_whole_on_walls", {}, "The drawing of the warden has an issue when it's on the tunnel walls.",
             "Its body no longer sinks into the wall"),
            ("09_pair", {"scene": "meet", "pack": "pair", "ahead": 195.0, "speed": 0.75, "steer": True,
                         "secs": 4.6},
             "Alternative: a second warden, with sufficient space between them so that the sled can fly "
             "in between.", "Two wardens, and a way through"),
            ("09_pair", {"scene": "meet", "pack": "pair", "where": "ground", "ahead": 200.0,
                         "speed": 0.95, "steer": True, "secs": 4.6},
             "On narrow roads: one warden ahead of the other, so that the sled gets through by slaloming.",
             "On a narrow road: a slalom"),
            ("10_aggressive", {"scene": "meet", "pack": "pair", "extras": {"aggressive": 1.0},
                               "where": "ground", "ahead": 270.0, "speed": 0.95, "steer": True, "secs": 5.6},
             "Aggressive, on narrow roads: both wardens changing sides at the same time.",
             "They swap sides, until the last moment"),
            ("11_whole_rim", {}, "I noticed some glitches in the drawing of wardens.",
             "Today's warden: a clean, unbroken rim"),
        ],
    },
}
RACE_AHEAD = 2.0                # in a racing scene, the drones placed this far ahead of the sled
                                # (stingers wait there for it, then come from behind)...
RACE_SPEED = 0.55               # ...the sled at this fraction of top speed, so the stingers, once
                                # turned round, take their time to come...
RACE_FIRE = 24.0                # ...the guns firing once one has, this near (world units)...
RACE_CROP_H = 600               # ...the view this high, cut from the game's (render pixels)...
RACE_CROP_BOTTOM = 230          # ...this far above its bottom: from the sled to far ahead
RACE_SHIELD = 6.0               # a drone this near (world units) is rammed, not crashed into
MEET_PASS = 4.7                 # in a meeting scene, the sled steers past a slalom's warden this far
                                # to its side (world units: it crashes within 3.7)...
MEET_LOOK = 60.0                # ...once this near it (world units)
DOOR_SPEED = 11.0               # in a door scene, the chain flies on this fast (units a second)...
DOOR_FROM = -33.0               # ...its first wagon starting this far from the door...
DOOR_BACK = 40.0                # ...the sled this far before the door...
DOOR_CROP = 1150                # ...in this wide a view round the door (render pixels)


def load(drone, name):
    """A version of the drone from tools/drone_history/<drone>/, as a drone module (its
    relative imports resolved in the game's drones package)."""
    spec = importlib.util.spec_from_file_location("neon_conduit.drones._%s_%s" % (drone, name),
                                                  os.path.join(HISTORY, drone, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "ARMOURED"):            # the first drones, older than what the game's
        mod.ARMOURED = False                    # drones/__init__ now asks: shot down, one shot
    if not hasattr(mod, "hit"):
        mod.hit = lambda o: True
    return mod


def pack_members(mod, opts, track, z):
    """The settings for new() of the pack opts asks for ("pack": its pattern, none: one
    drone alone; "gap", "aggressive": its extras; "spacing": metres between neighbours, else
    the version's own ring size), as that version of the drone lays packs out."""
    pattern = opts.get("pack")
    if pattern is None:
        return [{}]
    if mod.pack.__code__.co_argcount == 1:      # the first packs: always a full ring
        return mod.pack(pattern)
    size = mod.size_for(opts["spacing"], track, z) if "spacing" in opts else mod.RING
    # (aggressive stingers were called suicidal in the versions before the name changed)
    angry = "aggressive" if "aggressive" in mod.pack.__code__.co_varnames else "suicidal"
    return mod.pack(pattern, size, random.Random(3), gap=opts.get("gap", 0),
                    **{angry: opts.get("aggressive", 0.0)})


class RaceScene:
    """One version of a drone met racing, as the drone editor's preview shows it: the sled at
    full speed down a straight tube (or road), the drones placed just ahead of it; the guns
    fire once they have all turned round to face the sled."""

    def __init__(self, drone, film, mod, opts):
        drones.TYPES[drone] = mod
        self.mod = mod
        where = opts.get("where", "tube")
        sections = [new_section(length=400, kind=where) for _ in range(3)]
        self.g = g = Game(None, Silent(), Level(drone, 999.0, sections, []))
        g.state = "play"
        g.cam_z = 20 * SEG - PLAYER_D
        g.prev_z = g.sled_z
        g.speed = g.max_speed * RACE_SPEED
        g.flat = 0.0 if where == "tube" else 1.0
        g.theta = g.roll = g.omega = 0.0
        z = g.sled_z + RACE_AHEAD
        g.track.objects = [drones.new(drone, z, random.Random(1), **m)
                           for m in pack_members(mod, opts, g.track, z)]
        self.surf = pygame.Surface((SCREEN[0] * K, SCREEN[1] * K))
        self.r = Renderer(self.surf, focal=FOCAL * K)

    def step(self):
        """A 60th of a second of the race."""
        g = self.g
        fire = any(o.get("kind") == "drone" and o.get("cut_t", 0.0) > self.mod.CUT_TIME
                   and o["z"] - g.sled_z < RACE_FIRE for o in g.track.objects)
        g.update(1 / 60, Controls(0, fire))
        g.time_left = 99
        # An aggressive one that gets through is rammed, not crashed into: the show goes on (the
        # shield shows only that long)
        near = any(o.get("kind") == "drone" and abs(o["z"] - g.sled_z) < RACE_SHIELD
                   and o.get("cut_t", 0.0) > 0 for o in g.track.objects)
        g.invincible = 0.1 if near else 0.0
        g.speed = g.max_speed * RACE_SPEED

    def view(self):
        """The middle of the game's view, VIEW_H / W high."""
        self.r.draw(self.g)
        rect = pygame.Rect(0, 0, RACE_CROP_H * W // VIEW_H, RACE_CROP_H)
        rect.midbottom = (self.surf.get_width() // 2, self.surf.get_height() - RACE_CROP_BOTTOM)
        return self.surf.subsurface(rect.clip(self.surf.get_rect())).copy()


class MeetScene(RaceScene):
    """One version of a drone met from the front, the sled racing up to it, for the moves that
    only show at speed. Options: "pack", its pattern ("single": alone), and "extras", what its
    difficulty level sets; "ahead", how far off it starts (world units); "speed", the sled's
    (share of top speed); "where", the kind of track; "fire", the guns firing once it is this
    near (none: never); "steer", True: the sled finds its way between or round wardens."""

    def __init__(self, drone, film, mod, opts):
        super().__init__(drone, film, mod, {"where": opts.get("where", "tube")})
        self.opts, g = opts, self.g
        rng, extras = random.Random(3), opts.get("extras", {})
        pack = [mod.single(rng, **extras)] if opts["pack"] == "single" else mod.pack(opts["pack"], 1, rng, **extras)
        g.speed = g.max_speed * opts["speed"]
        g.track.objects = [drones.new(drone, g.sled_z + opts["ahead"], random.Random(1), **m) for m in pack]
        for o in g.track.objects:               # met on the sled's line, unless it has lines of its own
            if "fan" not in o:
                o["a0"] = lat_angle(-o["pair"] * mod.PAIR_GAP / 2) if "pair" in o else 0.0

    def steering(self, left):
        """Left, right or straight on (-1, 1, 0), to get past the wardens left ahead."""
        g = self.g
        me = lat_pos(g.theta, g.track.open[int(g.sled_z // SEG)])
        at = [lat_pos(o["a"], g.track.open[int(o["z"] // SEG)]) for o in left]
        if left[0].get("slalom"):               # past the next one, on the side with room
            goal = at[0] - math.copysign(MEET_PASS, at[0]) if left[0]["z"] - g.sled_z < MEET_LOOK else 0.0
        else:                                   # between the two
            goal = sum(at) / len(at)
        off = goal - me - 2.0 * g.omega         # (omega: it is already moving that way)
        return 1 if off > 0.3 else -1 if off < -0.3 else 0

    def step(self):
        """A 60th of a second of the race; what the sled can't avoid it rams unharmed."""
        g, opts = self.g, self.opts
        left = sorted((o for o in g.track.objects if o.get("kind") == "drone" and o["z"] > g.sled_z - 3.0),
                      key=lambda o: o["z"])
        near = left[0]["z"] - g.sled_z if left else math.inf
        way = self.steering(left) if left and opts.get("steer") else 0
        g.invincible = 0.1 if near < RACE_SHIELD and not opts.get("steer") else 0.0
        g.update(1 / 60, Controls(way, 0.0 < near < opts.get("fire", 0.0)))
        g.time_left = 99
        g.speed = g.max_speed * opts["speed"]


class Scene:
    """One version of a drone flying a little ahead of a sled standing still: in a tube, the
    same way ahead all along; or (a door scene) flying on from a road through a door into a
    tube."""

    def __init__(self, drone, film, mod, opts):
        drones.TYPES[drone] = mod
        self.drone, self.film, self.opts = drone, film, opts
        self.door = opts.get("scene") == "door"
        sections = ([new_section(length=40, kind="ground"), new_section(length=200, kind="tube")] if self.door
                    else [new_section(length=400, kind="tube") for _ in range(3)])
        self.g = g = Game(None, Silent(), Level(drone, 999.0, sections, []))
        g.state = "play"
        self.door_z = 40 * SEG
        g.cam_z = (self.door_z - DOOR_BACK if self.door else 20 * SEG) - PLAYER_D
        g.prev_z = g.sled_z
        self.w, self.t = None, 0.0
        for _ in range(3):
            self.step()
        a0 = film["angle"]
        self.w = w = drones.new(drone, self.where(), random.Random(1), a0=a0, amp=0.0, v=0.0, ph=1.0)
        if drone == "wisp":
            w.update(swing=0.03, w=1.3, a0=a0)  # a small swing, to stay in view
        if "pods" in opts:
            w["pods"] = list(range(opts["pods"]))
        if "style" in opts:
            mod.ROTOR_STYLE = opts["style"]
        g.track.objects = [w]
        self.surf = pygame.Surface((SCREEN[0] * K, SCREEN[1] * K))
        self.r = Renderer(self.surf, focal=FOCAL * K)

    def where(self):
        """Where the drone (a chain: its first wagon) is now."""
        if self.door:
            return self.door_z + DOOR_FROM + DOOR_SPEED * self.t
        return self.g.sled_z + self.film["ahead"]

    def step(self):
        """A 60th of a second; the sled kept still and unharmed, the drone where it goes."""
        g = self.g
        g.update(1 / 60, Controls(0, False))
        g.speed, g.time_left, g.invincible = 0, 99, 99
        self.t += 1 / 60
        if self.w:
            self.w["z"] = self.where()
            if "zb" in self.w:
                self.w["zb"] = self.w["z"]

    def view(self):
        """The scene drawn, cut round the drone's middle (a chain's middle wagon; in a door
        scene, round the door), VIEW_H / W high."""
        self.r.draw(self.g)
        crop = self.film["crop"]
        if self.door:
            z, a, up, crop = self.door_z, 0.0, 3.0, DOOR_CROP
        else:
            z, a, up = self.w["z"], self.film["angle"], 1.5
            if "zb" in self.w:                  # a chain: round its middle wagon
                z += getattr(drones.TYPES[self.drone], "GAP", 0.0) * (len(self.w["pods"]) - 1) / 2
        c = self.r.proj(z, a, 0.0, up, True)
        rect = pygame.Rect(0, 0, crop, crop * VIEW_H // W)
        rect.center = (int(c[0]), int(c[1]))
        return self.surf.subsurface(rect.clip(self.surf.get_rect())).copy()


def gradient_text(font, text, top, bottom):
    """Text filled with a vertical gradient (the title screen's neon look)."""
    mask = font.render(text, True, (255, 255, 255))
    grad = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
    h = mask.get_height()
    for y in range(h):
        k = y / max(1, h - 1)
        grad.fill([int(a + (b - a) * k) for a, b in zip(top, bottom)] + [255], (0, y, mask.get_width(), 1))
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return grad


def wrap(font, text, width):
    """Text cut into lines no wider than width pixels."""
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if font.size(t)[0] > width and cur:
            lines.append(cur)
            cur = word
        else:
            cur = t
    return lines + [cur] if cur else lines


class Video:
    """The frames: a header, the prompt bubble, the view, what it gave, progress dots."""

    def __init__(self, film):
        self.steps = film["steps"]
        self.closing = "%d prompts. One drone. Made with Claude Code." % (len(self.steps) - 1)
        sans = pygame.font.match_font("inter") or pygame.font.match_font("dejavusans")
        self.f_prompt = pygame.font.Font(sans, 50)
        self.f_label = pygame.font.Font(sans, 30)
        self.f_end = pygame.font.Font(sans, 38)
        self.f_step = pygame.font.Font(FONT, 34)
        self.f_result = pygame.font.Font(FONT, 44)
        self.title = gradient_text(pygame.font.Font(FONT, 92), "NEON CONDUIT", (255, 230, 120), (255, 70, 160))
        self.sub = pygame.font.Font(FONT, 40).render(film["subtitle"], True, CYAN)
        self.back = pygame.Surface((W, H))
        for y in range(H):
            self.back.fill([int(a + (b - a) * y / H) for a, b in zip(BG_TOP, BG_BOT)], (0, y, W, 1))
        self.scr = pygame.Surface((W, H))

    def bubble(self, prompt, t, y=330):
        """The prompt in a chat bubble, typing itself in over TYPE_T."""
        scr = self.scr
        lines = wrap(self.f_prompt, "\u201c" + prompt + "\u201d", W - 200)
        n = int(len(" ".join(lines)) * min(1.0, t / TYPE_T))
        box = pygame.Rect(60, y, W - 120, 70 + 64 * len(lines))
        pygame.draw.rect(scr, BUBBLE, box, border_radius=34)
        pygame.draw.polygon(scr, BUBBLE, ((box.right - 120, box.bottom - 2), (box.right - 60, box.bottom + 34),
                                          (box.right - 60, box.bottom - 2)))
        scr.blit(self.f_label.render("prompt", True, GREY), (box.x + 40, y - 42))
        shown = 0
        for i, line in enumerate(lines):
            part = line[:max(0, n - shown)]
            shown += len(line) + 1
            if part:
                scr.blit(self.f_prompt.render(part, True, WHITE), (box.x + 40, y + 34 + 64 * i))

    def frame(self, view, k, t, last_view, base=STEP_T):
        """Step k's frame, t seconds into it, its view fading in over last_view."""
        scr, steps = self.scr, self.steps
        name, opts, prompt, result = steps[k]
        scr.blit(self.back, (0, 0))
        scr.blit(self.title, ((W - self.title.get_width()) // 2, 60))
        scr.blit(self.sub, ((W - self.sub.get_width()) // 2, 170))
        label = "WHERE IT STARTED" if k == 0 else "STEP %d / %d" % (k, len(steps) - 1)
        lab = self.f_step.render(label, True, ORANGE)
        scr.blit(lab, ((W - lab.get_width()) // 2, 250))
        if prompt:
            self.bubble(prompt, t)
        v = pygame.transform.smoothscale(view, (W, VIEW_H))
        fade = min(1.0, t / FADE_T) if last_view is not None else 1.0
        if fade < 1.0:
            scr.blit(pygame.transform.smoothscale(last_view, (W, VIEW_H)), (0, VIEW_Y))
            v.set_alpha(int(255 * fade))
        scr.blit(v, (0, VIEW_Y))
        for y in (VIEW_Y, VIEW_Y + VIEW_H):
            pygame.draw.line(scr, ORANGE, (0, y), (W, y), 3)
        # What it gave, rising in once the prompt is typed.
        a = max(0.0, min(1.0, (t - TYPE_T * 0.8) / 0.35)) if prompt else min(1.0, t / 0.4)
        if a > 0:
            res = self.f_result.render(result, True, CYAN if k < len(steps) - 1 else ORANGE)
            if res.get_width() > W - 80:
                res = pygame.transform.smoothscale(res, (W - 80, res.get_height() * (W - 80) // res.get_width()))
            res.set_alpha(int(255 * a))
            scr.blit(res, ((W - res.get_width()) // 2, VIEW_Y + VIEW_H + 44 + int(20 * (1 - a))))
        if k == len(steps) - 1 and t > base:
            end = self.f_end.render(self.closing, True, WHITE)
            end.set_alpha(int(255 * min(1.0, (t - base) / 0.6)))
            scr.blit(end, ((W - end.get_width()) // 2, VIEW_Y + VIEW_H + 150))
        # Progress: a dot a step.
        gap = min(40, (W - 120) // max(1, len(steps) - 1))
        x0 = (W - gap * (len(steps) - 1)) // 2
        for i in range(len(steps)):
            col = ORANGE if i == k else (CYAN if i < k else (60, 66, 100))
            pygame.draw.circle(scr, col, (x0 + gap * i, H - 90), 9 if i == k else 6)
        return scr


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("drone", choices=sorted(FILMS), help="whose evolution to film")
    ap.add_argument("-o", "--out", help="the video file to write (default: promo/neon_conduit_<drone>_evolution.mp4)")
    ap.add_argument("--preview", action="store_true", help="save a sheet of stills next to it instead")
    args = ap.parse_args()
    film = FILMS[args.drone]
    out = args.out or os.path.join(ROOT, "promo", "neon_conduit_%s_evolution.mp4" % args.drone)
    enc = None
    if not args.preview:
        enc = subprocess.Popen(
            ["gst-launch-1.0", "-q", "-e", "fdsrc", "fd=0", "!",
             "rawvideoparse", "width=%d" % W, "height=%d" % H, "format=rgb", "framerate=%d/1" % FPS, "!",
             "videoconvert", "!", "video/x-raw,format=I420", "!",
             "x264enc", "speed-preset=slow", "bitrate=6000", "key-int-max=60", "!",
             "video/x-h264,profile=high", "!", "mp4mux", "faststart=true", "!",
             "filesink", "location=" + out],
            stdin=subprocess.PIPE)
    video, last_view, stills = Video(film), None, []
    steps = film["steps"]
    for k, (name, opts, prompt, result) in enumerate(steps):
        meet = opts.get("scene") == "meet"
        race = film.get("race", False) or meet
        scene = (MeetScene if meet else RaceScene if race else Scene)(args.drone, film, load(args.drone, name), opts)
        for _ in range(0 if race else 30):      # under way (a race is filmed from the start)
            scene.step()
        base = opts.get("secs", film.get("step_t", STEP_T))
        secs = (base if race else INTRO_T) if k == 0 else base + (OUTRO_T if k == len(steps) - 1 else 0)
        frames = int(secs * FPS)
        for f in range(frames):
            scene.step()
            scene.step()                        # a 60 Hz game, a 30 fps video
            view = scene.view()
            scr = video.frame(view, k, f / FPS, last_view, base)
            if enc:
                enc.stdin.write(pygame.image.tobytes(scr, "RGB"))
            elif f == frames - 1 or (opts.get("scene") == "door" and f in (frames // 4, frames // 2)) \
                    or (race and f in (frames * 3 // 10, frames // 2, frames * 7 // 10)):
                stills.append(pygame.transform.smoothscale(scr, (270, 480)))
        last_view = view
        print("step %d: %s" % (k, name), flush=True)
    if enc:
        enc.stdin.close()
        if enc.wait():
            sys.exit("encoding failed")
        print("wrote", out)
    else:
        sheet = pygame.Surface((6 * 270, (len(stills) + 5) // 6 * 480))
        for i, s in enumerate(stills):
            sheet.blit(s, (i % 6 * 270, i // 6 * 480))
        path = os.path.splitext(out)[0] + "_preview.png"
        pygame.image.save(sheet, path)
        print("wrote", path)


if __name__ == "__main__":
    main()
