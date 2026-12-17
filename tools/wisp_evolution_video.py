#!/usr/bin/env python3
"""Make the video of the wisp's evolution, prompt by prompt, for social networks.

    python3 tools/wisp_evolution_video.py [-o promo/neon_conduit_wisp_evolution.mp4] [--preview]

A vertical video (1080x1920, 30 fps, silent, about 75 s): the original wisp, then 20 steps,
each the prompt that asked for a change, typing itself into a chat bubble, above the wisp
it led to, flying live in a tube as the game draws it, with a line saying what changed.
--preview saves a sheet of stills (the end of each step) instead of the video.

The wisp versions are in tools/wisp_history/: wisp.py as it stood after each step, each
loaded in place of the game's own wisp while its step is filmed (most were tried and
replaced the same day, never committed). Encoding uses GStreamer (gst-launch-1.0 with
x264enc and mp4mux), as the promo videos do.
"""
import argparse
import importlib.util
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
from neon_conduit.level import Level, new_section               # noqa: E402
from neon_conduit.render import Renderer                        # noqa: E402

HISTORY = os.path.join(ROOT, "tools", "wisp_history")
FONT = os.path.join(ROOT, "neon_conduit", "assets", "RussoOne-Regular.ttf")
OUT = os.path.join(ROOT, "promo", "neon_conduit_wisp_evolution.mp4")

W, H, FPS = 1080, 1920, 30      # the video: vertical, for Reels, Shorts, TikTok
STEP_T = 3.4                    # seconds a step stays on screen...
INTRO_T = 2.6                   # ...the original wisp's...
OUTRO_T = 4.0                   # ...and the last step's, longer, with the closing line
FADE_T = 0.45                   # a step's view fades in over the last one's in this long (s)
TYPE_T = 0.9                    # the prompt types itself in this long (s)
K = 2                           # the scene is drawn at twice the game's resolution...
CROP = 440                      # ...and this wide a part of it (render pixels) round the wisp
WISP_AHEAD = 7.0                # the wisp's distance ahead of the sled (world units)...
WISP_A = 0.5                    # ...its angle round the tube (radians, right of the floor)...
WISP_SWING = 0.03               # ...its swing (share of the way round) and speed (radians a
WISP_W = 1.3                    # second), small, so it stays in view
VIEW_Y, VIEW_H = 720, 860       # the view's top and height on the video (full width)

BG_TOP, BG_BOT = (10, 12, 30), (4, 5, 14)
ORANGE, CYAN, WHITE, GREY = (255, 140, 40), (90, 220, 255), (240, 242, 255), (140, 150, 180)
BUBBLE = (28, 32, 62)

# (wisp version, rotor style or None to keep its own, prompt, what it gave)
STEPS = [
    ("00_original", None, None, "The original wisp: an orange diamond with a pale eye"),
    ("01_gem", None, "I'd like wisps to be a bit bigger, with a more elaborate design.",
     "A spiked gem in a spinning ring"),
    ("02_quadcopter", "ducted", "What about a design like these quadcopter photos? Orange. Try ducted, in rings, first...",
     "A little orange quadcopter, its rotors in rings"),
    ("02_quadcopter", "open", "...and then open.", "The same, with bare rotors"),
    ("03_smears", "open", "The rotors should look much faster: a blurry, trailing, semi-transparent mass, almost flickering.",
     "See-through blurs, trailing smears"),
    ("04_ghost_disc", "open", "Something more like this video. The ghost disc, with a brighter ring at the tips.",
     "A ghost disc with bright tips"),
    ("05_strobe", "open", "Oh no, try 2.", "Strobe: faint copies of the blades, turning slowly"),
    ("06_rolling_shutter", "open", "Let's try 3?", "Rolling shutter: the blades bent into arcs"),
    ("07_flicker", "open", "Return to v2, but add flickering.", "Back to the strobe, each copy flickering"),
    ("07_flicker", "ducted", "Keep the ducted version.", "The rings are back"),
    ("08_blue_light", None, "Replace the eye with a blue light.", "A pulsing blue light"),
    ("09_camera_ball", None, "Hmmm, maybe a shiny black ball (like a security camera)?", "A camera dome"),
    ("10_unsteady", None, "Its flight could be more realistic if it was less steady.",
     "It bobs, drifts, rocks, and leans into its swing"),
    ("11_bigger", None, "Make the wisps slightly bigger, like 10% maybe?", "10% bigger"),
    ("12_blue_lights", None, "The four yellow dots (lights?): make them a vivid blue.", "Blue rotor lights"),
    ("13_contrast", None, "(better contrast)", "Dark rims, bright centres"),
    ("14_halo", None, "Let's try adding a sort of bright halo.", "A glowing, pulsing halo"),
    ("15_steady_halo", None, "No blinking, halo is maxed all the time.", "A steady glow"),
    ("16_brighter_halo", None, "Let's exaggerate the halo even more in brightness.", "Burning white"),
    ("17_no_outline", None, "Get rid of the black outline of the lightbulbs.", "Pure glow"),
    ("18_bluish_halo", None, "Good, but just make the halo kind of slightly blueish.", "Today's wisp"),
]
CLOSING = "%d prompts. One drone. Made with Claude Code." % (len(STEPS) - 1)


