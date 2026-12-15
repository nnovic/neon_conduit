#!/usr/bin/env python3
"""Render a short vertical promo video (1080x1920, 30 fps) for social networks.

Footage comes straight from the game: its title screen, then the engine driven by
its auto-pilot; captions and cuts are added on top, and the game's now-playing panel as
the race starts, naming the music.
The soundtrack is "Beatdown" by Deceased Superior Technician (CC BY 3.0, see CREDITS.md;
the file is in the git-ignored neon_conduit/music/): a stretch as long as the video, faded
out at the end; no sound effects. Encoding uses GStreamer (gst-launch-1.0 with x264enc,
avenc_aac and mp4mux): the music is cut first (every scene is a whole number of beats, so the
video's length is known), then encoded alongside the frames.

    python3 promo/make_ad.py [-o promo/neon_conduit_ad.mp4] [--preview DIR] [--only SCENE ...]
                             [--music FILE] [--music-from SECS]
"""
import argparse
import math                       # noqa: F401  (the commented-out call to action uses it)
import os
import random
import array
import subprocess
import sys
import tempfile
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from neon_conduit import config                                    # noqa: E402
config.DEVELOPER_MODE = False      # the ad shows the game as players get it, whatever config.py says

import pygame                                                      # noqa: E402
from neon_conduit import Track                                     # noqa: E402
from neon_conduit.app import App                                   # noqa: E402
from neon_conduit.config import BOOST_MULT, PLAYER_D, SEG             # noqa: E402
from neon_conduit.game import Controls, run_time                   # noqa: E402
from neon_conduit.geometry import wrap                             # noqa: E402
from neon_conduit.nowplaying import read_tags                      # noqa: E402
from neon_conduit.speedo import H as SPEEDO_H, W as SPEEDO_W       # noqa: E402
from neon_conduit.title import TitleFlag                           # noqa: E402

VW, VH, FPS = 1080, 1920, 30
STEPS = 2                         # physics steps (at 60 Hz) per video frame
SEED = 3
LEVEL = 9                         # ride at a later gate's speed and drone count
BPM = 120                         # the cuts keep to a beat, though the video is silent
BEAT = 60.0 / BPM
# Beats per scene, in order.
SCENES = (("intro", 5), ("hook", 6), ("tunnels", 8), ("outdoors", 6), ("sky", 6), ("door", 5),
          ("drones", 6), ("gate", 7), ("end_card", 8))

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-BoldOblique.ttf"
PINK = (255, 60, 170)
CYAN = (70, 230, 255)
GREEN = (110, 255, 150)
WHITE = (255, 255, 255)
PORTRAIT = {"size": (VW, VH), "focal": 760.0, "horizon": 0.5}   # same engine, taller screen
# The drones scene: where the race it is taken from starts (segment), and how long a race
# the busiest shooting is looked for in (seconds)
DRONE_START = 150
DRONE_SEARCH = 40.0
GUNNER_NEAR = 15                 # the gunner aims at drones from this far in front of the sled...
GUNNER_REACH = 450               # ...to this far (units)
MUSIC = os.path.join(os.path.dirname(HERE), "neon_conduit", "music", "DST-Beatdown.mp3")
MUSIC_FROM = 0.0                  # seconds into the song the video's music starts
MUSIC_FADE_IN = 0.05              # seconds the music takes to come in (no click)...
MUSIC_FADE_OUT = 1.5              # ...and to fade out at the video's end
MUSIC_CREDIT = ('Music: "Beatdown" by Deceased Superior Technician',   # on the end card, as the
                'nosoapradio.us  \u2022  CC BY 3.0')                      # music's licence asks
PANEL_SCALE = 1.9                 # the now-playing panel, blown up like the speedometer...
PANEL_Y = VH - 330                # ...its middle this far down, over the speedometer


# ------------------------------------------------------------------ world
def world(drones=False):
    """A fresh, fully generated track (each clip gets its own, untouched by the others).
    Drones are cleared unless asked for: a crash would kill the shot."""
    tr = Track(random.Random(SEED))
    tr.ensure(6000, LEVEL)
    if not drones:
        tr.objects = [o for o in tr.objects if o["kind"] != "drone"]
    return tr


