#!/usr/bin/env python3
"""Make the 40-second promo video of the tuning tools and editors, for social networks.

    python3 promo/make_tools_video.py [-o promo/neon_conduit_tuning_tools.mp4] [--only SCENE ...]

Each tool really runs, headless, driven by a script: a drawn mouse pointer drags its
sliders and clicks its buttons, keys are pressed and held. Every frame is put on a
1920x1080 canvas (30 fps) above a caption band: the tool's name, what it is for, and what
is being done with it, changing as the scene goes on. Encoding uses GStreamer (gst-launch-1.0
with x264enc and mp4mux), as make_ad.py does. The scenes, in order:

    title card                       2.5 s
    aim tool, auto aim               8 s    tunnel bent, lock width widened, drones downed
    aim tool, free shot              8 s    aim raised and lowered, max angle up dragged
    level editor                     8 s    the map, view dragged along the ruler, preview flying
    engine sound tool                5.5 s  speed pushed up, top-speed pitch changed
    sound mix tool                   5.5 s  race demo, two volumes moved
    end card                         2.5 s

Each scene is recorded in its own process (each tool sets pygame up for itself), which
hands its frames, one scene after the other, to a single encoder. The video is silent.
Nothing is saved: the sliders move only in the recording, not in config.py, and the example level is left as it was. The
sound mix plays the title music, so no title from the race music (neon_conduit/music/,
not licensed for distribution) shows on screen.
"""
import argparse
import os
import subprocess
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
os.chdir(REPO)

import pygame  # noqa: E402

FPS = 30                    # frames a second, of the video and of the tools as recorded
W, H = 1920, 1080           # the video's size, in pixels
BAND = 200                  # pixels of caption band at the bottom
CAPTION_IN = 6              # frames over which a new caption of what is done fades in
FADE = 8                    # frames of fade from and to black, at each scene's ends
CARD_FRAMES = 75            # frames of the title and end cards (2.5 s)
CARD_PUSH = 0.06            # the cards' background zooms in by this share over a card
CARD_SEGMENT = 173          # the example level's segment the cards' background is seen from
FONT = os.path.join(REPO, "neon_conduit", "assets", "RussoOne-Regular.ttf")
BITRATE = 9000              # kbit/s of the H.264 video
PINK, CYAN, WHITE, BG = (255, 60, 170), (90, 220, 255), (235, 240, 255), (8, 9, 20)
SCENES = ("title", "aim_auto", "aim_free", "level", "engine", "mix", "end")


class FakeClock:
    """A clock that never waits: every frame lasts 1 / FPS of a second, however long it
    took to draw, so the tools move in the video as they would live."""

    def tick(self, *a):
        return 1000.0 / FPS

    def get_fps(self):
        return FPS


HELD = set()                # the keys held down, as the script says


class Keys:
    """pygame.key.get_pressed() as the script holds the keys."""

    def __getitem__(self, k):
        return 1 if k in HELD else 0