def load(name, style):
    """A wisp version from tools/wisp_history/, as a drone module (its relative imports
    resolved in the game's drones package), its rotor style set if it has one."""
    spec = importlib.util.spec_from_file_location("neon_conduit.drones._wisp_" + name,
                                                  os.path.join(HISTORY, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if style:
        mod.ROTOR_STYLE = style
    return mod


class Scene:
    """One wisp version flying in a tube, a little ahead of a sled standing still."""

    def __init__(self, mod):
        drones.TYPES["wisp"] = mod
        self.g = g = Game(None, Silent(), Level("wisp", 999.0, [new_section(length=400, kind="tube")
                                                                for _ in range(3)], []))
        g.state = "play"
        g.cam_z = 20 * SEG - PLAYER_D
        g.prev_z = g.sled_z
        self.w = None
        for _ in range(3):
            self.step()
        self.w = drones.new("wisp", g.sled_z + WISP_AHEAD, random.Random(1), a0=WISP_A, amp=0.0, v=0.0, ph=1.0)
        self.w.update(swing=WISP_SWING, w=WISP_W, a0=WISP_A)
        g.track.objects = [self.w]
        self.surf = pygame.Surface((SCREEN[0] * K, SCREEN[1] * K))
        self.r = Renderer(self.surf, focal=FOCAL * K)

    def step(self):
        """A 60th of a second; the sled kept still and unharmed, the wisp the same way ahead."""
        g = self.g
        g.update(1 / 60, Controls(0, False))
        g.speed, g.time_left, g.invincible = 0, 99, 99
        if self.w:
            self.w["z"] = g.sled_z + WISP_AHEAD

    def view(self):
        """The scene drawn, cut to the part round the wisp's middle line (VIEW_H / W high)."""
        self.r.draw(self.g)
        c = self.r.proj(self.w["z"], WISP_A, 0.0, 1.5, True)
        rect = pygame.Rect(0, 0, CROP, CROP * VIEW_H // W)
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

    def __init__(self):
        sans = pygame.font.match_font("inter") or pygame.font.match_font("dejavusans")
        self.f_prompt = pygame.font.Font(sans, 50)
        self.f_label = pygame.font.Font(sans, 30)
        self.f_end = pygame.font.Font(sans, 38)
        self.f_step = pygame.font.Font(FONT, 34)
        self.f_result = pygame.font.Font(FONT, 44)
        self.title = gradient_text(pygame.font.Font(FONT, 92), "NEON CONDUIT", (255, 230, 120), (255, 70, 160))
        self.sub = pygame.font.Font(FONT, 40).render("The wisp, prompt by prompt", True, CYAN)
        self.back = pygame.Surface((W, H))
        for y in range(H):
            self.back.fill([int(a + (b - a) * y / H) for a, b in zip(BG_TOP, BG_BOT)], (0, y, W, 1))
        self.scr = pygame.Surface((W, H))

    def bubble(self, prompt, t, y=330):
        """The prompt in a chat bubble, typing itself in over TYPE_T."""
        scr = self.scr
        lines = wrap(self.f_prompt, "“" + prompt + "”", W - 200)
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

    def frame(self, view, k, t, last_view):
        """Step k's frame, t seconds into it, its view fading in over last_view."""
        scr = self.scr
        name, style, prompt, result = STEPS[k]
        scr.blit(self.back, (0, 0))
        scr.blit(self.title, ((W - self.title.get_width()) // 2, 60))
        scr.blit(self.sub, ((W - self.sub.get_width()) // 2, 170))
        label = "WHERE IT STARTED" if k == 0 else "STEP %d / %d" % (k, len(STEPS) - 1)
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
            res = self.f_result.render(result, True, CYAN if k < len(STEPS) - 1 else ORANGE)
            if res.get_width() > W - 80:
                res = pygame.transform.smoothscale(res, (W - 80, res.get_height() * (W - 80) // res.get_width()))
            res.set_alpha(int(255 * a))
            scr.blit(res, ((W - res.get_width()) // 2, VIEW_Y + VIEW_H + 44 + int(20 * (1 - a))))
        if k == len(STEPS) - 1 and t > STEP_T:
            end = self.f_end.render(CLOSING, True, WHITE)
            end.set_alpha(int(255 * min(1.0, (t - STEP_T) / 0.6)))
            scr.blit(end, ((W - end.get_width()) // 2, VIEW_Y + VIEW_H + 150))
        # Progress: a dot a step.
        gap = 40
        x0 = (W - gap * (len(STEPS) - 1)) // 2
        for i in range(len(STEPS)):
            col = ORANGE if i == k else (CYAN if i < k else (60, 66, 100))
            pygame.draw.circle(scr, col, (x0 + gap * i, H - 90), 9 if i == k else 6)
        return scr


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-o", "--out", default=OUT, help="the video file to write (default: %(default)s)")
    ap.add_argument("--preview", action="store_true", help="save a sheet of stills next to it instead")
    args = ap.parse_args()
    enc = None
    if not args.preview:
        enc = subprocess.Popen(
            ["gst-launch-1.0", "-q", "-e", "fdsrc", "fd=0", "!",
             "rawvideoparse", "width=%d" % W, "height=%d" % H, "format=rgb", "framerate=%d/1" % FPS, "!",
             "videoconvert", "!", "video/x-raw,format=I420", "!",
             "x264enc", "speed-preset=slow", "bitrate=6000", "key-int-max=60", "!",
             "video/x-h264,profile=high", "!", "mp4mux", "faststart=true", "!",
             "filesink", "location=" + args.out],
            stdin=subprocess.PIPE)
    video, last_view, stills = Video(), None, []
    for k, (name, style, prompt, result) in enumerate(STEPS):
        scene = Scene(load(name, style))
        for _ in range(30):                     # rotors and flight under way
            scene.step()
        secs = INTRO_T if k == 0 else STEP_T + (OUTRO_T if k == len(STEPS) - 1 else 0)
        frames = int(secs * FPS)
        for f in range(frames):
            scene.step()
            scene.step()                        # a 60 Hz game, a 30 fps video
            view = scene.view()
            scr = video.frame(view, k, f / FPS, last_view)
            if enc:
                enc.stdin.write(pygame.image.tobytes(scr, "RGB"))
            elif f == frames - 1:
                stills.append(pygame.transform.smoothscale(scr, (270, 480)))
        last_view = view
        print("step %d: %s" % (k, name), flush=True)
    if enc:
        enc.stdin.close()
        if enc.wait():
            sys.exit("encoding failed")
        print("wrote", args.out)
    else:
        sheet = pygame.Surface((6 * 270, (len(stills) + 5) // 6 * 480))
        for i, s in enumerate(stills):
            sheet.blit(s, (i % 6 * 270, i // 6 * 480))
        path = os.path.splitext(args.out)[0] + "_preview.png"
        pygame.image.save(sheet, path)
        print("wrote", path)


if __name__ == "__main__":
    main()