def runs_of(tr, want, lo=1, hi=6000):
    """(start, end) segment ranges where want(tr, i) holds all along."""
    out, start = [], None
    for i in range(lo, hi):
        if want(tr, i) and start is None:
            start = i
        elif not want(tr, i) and start is not None:
            out.append((start, i))
            start = None
    return out


def indoor(tr, i):
    return not tr.outdoor(i)


def ground(tr, i):
    return tr.open[i]


def air(tr, i):
    return tr.air[i]


def place(g, tr, seg, speed_mult=1.0):
    """Drop the sled onto track tr with its nose at segment seg, already at speed."""
    g.reset()
    g.state = "play"
    g.track = tr
    g.level = LEVEL
    g.cam_z = seg * SEG - PLAYER_D
    g.theta = g.roll = tr.line(seg)
    g.flat = 1.0 if tr.open[seg] else 0.0
    g.speed = g.max_speed * speed_mult
    g.time_left = 99.0


def gunner(g):
    """The autopilot, but while shooting it steers for the nearest drone in front (within
    GUNNER_REACH) instead of the racing line: the game's own autopilot never aims, so it
    downs only what happens to be in its way, and a few seconds of film would show little."""
    pz = g.sled_z
    ahead = [o for o in g.track.objects if o["kind"] == "drone" and o.get("phase") != "wait"   # (not out yet)
             and pz + GUNNER_NEAR < o["z"] < pz + GUNNER_REACH]
    if not ahead:
        return g.autopilot()
    o = min(ahead, key=lambda o: o["z"])
    return Controls(max(-1, min(1, wrap(o["a"] - g.theta) * 2 - g.omega)), True)


def step(g, shoot=False):
    for _ in range(STEPS):
        if not shoot:
            g.cooldown = 1e9
            g.beams = []
        g.update(1.0 / (FPS * STEPS), gunner(g) if shoot else g.autopilot())