class Recorder:
    """Takes over pygame.display.flip: at each frame, does the script's moves for it, then
    puts the tool's window on the canvas (scaled to fit above the caption band), draws the
    pointer, the caption and the fades, and writes the frame (raw RGB) to sink. After
    `frames` frames it ends the tool (SystemExit)."""

    def __init__(self, sink, frames, title, about):
        self.frames, self.title, self.about = frames, title, about
        self.action, self.action_at = "", 0     # what is being done, and since which frame
        self.n = 0
        self.jobs = {}              # frame -> the script's moves to make then
        self.mouse = None           # the pointer, in the tool's window coordinates
        self.sink = sink
        self.canvas = pygame.Surface((W, H))
        self.fonts = None

    # ---------------------------------------------------------------- the script
    def at(self, frame, fn):
        self.jobs.setdefault(frame, []).append(fn)

    def say(self, frame, text):
        """From that frame on, the caption of what is being done is text."""
        def go():
            self.action, self.action_at = text, self.n
        self.at(frame, go)

    def key(self, frame, k):
        """Press (and let go of) key k at that frame."""
        self.at(frame, lambda: pygame.event.post(
            pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="")))

    def hold(self, start, end, k):
        """Hold key k down from frame start to frame end."""
        self.at(start, lambda: HELD.add(k))
        self.at(end, lambda: HELD.discard(k))

    def move(self, start, frames, to, drag=False):
        """Glide the pointer to `to` (a point, or a function giving one when the move starts)
        over `frames` frames, easing in and out; with drag, the button is pressed at the
        start and let go at the end."""
        def begin():
            dest = to() if callable(to) else to
            src = self.mouse or (dest[0] - 200, dest[1] + 150)
            if drag:
                pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=src, button=1))
            for k in range(1, frames + 1):
                t = k / frames
                t = t * t * (3 - 2 * t)
                p = (int(src[0] + (dest[0] - src[0]) * t), int(src[1] + (dest[1] - src[1]) * t))
                self.at(self.n + k, lambda p=p: self._motion(p, drag))
            if drag:
                self.at(self.n + frames + 1, lambda: pygame.event.post(
                    pygame.event.Event(pygame.MOUSEBUTTONUP, pos=dest, button=1)))
            self.mouse = src
        self.at(start, begin)

    def click(self, frame, to):
        def go():
            p = to() if callable(to) else to
            self.mouse = p
            for t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                pygame.event.post(pygame.event.Event(t, pos=p, button=1))
        self.at(frame, go)

    def _motion(self, p, drag):
        self.mouse = p
        pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=p, rel=(0, 0),
                                             buttons=(1, 0, 0) if drag else (0, 0, 0)))

    # ---------------------------------------------------------------- frames
    def flip(self):
        for fn in self.jobs.pop(self.n, []):
            fn()
        self.compose(pygame.display.get_surface())
        self.n += 1
        if self.n >= self.frames:
            self.close()
            raise SystemExit

    def compose(self, src):
        if self.fonts is None:
            self.fonts = (pygame.font.Font(FONT, 44), pygame.font.Font(None, 38),
                          pygame.font.Font(None, 40))
        c = self.canvas
        c.fill(BG)
        area_h = H - BAND
        k = min(W / src.get_width(), area_h / src.get_height())
        size = (int(src.get_width() * k), int(src.get_height() * k))
        x0, y0 = (W - size[0]) // 2, (area_h - size[1]) // 2
        c.blit(pygame.transform.smoothscale(src, size), (x0, y0))
        if self.mouse:                                      # the pointer: a white arrow
            mx, my = x0 + self.mouse[0] * k, y0 + self.mouse[1] * k
            arrow = [(0, 0), (0, 30), (8, 23), (14, 36), (19, 34), (13, 21), (23, 21)]
            pts = [(mx + ax, my + ay) for ax, ay in arrow]
            pygame.draw.polygon(c, WHITE, pts)
            pygame.draw.polygon(c, (0, 0, 0), pts, 2)
        pygame.draw.rect(c, (14, 15, 32), (0, H - BAND, W, BAND))
        pygame.draw.line(c, PINK, (0, H - BAND), (W, H - BAND), 3)
        c.blit(self.fonts[0].render(self.title, True, PINK), (60, H - BAND + 16))
        c.blit(self.fonts[1].render(self.about, True, WHITE), (62, H - BAND + 82))
        if self.action:                                     # what is being done: fades in
            img = self.fonts[2].render("> " + self.action, True, CYAN)
            img.set_alpha(int(255 * min(1.0, (self.n - self.action_at + 1) / CAPTION_IN)))
            c.blit(img, (62, H - BAND + 136))
        self.write(c)

    def write(self, c):
        """Fade the frame from or to black near the scene's ends, and send it on."""
        fade = min(self.n, self.frames - 1 - self.n)
        if fade < FADE:
            veil = pygame.Surface((W, H))
            veil.set_alpha(int(255 * (1 - fade / FADE)))
            c.blit(veil, (0, 0))
        self.sink.write(pygame.image.tobytes(c, "RGB"))

    def close(self):
        if self.sink:
            self.sink.close()
            self.sink = None


def take_over(rec):
    """Hand the clock, the keyboard and the screen's flip over to the recording."""
    pygame.time.Clock = FakeClock
    pygame.key.get_pressed = lambda: Keys()
    pygame.display.flip = rec.flip


def run(fn, rec):
    try:
        fn()
    except SystemExit:
        pass
    finally:
        rec.close()


def capture_panel():
    """Make tuner.Panel note itself down when made, so the script can find its sliders."""
    import tuner
    ref = {}

    class Noted(tuner.Panel):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            ref["p"] = self
    tuner.Panel = Noted
    return ref


def _row(ref, label):
    p = ref["p"]
    return p, next(i for i, s in enumerate(p.settings) if s.label == label)


def knob(ref, label, value=None):
    """Where the slider's knob is (or where `value` would put it), when the move starts."""
    def at():
        p, i = _row(ref, label)
        return p.x_of(i, p.settings[i].value if value is None else value), p.y_of(i)
    return at


def choice(ref, label, k):
    """The middle of a switch's choice k."""
    def at():
        p, i = _row(ref, label)
        return p._boxes(p.settings[i], *p._track(i))[k].center
    return at


# -------------------------------------------------------------------- scenes
def aim_auto(sink):
    import aim_tuner
    ref = capture_panel()
    rec = Recorder(sink, 240, "AUTO-AIM TEST BENCH",
                   "A test bench for the guns: the sled stands still before a ring of drones, "
                   "every gun setting on a slider")
    take_over(rec)
    rec.say(0, "Auto-fire on: the guns lock on to the drones ahead and shoot them down")
    rec.key(2, pygame.K_f)
    rec.say(30, "Bend the tunnel: the top and side views show the lock zone against the walls")
    rec.move(30, 16, knob(ref, "tube bend"))
    rec.move(48, 60, knob(ref, "tube bend", 0.3), drag=True)
    rec.say(120, "Widen the lock zone: drones further off the line of fire become targets")
    rec.move(120, 14, choice(ref, "page", 2))
    rec.click(136, choice(ref, "page", 2))                  # the auto aim page
    rec.move(140, 12, knob(ref, "lock width"))
    rec.move(154, 34, knob(ref, "lock width", 9.0), drag=True)
    rec.key(165, pygame.K_RETURN)                           # the ring of drones back
    rec.say(195, "Slide round the tube: the lock-on follows the sled")
    rec.hold(198, 236, pygame.K_RIGHT)
    run(aim_tuner.main, rec)


def aim_free(sink):
    import aim_tuner
    ref = capture_panel()
    rec = Recorder(sink, 240, "FREE SHOT",
                   "Without auto-aim the player aims by hand: see where the shots go, "
                   "tune how far they can be aimed")
    take_over(rec)
    rec.say(0, "Switch to free shot: each gun's path is drawn, in 3D and in the views")
    rec.move(2, 14, choice(ref, "page", 1))
    rec.click(18, choice(ref, "page", 1))                   # the free shot page
    rec.key(20, pygame.K_f)
    rec.say(40, "Aim up and down: green crosshairs mark the drones a volley would hit")
    rec.hold(42, 80, pygame.K_DOWN)                         # shots raised...
    rec.hold(90, 125, pygame.K_UP)                          # ...and lowered
    rec.key(128, pygame.K_RETURN)
    rec.say(140, "Set the furthest angle up: the shots can climb steeper")
    rec.move(140, 12, knob(ref, "max angle up"))
    rec.hold(152, 238, pygame.K_DOWN)
    rec.move(154, 46, knob(ref, "max angle up", 16.0), drag=True)
    rec.key(210, pygame.K_RETURN)
    run(aim_tuner.main, rec)


def level(sink):
    from neon_conduit import level_editor as le
    rec = Recorder(sink, 240, "LEVEL EDITOR",
                   "Hand-made courses: tube, ground and air sections with bends and slopes, "
                   "drones, boost pads and gates")
    take_over(rec)
    ed = le.LevelEditor(os.path.join("levels", "example.json"))
    r = le.RULER
    rec.say(0, "The map: each section's bend and slope, and the tube unrolled with what is on it")
    rec.say(50, "Drag along the ruler: the live 3D preview shows the course from there")
    rec.move(40, 14, (r.x + 30, r.centery))
    rec.move(56, 70, (r.x + 520, r.centery), drag=True)    # the view along the ruler
    rec.say(140, "Space flies the preview through the course")
    rec.move(135, 14, (le.PREVIEW.centerx + 120, le.PREVIEW.bottom - 60))
    rec.key(150, pygame.K_SPACE)
    run(ed.run, rec)


def engine(sink):
    import engine_sound
    ref = capture_panel()
    rec = Recorder(sink, 165, "ENGINE SOUND",
                   "The engine's hum is synthesized, not recorded: shape its pitch and tone by ear")
    take_over(rec)
    rec.say(0, "Push the speed: pitch and volume rise as they do in a race")
    rec.move(2, 12, knob(ref, "speed"))
    rec.move(16, 54, knob(ref, "speed", 520.0), drag=True)
    rec.say(85, "Change the pitch at top speed, and hear it at once")
    rec.move(85, 12, knob(ref, "pitch top speed"))
    rec.move(99, 40, knob(ref, "pitch top speed", 380.0), drag=True)
    run(engine_sound.main, rec)


def mix(sink):
    import sound_mix
    from neon_conduit import audio
    ref = capture_panel()
    rec = Recorder(sink, 165, "SOUND MIX",
                   "One slider per sound: balance the music against the engine and every effect")
    take_over(rec)
    audio.Audio.race_music = lambda self: None              # never a race song, even for a frame

    def title_music():                                      # a click on its name plays it
        p, i = _row(ref, "title music")
        for t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            pygame.event.post(pygame.event.Event(t, pos=(40, p.y_of(i)), button=1))
    rec.at(0, title_music)
    rec.say(0, "The race demo plays every sound at a race's pace")
    rec.key(3, pygame.K_SPACE)
    rec.say(30, "Turn the shots up...")
    rec.move(30, 14, knob(ref, "shot"))
    rec.move(46, 40, knob(ref, "shot", 0.85), drag=True)
    rec.say(95, "...and the music down")
    rec.move(95, 12, knob(ref, "race music"))
    rec.move(109, 40, knob(ref, "race music", 0.35), drag=True)
    run(sound_mix.main, rec)