# ------------------------------------------------------------------ text
class Text:
    def __init__(self):
        self.fonts = {}

    def font(self, size):
        if size not in self.fonts:
            self.fonts[size] = pygame.font.Font(FONT, size)
        return self.fonts[size]

    def neon(self, s, size, col, glow=None):
        """Text with a soft coloured glow, as one surface."""
        f = self.font(size)
        core = f.render(s, True, WHITE if glow is None else col)
        glow = glow or col
        pad = size // 2
        w, h = core.get_width() + 2 * pad, core.get_height() + 2 * pad
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        halo = pygame.Surface((w, h), pygame.SRCALPHA)
        halo.blit(f.render(s, True, glow), (pad, pad))
        for k in (6, 12):
            b = pygame.transform.smoothscale(pygame.transform.smoothscale(halo, (w // k, h // k)), (w, h))
            surf.blit(b, (0, 0))
            surf.blit(b, (0, 0))
        shadow = f.render(s, True, (0, 0, 0))
        shadow.set_alpha(160)
        surf.blit(shadow, (pad + 5, pad + 7))
        surf.blit(core, (pad, pad))
        return surf


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def blit_pop(scr, surf, centre, age, life, pop=0.18):
    """Blit surf centred, popping in (scale + fade) and fading out at the end of its life."""
    if age < 0 or age > life:
        return
    k = 1.0 + 0.35 * (1 - ease_out(age / pop))
    a = min(1.0, age / 0.08, (life - age) / 0.12)
    s = surf
    if abs(k - 1.0) > 0.01:
        s = pygame.transform.smoothscale(surf, (int(surf.get_width() * k), int(surf.get_height() * k)))
    s.set_alpha(int(255 * a))
    scr.blit(s, s.get_rect(center=centre))
    surf.set_alpha(255)


# ------------------------------------------------------------------ clips
class Ad:
    def __init__(self, out_pipe, preview):
        pygame.init()
        app = App(SEED, **PORTRAIT)
        self.app = app
        self.g = app.game
        self.renderer = app.renderer            # world only: the ad draws its own overlays
        self.scr = app.screen
        self.speedo_surf = pygame.Surface((SPEEDO_W + 16, SPEEDO_H + 16), pygame.SRCALPHA)
        self.txt = Text()
        self.pipe = out_pipe
        self.preview = preview
        self.frame = 0
        self.flash = 0
        self.tags = None                # the music's tags, for the now-playing panel...
        self.panel_from = None          # ...shown from this video time on (the race's start)
        self.panel_surf = pygame.Surface((SPEEDO_W, SPEEDO_H), pygame.SRCALPHA)

    def emit(self):
        if self.flash > 0:
            veil = pygame.Surface((VW, VH))
            veil.fill(WHITE)
            veil.set_alpha(int(150 * self.flash / 3))
            self.scr.blit(veil, (0, 0))
            self.flash -= 1
        if self.pipe:
            self.pipe.write(pygame.image.tobytes(self.scr, "RGB"))
        if self.preview and self.frame % 15 == 7:
            pygame.image.save(self.scr, os.path.join(self.preview, "f%04d.png" % self.frame))
        self.frame += 1

    def cut(self):
        self.flash = 3

    def vignette(self):
        """Darken the top and bottom bands a little so captions read over anything."""
        if not hasattr(self, "_vig"):
            v = pygame.Surface((VW, VH), pygame.SRCALPHA)
            for y in range(VH):
                d = min(y / (VH * 0.32), (VH - y) / (VH * 0.2), 1.0)
                pygame.draw.line(v, (0, 0, 10, int(150 * (1 - d) ** 1.5)), (0, y), (VW, y))
            self._vig = v
        self.scr.blit(self._vig, (0, 0))

    def speedo(self, centre, scale):
        """The game's own speedometer, blown up to read on a phone."""
        s = self.speedo_surf
        s.fill((0, 0, 0, 0))
        self.app.hud.speedo.draw(s, (8, 8), self.g)
        big = pygame.transform.smoothscale(s, (int(s.get_width() * scale), int(s.get_height() * scale)))
        self.scr.blit(big, big.get_rect(center=centre))

    def now_playing(self):
        """The game's now-playing panel naming the music, blown up for the tall screen: it
        comes in as the race starts, stays a while and goes, as in the game."""
        if self.tags is None or self.panel_from is None:
            return
        age = self.frame / FPS - self.panel_from
        hud = self.app.hud.now_playing
        k = hud.shown(self.tags, age)
        if k <= 0:
            return
        s = self.panel_surf
        s.fill((0, 0, 0, 0))
        hud.draw(s, (0, 0), self.tags, age, 1.0)
        big = pygame.transform.smoothscale(s, (int(s.get_width() * PANEL_SCALE), int(s.get_height() * PANEL_SCALE)))
        big.set_alpha(int(255 * k))
        self.scr.blit(big, big.get_rect(center=(VW // 2, PANEL_Y + int(60 * (1 - ease_out(k))))))

    def ride(self, secs, captions=(), shoot=False, overlay=None, clock=False, speedo=True):
        """Play the game for secs; captions are (surface, start, life, y) in clip time."""
        n = int(round(secs * FPS))
        for f in range(n):
            t = f / FPS
            step(self.g, shoot)
            self.g.time_left = max(self.g.time_left, 0.5) if clock else 99.0
            self.renderer.draw(self.g)
            self.vignette()
            if speedo:
                self.speedo((VW // 2, VH - 110), 1.9)
            for surf, start, life, y in captions:
                blit_pop(self.scr, surf, (VW // 2, y), t - start, life)
            if overlay:
                overlay(t)
            self.now_playing()
            self.emit()

    # -------------------------------------------------------------- scenes
    def intro(self, beats):
        """The game's title screen: the waving flag, the wireframe tunnel turning in front
        of it. (How it turns into the race stays a surprise for the game itself.)"""
        app, scr, t = self.app, self.scr, self.txt
        flag = TitleFlag(scr)
        flag.f = 1400.0                         # zoomed in, so the flag fills the tall screen too
        logo1, logo2 = t.neon("NEON", 230, PINK), t.neon("CONDUIT", 170, CYAN)
        enter = t.neon("PRESS ENTER", 80, WHITE, glow=PINK)
        for f in range(int(round(beats * BEAT * FPS))):
            tc = f / FPS
            flag.draw(tc)
            app.hud.title_band()
            app.title_tunnel.draw(tc)
            blit_pop(scr, logo1, (VW // 2, 330), tc - 0.1, 99)
            blit_pop(scr, logo2, (VW // 2, 520), tc - 0.3, 99)
            if tc > 0.9 and int(tc * 2.5) % 2 == 0:
                scr.blit(enter, enter.get_rect(center=(VW // 2, VH - 300)))
            self.emit()

    def hook(self, beats):
        """Off the start line, on boost."""
        g = self.g
        g.reset()
        g.state = "play"
        g.level = LEVEL
        g.track.tube_styles[g.track.stretch[0]] = "checker"    # the title flag's own weave
        g.time_left = 99.0
        g.boost = 99.0
        self.panel_from = self.frame / FPS          # the race starts: the music's panel comes
        t = self.txt
        caps = [(t.neon("GAIN", 150, PINK), 0.0, 3.0, 400),
                (t.neon("SPEED", 230, PINK), 0.5, 2.5, 580)]
        self.cut()
        self.ride(beats * BEAT, caps, speedo=False, overlay=lambda _: self.speedo((VW // 2, VH - 150), 2.3))
        g.boost = 0.0

    def tunnels(self, beats):
        cap = self.txt.neon("HYPNOTIC", 150, CYAN)
        cap2 = self.txt.neon("TUNNELS", 150, CYAN)
        tr = world()
        stretches = [r for r in runs_of(tr, indoor, 40) if r[1] - r[0] > 60]
        styles = ("bloom", "tunnel", "chevron", "whirl")
        each = beats / len(styles)
        for k, style in enumerate(styles):
            tr = world()
            a, _ = stretches[k + 1]
            tr.tube_styles[tr.stretch[a]] = style
            place(self.g, tr, a + 6)
            self.cut()
            off = k * each * BEAT
            self.ride(each * BEAT, [(cap, -off, beats * BEAT, 380), (cap2, -off, beats * BEAT, 540)])

    def outdoors(self, beats):
        """Out of the tube on to a wide road, a city panorama all round."""
        tr = world()
        runs = runs_of(tr, ground, 40)
        city = [r for r in runs if tr.outdoor_theme(r[0]) == "metropolis"]
        a, b = max(city or runs, key=lambda r: max(tr.width[r[0]:r[1]]))
        place(self.g, tr, a - 22)
        self.cut()
        t = self.txt
        self.ride(beats * BEAT, [(t.neon("BREAK OUT", 140, GREEN), 0.4, 2.6, 380),
                                 (t.neon("INTO THE OPEN", 120, GREEN), 0.4, 2.6, 530)])

    def sky(self, beats):
        """Into a see-through tube high above a planet."""
        tr = world()
        a, b = max(runs_of(tr, air, 40), key=lambda r: r[1] - r[0])
        place(self.g, tr, a - 12)
        self.cut()
        t = self.txt
        violet = (190, 120, 255)
        self.ride(beats * BEAT, [(t.neon("RIDE", 150, violet), 0.3, 2.7, 380),
                                 (t.neon("THE SKY", 150, violet), 0.3, 2.7, 540)])

    def door(self, beats):
        tr = world()
        doors = [i for i in range(80, 6000) if tr.is_door(i) and all(tr.open[i - 70:i])]
        d = doors[1] if len(doors) > 1 else doors[0]
        tr.tube_styles[tr.stretch[d]] = "whirl"
        place(self.g, tr, d - 50)
        self.cut()
        t = self.txt
        self.ride(beats * BEAT, [(t.neon("THEN DIVE", 140, PINK), 0.0, 2.5, 380),
                                 (t.neon("BACK IN", 140, PINK), 0.0, 2.5, 530)])

    def drones(self, beats):
        """The busiest few seconds of shooting: the race is run once with the gunner for
        DRONE_SEARCH seconds from DRONE_START, the window with most kills is kept, and the race
        is run again up to there off camera (the same race: it is all seeded) before the cut."""
        frames = int(beats * BEAT * FPS)
        place(self.g, world(drones=True), DRONE_START)
        for _ in range(3):                      # the very first frames drawn set the renderer up,
            step(self.g)                        # and a race run then would not run the same again
            self.renderer.draw(self.g)
        state = random.getstate()               # stingers pick their side with it: same both runs
        place(self.g, world(drones=True), DRONE_START)
        downs = []
        for f in range(int(DRONE_SEARCH * FPS)):
            d0 = self.g.drones_down
            step(self.g, shoot=True)
            self.renderer.draw(self.g)          # beams hit what is drawn (Renderer.beam_target)
            downs += [f] * (self.g.drones_down - d0)
        pre = max(range(len(downs) and int(DRONE_SEARCH * FPS) - frames),
                  key=lambda s: sum(s <= f < s + frames for f in downs), default=0)
        tr = world(drones=True)
        tr.tube_styles[tr.stretch[DRONE_START]] = "chevron"
        place(self.g, tr, DRONE_START)
        random.setstate(state)
        for _ in range(pre):
            step(self.g, shoot=True)
            self.renderer.draw(self.g)
        self.cut()
        d0 = self.g.drones_down
        t = self.txt
        orange = (255, 150, 40)
        self.ride(beats * BEAT, [(t.neon("BLAST", 160, orange), 0.0, 3.0, 380),
                                 (t.neon("THE DRONES", 130, orange), 0.0, 3.0, 540)], shoot=True)
        print("drones clip: %d kills (%d expected, %.1f s into the race)"
              % (self.g.drones_down - d0, sum(pre <= f < pre + frames for f in downs), pre / FPS))

    def gate(self, beats):
        tr = world()
        gates = [tr.gate_seg(k) for k in range(1, 20)                   # on the track built
                 if tr.gate_seg(k) < len(tr.curv) - 100 and not tr.outdoor(tr.gate_seg(k))]
        gz = gates[1]
        tr.tube_styles[tr.stretch[gz]] = "pulse"
        place(self.g, tr, gz - 44)
        self.g.time_left = 3.9
        lvl0 = self.g.level
        self.cut()
        t = self.txt
        passed = {}

        def clock(tc):
            g = self.g
            if g.level > lvl0 and "t" not in passed:
                passed["t"] = tc
            low = "t" not in passed
            col = (255, 70, 60) if low and int(tc * 6) % 2 else WHITE
            s = t.neon("%04.1f" % g.time_left, 170, col, glow=(255, 70, 60) if low else GREEN)
            self.scr.blit(s, s.get_rect(center=(VW // 2, 760)))
            if not low:
                bonus = run_time(g.level)                        # what the gate gave (Game._gate_clock)
                blit_pop(self.scr, t.neon("+%.1f s" % bonus, 130, GREEN), (VW // 2, 930), tc - passed["t"], 9.0)

        self.ride(beats * BEAT, [(t.neon("BEAT THE", 140, WHITE, glow=PINK), 0.0, 3.5, 380),
                                 (t.neon("CLOCK", 170, WHITE, glow=PINK), 0.0, 3.5, 540)],
                  overlay=clock, clock=True)

    def end_card(self, beats):
        t = self.txt
        logo1 = t.neon("NEON", 230, PINK)
        logo2 = t.neon("CONDUIT", 170, CYAN)
        tag = t.neon("How fast can you go?", 70, WHITE, glow=CYAN)
        credit = [t.font(34).render(line, True, (200, 205, 230)) for line in MUSIC_CREDIT]
        # cta = t.neon("PLAY NOW", 96, WHITE, glow=PINK)       # call to action: back once there's somewhere to play
        n = int(beats * BEAT * FPS)
        dim = pygame.Surface((VW, VH))
        dim.fill((4, 4, 16))
        self.cut()
        for f in range(n):
            tc = f / FPS
            step(self.g)
            self.g.time_left = 99.0
            self.renderer.draw(self.g)
            dim.set_alpha(int(200 * ease_out(tc / 0.6)))
            self.scr.blit(dim, (0, 0))
            blit_pop(self.scr, logo1, (VW // 2, 720), tc - 0.15, 99)
            blit_pop(self.scr, logo2, (VW // 2, 900), tc - 0.35, 99)
            blit_pop(self.scr, tag, (VW // 2, 1060), tc - 0.8, 99)
            for k, line in enumerate(credit):
                blit_pop(self.scr, line, (VW // 2, VH - 150 + 48 * k), tc - 1.2, 99)
            # if tc > 1.4:
            #     pulse = 1.0 + 0.05 * math.sin((tc - 1.4) * math.pi * 2 / BEAT)
            #     w, h = int(560 * pulse), int(150 * pulse)
            #     box = pygame.Rect(0, 0, w, h)
            #     box.center = (VW // 2, 1400)
            #     pygame.draw.rect(self.scr, PINK, box, 6, border_radius=h // 2)
            #     blit_pop(self.scr, cta, box.center, tc - 1.4, 99)
            if tc > n / FPS - 0.5:                         # fade to black
                veil = pygame.Surface((VW, VH))
                veil.set_alpha(int(255 * (tc - (n / FPS - 0.5)) / 0.5))
                self.scr.blit(veil, (0, 0))
            self.emit()

    def run(self, only=None):
        for name, beats in SCENES:
            if only and name not in only:
                continue
            getattr(self, name)(beats)
        return self.frame / FPS


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", default=os.path.join(HERE, "neon_conduit_ad.mp4"))
    ap.add_argument("--preview", help="also save every 15th frame as PNG into this folder")
    ap.add_argument("--only", nargs="+", choices=[n for n, _ in SCENES],
                    help="render only these scenes (a draft)")
    ap.add_argument("--music", default=MUSIC, help="the soundtrack (default: Beatdown)")
    ap.add_argument("--music-from", type=float, default=MUSIC_FROM,
                    help="seconds into the song the video's music starts")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
    if not os.path.exists(args.music):
        sys.exit("no music: %s (it lives in the git-ignored neon_conduit/music/)" % args.music)
    tmp = tempfile.mkdtemp(prefix="neon_ad_")
    song, cut = os.path.join(tmp, "song.wav"), os.path.join(tmp, "music.wav")
    # The music first: decoded, cut to the video's length, faded
    secs = sum(beats for name, beats in SCENES if not args.only or name in args.only) * BEAT
    if subprocess.call(["gst-launch-1.0", "-q", "filesrc", "location=" + args.music, "!", "decodebin", "!",
                        "audioconvert", "!", "audioresample", "!",
                        "audio/x-raw,format=S16LE,rate=44100,channels=2", "!", "wavenc", "!",
                        "filesink", "location=" + song]):
        sys.exit("decoding the music failed")
    music_cut(song, cut, args.music_from, secs)

    enc = subprocess.Popen(
        ["gst-launch-1.0", "-q", "-e",
         "mp4mux", "name=mux", "faststart=true", "!", "filesink", "location=" + out,
         "fdsrc", "fd=0", "!",
         "rawvideoparse", "width=%d" % VW, "height=%d" % VH, "format=rgb", "framerate=%d/1" % FPS, "!",
         "videoconvert", "!", "video/x-raw,format=I420", "!",
         "x264enc", "speed-preset=slow", "bitrate=9000", "key-int-max=60", "!",
         "video/x-h264,profile=high", "!", "queue", "!", "mux.",
         "filesrc", "location=" + cut, "!", "wavparse", "!", "audioconvert", "!",
         "avenc_aac", "bitrate=192000", "!", "aacparse", "!", "queue", "!", "mux."],
        stdin=subprocess.PIPE)
    random.seed(0)                 # the sled's flame flicker uses the global generator
    ad = Ad(enc.stdin, args.preview)
    ad.tags = read_tags(args.music)
    shown = ad.run(args.only)
    enc.stdin.close()
    if enc.wait():
        sys.exit("encoding failed")
    for f in (song, cut):
        os.remove(f)
    os.rmdir(tmp)
    print("wrote %s (%.1f s of video, %.1f s of music from %.1f s)" % (out, shown, secs, args.music_from))


def music_cut(src, dst, start, secs):
    """WAV src cut to secs seconds from start, faded in and out, written to dst."""
    with wave.open(src) as w:
        rate, ch = w.getframerate(), w.getnchannels()
        w.setpos(min(w.getnframes(), int(start * rate)))
        data = array.array("h", w.readframes(int(secs * rate)))
    frames = len(data) // ch
    fin, fout = int(MUSIC_FADE_IN * rate), int(MUSIC_FADE_OUT * rate)
    for f in list(range(min(fin, frames))) + list(range(max(0, frames - fout), frames)):
        k = min(1.0, f / max(1, fin), (frames - f) / max(1, fout))
        for c in range(ch):
            data[f * ch + c] = int(data[f * ch + c] * k)
    with wave.open(dst, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())


if __name__ == "__main__":
    main()