# -------------------------------------------------------------------- cards
def card_background():
    """The example level's sunset, seen from the racer at CARD_SEGMENT, full size."""
    from neon_conduit import level_editor as le
    from neon_conduit.render import Renderer
    ed = le.LevelEditor(os.path.join("levels", "example.json"))
    ed.set_cursor(CARD_SEGMENT)
    ed.rebuild()
    ed.place_camera()
    big = pygame.Surface((W, H))
    Renderer(big).draw(ed.game)
    return big


def neon(text, font, col, glow):
    """Text with a soft coloured glow round it."""
    img, halo = font.render(text, True, col), font.render(text, True, glow)
    halo.set_alpha(70)
    s = pygame.Surface((img.get_width() + 40, img.get_height() + 40), pygame.SRCALPHA)
    for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, 3), (-3, 3), (3, -3)):
        s.blit(halo, (20 + dx, 20 + dy))
    s.blit(img, (20, 20))
    return s


def card(sink, lines):
    """A card: lines of text (image, gap below it) centred over the darkened background,
    slowly zooming in."""
    big = card_background()
    rec = Recorder(sink, CARD_FRAMES, "", "")
    for n in range(CARD_FRAMES):
        rec.n = n
        k = 1.0 + CARD_PUSH * n / CARD_FRAMES
        bg = pygame.transform.smoothscale(big, (int(W * k), int(H * k)))
        c = rec.canvas
        c.blit(bg, (-(bg.get_width() - W) // 2, -(bg.get_height() - H) // 2))
        shade = pygame.Surface((W, H))
        shade.set_alpha(150)
        c.blit(shade, (0, 0))
        y = H // 2 - sum(img.get_height() for img, _ in lines) // 2
        for img, gap in lines:
            c.blit(img, ((W - img.get_width()) // 2, y))
            y += img.get_height() + gap
        rec.write(c)
    rec.close()


def title(sink):
    pygame.init()
    card(sink, [
        (neon("NEON CONDUIT", pygame.font.Font(FONT, 150), PINK, CYAN), 10),
        (neon("Tuning the gameplay", pygame.font.Font(FONT, 64), WHITE, PINK), 18),
        (pygame.font.Font(None, 44).render("a tour of the game's editors", True, CYAN), 0),
    ])


def end(sink):
    pygame.init()
    card(sink, [
        (neon("NEON CONDUIT", pygame.font.Font(FONT, 150), PINK, CYAN), 10),
        (pygame.font.Font(None, 44).render("Python  -  pygame-ce  -  its own software 3D renderer",
                                           True, CYAN), 0),
    ])


# -------------------------------------------------------------------- the whole video
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", default=os.path.join(HERE, "neon_conduit_tuning_tools.mp4"))
    ap.add_argument("--only", nargs="+", choices=SCENES, help="record only these scenes (a draft)")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    enc = subprocess.Popen(
        ["gst-launch-1.0", "-q", "-e",
         "fdsrc", "fd=0", "!",
         "rawvideoparse", "width=%d" % W, "height=%d" % H, "format=rgb", "framerate=%d/1" % FPS, "!",
         "videoconvert", "!", "video/x-raw,format=I420", "!",
         "x264enc", "speed-preset=slow", "bitrate=%d" % BITRATE, "key-int-max=60", "!",
         "video/x-h264,profile=high", "!",
         "mp4mux", "faststart=true", "!", "filesink", "location=" + out],
        stdin=subprocess.PIPE)
    for name in (n for n in SCENES if not args.only or n in args.only):
        # The scene's process writes its frames into a pipe of its own (not its stdout,
        # which pygame and the tools print to), passed on to the encoder as they come.
        r, w = os.pipe()
        job = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--scene", name, str(w)],
                               pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        os.close(w)
        with os.fdopen(r, "rb") as frames:
            for chunk in iter(lambda: frames.read(W * H * 3), b""):
                enc.stdin.write(chunk)
        err = job.stderr.read().decode(errors="replace")
        if job.wait():
            enc.stdin.close()
            enc.wait()
            sys.exit("scene %s failed:\n%s" % (name, err))
        print("recorded", name)
    enc.stdin.close()
    if enc.wait():
        sys.exit("encoding failed")
    print("wrote", os.path.relpath(out))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--scene":
        globals()[sys.argv[2]](os.fdopen(int(sys.argv[3]), "wb"))
    else:
        main()
