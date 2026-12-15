"""Head-up display and the title, game-over and pause screens."""
import math
import os

import pygame

from .config import DEVELOPER_MODE
from .nowplaying import NowPlaying
from .speedo import H as SPEEDO_H, W as SPEEDO_W, Speedo
from .odometer import METRES, Odometer
from .tally import H as TALLY_H, Tally

TEXT = (235, 240, 255)
SPLIT_AHEAD = (90, 255, 140)    # a gate's "+1.3 s AHEAD" of Voyage's pace...
SPLIT_BEHIND = (255, 80, 70)    # ...or "-0.8 s BEHIND" it
# The title's lettering: Russo One (SIL Open Font License, see assets/RussoOne-OFL.txt).
TITLE_FONT = os.path.join(os.path.dirname(__file__), "assets", "RussoOne-Regular.ttf")
TITLE_WIDTH = 0.86              # the title spans this much of the screen's width
# Its fill, top to bottom: white-hot, pink, a hard step to deep pink, then orange.
TITLE_STOPS = ((0.0, (255, 250, 255)), (0.42, (255, 120, 220)), (0.52, (255, 40, 150)), (1.0, (255, 170, 40)))
TITLE_STROKE = (20, 0, 40)
TITLE_GLOW = (255, 50, 170)
TIP_COL = (255, 255, 160)        # the tutorial's tips (see tutorial.py)...
TIP_Y = 150                     # ...centred this far down the screen
SKIP_COL = (170, 180, 210)      # "TAB  skip tutorial", shown there between two tips
HOME_COL = (255, 220, 150)      # Voyage's victory lap: how to go back to the title, in the clock's place...
HOME_PULSE = 2.0                # ...glowing brighter and dimmer this many times a second
MADE_IT = "You made it !"       # the victory lap's caption, in the title's neon lettering...
MADE_IT_WIDTH = 0.62            # ...spanning this much of the screen's width...
MADE_IT_Y = 150                 # ...its middle this far down the screen...
MADE_IT_FADE = 1.0              # ...fading in over this many seconds as the last gate is passed
BAND_Y = 110                    # the title screen's dark band leaves this much clear above and below
# The title screen's credits banner, scrolling along the bottom: a summary of CREDITS.md.
CREDITS_LINE = ('Music: "Hero Immortal" by Trevor Lentz (CC BY-SA 3.0, opengameart.org)     \u2022     '
                'Font: Russo One by Jovanny Lemonad (SIL Open Font License 1.1)     \u2022     ')
CREDITS_H = 26                  # height of the banner's strip
CREDITS_SPEED = 70.0            # pixels per second it scrolls to the left
CREDITS_COL = (190, 200, 230)
MENU_H = 100                    # height of the title menu, just above the credits banner
MENU_GAP = 60                   # pixels between two modes' names
MENU_DIM = (150, 160, 200)      # modes not selected, and the keys' hint
MENU_DESC = (255, 220, 150)     # the selected mode's description
MENU_OFF = (75, 78, 95)         # a mode not playable yet: its name and its frame
ODO_GAP = 30                    # the distance counter ends this far left of the speedometer (it grows leftwards)...
ODO_BOTTOM = 18                 # ...and its digits' bottom, this far up from the screen's bottom
SWAP_DROP = SPEEDO_H + 12       # pixels the tally panel drops, off the bottom of the screen, as the
                                # now-playing panel drops into its place from as far above
# Developer mode, Voyage: a frame top left, under the gate number, with each drone's packs in
# the run to the next gate: those the sled has reached / all in the run
DEV_POS = (12, 46)              # its top-left corner (pixels)
DEV_ROW = 20                    # pixels a line
DEV_BG = (0, 0, 0, 150)         # its see-through backing
DEV_COL = (190, 230, 255)       # a kind still to come...
DEV_DONE = (110, 130, 150)      # ...and one whose packs have all been reached
BRIEF = ["Left / Right  steer      Up / Down  aim      Space  fire",
         "P  pause      F11  full screen      Esc  quit",
         "",
         "Press any key to go"]


def neon_title(text, width):
    """text set in the title font, width pixels wide: a gradient fill over a dark stroke,
    in a wide glow. Returns the image and the margin left round the letters for the glow."""
    size = 200
    size = int(size * width / pygame.font.Font(TITLE_FONT, size).size(text)[0])
    mask = pygame.font.Font(TITLE_FONT, size).render(text, True, (255, 255, 255))
    mw, mh = mask.get_size()
    pad = size // 2
    w, h = mw + 2 * pad, mh + 2 * pad
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    # Glow: the letters blurred wide, twice over.
    halo = pygame.Surface((w, h), pygame.SRCALPHA)
    tint = mask.copy()
    tint.fill(TITLE_GLOW + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    halo.blit(tint, (pad, pad))
    for k in (4, 10):
        blur = pygame.transform.smoothscale(pygame.transform.smoothscale(halo, (w // k, h // k)), (w, h))
        out.blit(blur, (0, 0))
        out.blit(blur, (0, 0))
    # Dark stroke, a little heavier below, so the letters stand off the glow.
    dark = mask.copy()
    dark.fill(TITLE_STROKE + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    r = max(3, size // 28)
    step = max(1, r // 3)
    for dx in range(-r, r + 1, step):
        for dy in range(-r, r + 1, step):
            if dx * dx + dy * dy <= r * r:
                out.blit(dark, (pad + dx, pad + dy + r // 2))
    # Fill.
    grad = pygame.Surface((mw, mh), pygame.SRCALPHA)
    for y in range(mh):
        t = y / (mh - 1)
        for (t0, c0), (t1, c1) in zip(TITLE_STOPS, TITLE_STOPS[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0)
                grad.fill(tuple(int(a + (b - a) * u) for a, b in zip(c0, c1)) + (255,), (0, y, mw, 1))
                break
    mask.blit(grad, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    out.blit(mask, (pad, pad))
    return out, pad


class Hud:
    def __init__(self, screen):
        self.screen = screen
        self.w, self.h = screen.get_size()
        self.font = pygame.font.Font(None, 30)
        self.big = pygame.font.Font(None, 84)
        self.mid = pygame.font.Font(None, 44)
        self.speedo = Speedo()
        self.now_playing = NowPlaying()
        self.tally = Tally()
        self.odometer = Odometer()
        self.band = None            # the title screen's darkened band behind its tunnel
        self.title_layer = None     # the title screen's text, to fade out at launch
        self.credits_strip = None   # the credits banner's strip, and its line of text
        self.credits_text = None
        self.menu_fonts = None      # the title menu's fonts: mode names, descriptions
        self.made_it = None         # the victory lap's caption, made once
        self.dev_font = pygame.font.Font(None, 22)

    def text(self, font, s, pos, col=TEXT, center=False):
        """Text with a drop shadow, at its top-left corner or centred on pos."""
        img = font.render(s, True, col)
        shadow = font.render(s, True, (0, 0, 0))
        r = img.get_rect()
        if center:
            r.center = pos
        else:
            r.topleft = pos
        self.screen.blit(shadow, r.move(2, 2))
        self.screen.blit(img, r)

    def draw(self, game):
        """Clock, gate, speed, distance, tally and progress to the next gate."""
        w = self.w
        if game.festive:                    # the victory lap: the caption, and the way home
            self.made_it_caption(game)        # in place of the clock
            glow = 0.75 + 0.25 * math.sin(game.t * 2 * math.pi * HOME_PULSE)
            self.text(self.font, "Press TAB to return to the main menu", (w // 2, 30),
                      tuple(int(c * glow) for c in HOME_COL), center=True)
        elif game.tutorial.clock:           # hidden while the tutorial holds it back
            tcol = (255, 70, 60) if game.time_left < 6 and int(game.t * 4) % 2 else TEXT
            self.text(self.mid, "%04.1f" % game.time_left, (w // 2, 30), tcol, center=True)
        self.text(self.font, "GATE %d" % game.level, (20, 16))
        self.speedo.draw(self.screen, (w - SPEEDO_W - 8, self.h - SPEEDO_H - 8), game)
        self.odometer.draw(self.screen, w - SPEEDO_W - 8 - ODO_GAP, self.h - ODO_BOTTOM, game)
        # Bottom left, the tally and the now-playing panel take turns: as a song's panel comes,
        # it drops into the corner from above, pushing the tally down off the screen, and goes
        # back up as the tally rises again, both fading on the way.
        y = self.h - SPEEDO_H - 8
        age = game.t - game.music_t
        k = self.now_playing.shown(game.now_playing, age)
        k = k * k * (3 - 2 * k)                                     # eased in and out
        ty = y + SPEEDO_H - TALLY_H                                 # bottom in line with the speedometer's
        self.tally.draw(self.screen, (8, ty + round(SWAP_DROP * k)), game, 1.0 - k)
        self.now_playing.draw(self.screen, (8, y - round(SWAP_DROP * (1.0 - k))), game.now_playing, age, k)
        if game.tutorial.clock and not game.festive:   # no gate to run for in the tutorial or after the last
            prog = game.gate_progress
            pygame.draw.rect(self.screen, (40, 44, 70), (w // 2 - 150, 56, 300, 8))
            pygame.draw.rect(self.screen, (255, 255, 160), (w // 2 - 150, 56, int(300 * prog), 8))
        if game.msg[1] > 0:
            self.text(self.mid, game.msg[0], (w // 2, 120), (255, 255, 160), center=True)
        if game.split[1] > 0:               # the last run against Voyage's pace: green ahead, red behind
            gain = game.split[0]
            self.text(self.font, "%+.1f s %s" % (gain, "AHEAD" if gain >= 0 else "BEHIND"),
                      (w // 2, 156), SPLIT_AHEAD if gain >= 0 else SPLIT_BEHIND, center=True)
        if DEVELOPER_MODE and not game.course and not game.festive:
            self.dev_packs(game)
        self.tip(game)

    def dev_packs(self, game):
        """Developer mode: each drone's packs in the run to the next gate, as "stinger 2/3"
        (reached by the sled / all the Voyage plan brings in the run)."""
        rows = game.dev_packs()
        lines = [("Run to gate %d" % (game.level + 1), DEV_DONE)]
        lines += [("%s %d/%d" % (kind, met, total), DEV_DONE if met >= total else DEV_COL)
                  for kind, met, total in rows]
        if not rows:
            lines.append(("no drones", DEV_DONE))
        f = self.dev_font
        w = max(f.size(s)[0] for s, _ in lines) + 16
        x, y = DEV_POS
        back = pygame.Surface((w, DEV_ROW * len(lines) + 8), pygame.SRCALPHA)
        back.fill(DEV_BG)
        self.screen.blit(back, (x, y))
        for k, (s, col) in enumerate(lines):
            self.screen.blit(f.render(s, True, col), (x + 8, y + 5 + k * DEV_ROW))

    def made_it_caption(self, game):
        """The victory lap's big "You made it !", fading in as the last gate is passed."""
        if self.made_it is None:
            self.made_it = neon_title(MADE_IT, int(self.w * MADE_IT_WIDTH))[0]
        since = game.t - game.lap_t if game.lap_t is not None else MADE_IT_FADE
        self.made_it.set_alpha(int(255 * min(1.0, since / MADE_IT_FADE)))
        self.screen.blit(self.made_it, self.made_it.get_rect(center=(self.w // 2, MADE_IT_Y)))

    def tip(self, game):
        """The tutorial's tip, if one is up, under the clock; and in between, while the
        tutorial can be skipped, how to, in the same place: it fades out as a tip fades in,
        and back as the tip goes."""
        up = game.tutorial.current()
        tip_alpha = up[1] if up else 0.0
        if game.can_skip and tip_alpha < 1.0:
            self._faded(self.font, "TAB  skip tutorial", SKIP_COL, 1.0 - tip_alpha)
        if up:
            self._faded(self.mid, up[0].text, TIP_COL, tip_alpha)

    def _faded(self, font, text, col, alpha):
        """text centred at the tutorial tips' place, with a drop shadow, alpha (0 to 1) opaque."""
        img = font.render(text, True, col)
        shadow = font.render(text, True, (0, 0, 0))
        r = img.get_rect(center=(self.w // 2, TIP_Y))
        for surf, pos in ((shadow, r.move(2, 2)), (img, r)):
            surf.set_alpha(int(255 * alpha))
            self.screen.blit(surf, pos)

    def brief(self):
        """The briefing, on a dark panel over the race while the racer waits on the start line."""
        mid = self.w // 2
        top = (self.h - len(BRIEF) * 34) // 2
        panel = pygame.Surface((self.w, len(BRIEF) * 34 + 44), pygame.SRCALPHA)
        panel.fill((4, 6, 18, 160))
        self.screen.blit(panel, (0, top - 30))
        for i, s in enumerate(BRIEF):
            self.text(self.font, s, (mid, top + i * 34), center=True)

    def title_band(self):
        """The title screen's darkened band, behind the tunnel."""
        if self.band is None:
            bh = self.h - 2 * BAND_Y
            self.band = pygame.Surface((self.w, bh), pygame.SRCALPHA)
            for y in range(bh):                               # dark in the middle, fading out
                self.band.fill((4, 6, 18, int(170 * math.sin(math.pi * y / (bh - 1)))), (0, y, self.w, 1))
        self.screen.blit(self.band, (0, BAND_Y))

    def title_text(self, alpha=255):
        """The title, alpha from 0 (gone) to 255."""
        if self.title_layer is None:
            self.title_layer = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
            screen, self.screen = self.screen, self.title_layer
            mid = self.w // 2
            title, pad = neon_title("NEON CONDUIT", int(self.w * TITLE_WIDTH))
            self.screen.blit(title, title.get_rect(midtop=(mid, 18 - pad)))
            self.screen = screen
        self.title_layer.set_alpha(alpha)
        self.screen.blit(self.title_layer, (0, 0))

    def title_menu(self, modes, sel, t, alpha=255):
        """The game modes in a row under the tunnel, the selected one framed and its
        description below; t pulses the frame, alpha from 0 (gone) to 255."""
        if self.menu_fonts is None:
            self.menu_fonts = (pygame.font.Font(TITLE_FONT, 30), pygame.font.Font(TITLE_FONT, 16))
        name_font, desc_font = self.menu_fonts
        top = self.h - CREDITS_H - MENU_H                 # just above the credits banner
        layer = pygame.Surface((self.w, MENU_H), pygame.SRCALPHA)
        screen, self.screen = self.screen, layer
        y = 26
        imgs = [name_font.render(name, True, TEXT) for name, _, _ in modes]
        x = (self.w - sum(i.get_width() for i in imgs) - MENU_GAP * (len(imgs) - 1)) // 2
        for i, ((name, desc, enabled), img) in enumerate(zip(modes, imgs)):
            r = img.get_rect(midleft=(x, y))
            if not enabled:                               # greyed out, a still frame if selected
                if i == sel:
                    pygame.draw.rect(layer, MENU_OFF, r.inflate(28, 10), 2, border_radius=8)
                self.text(name_font, name, r.center, MENU_OFF, center=True)
            elif i == sel:
                glow = int(170 + 85 * math.sin(t * 4))
                pygame.draw.rect(layer, (255, 50, 170, glow), r.inflate(28, 10), 2, border_radius=8)
                self.text(name_font, name, r.center, TEXT, center=True)
            else:
                self.text(name_font, name, r.center, MENU_DIM, center=True)
            x += img.get_width() + MENU_GAP
        self.text(desc_font, modes[sel][1], (self.w // 2, y + 36),
                  MENU_DESC if modes[sel][2] else MENU_DIM, center=True)
        hint = "ENTER  start" if len(modes) == 1 else "LEFT / RIGHT  choose      ENTER  start"
        self.text(desc_font, hint, (self.w // 2, y + 60), MENU_DIM, center=True)
        self.screen = screen
        layer.set_alpha(alpha)
        self.screen.blit(layer, (0, top))

    def credits(self, t, alpha=255):
        """The credits banner along the bottom of the title screen, scrolled to time t,
        alpha from 0 (gone) to 255."""
        if self.credits_strip is None:
            self.credits_strip = pygame.Surface((self.w, CREDITS_H))
            font = pygame.font.Font(TITLE_FONT, 15)
            self.credits_text = font.render(CREDITS_LINE, True, CREDITS_COL)
        strip, img = self.credits_strip, self.credits_text
        strip.fill((4, 6, 18))
        pygame.draw.line(strip, (255, 50, 170), (0, 0), (self.w, 0))     # a neon edge on top
        tw = img.get_width()
        x = -(t * CREDITS_SPEED % tw)
        y = (CREDITS_H - img.get_height()) // 2 + 1
        while x < self.w:                                                # the line, end to end
            strip.blit(img, (int(x), y))
            x += tw
        strip.set_alpha(int(220 * alpha / 255))
        self.screen.blit(strip, (0, self.h - CREDITS_H))

    def overlay(self, game, backdrop=None):
        """Darkened screen with the title, game-over or pause text, depending on game.state.

        The title screen has its own backdrop (the flag): only a band behind the tunnel is darkened.
        backdrop, if given, is called to draw between that darkening and the text.
        """
        mid = self.w // 2
        if game.state == "title":
            self.title_band()
        else:
            veil = pygame.Surface((self.w, self.h))
            veil.set_alpha(150)
            self.screen.blit(veil, (0, 0))
        if backdrop:
            backdrop()
        if game.state == "title":
            self.title_text()
            return
        if game.state == "over":
            self.text(self.big, "TIME UP", (mid, 190), (255, 70, 60), center=True)
            lines = ["Distance %d m     Gates %d" % (game.distance * METRES, game.level),
                     "Best %d m" % (game.best_distance * METRES), "", "Press ENTER to race again"]
        elif game.state == "finished":
            m, s = divmod(game.race_t, 60)
            self.text(self.big, "FINISH", (mid, 190), (120, 255, 160), center=True)
            lines = ["Time %d:%04.1f     %.1f s left on the clock" % (m, s, game.time_left),
                     "Best %d:%04.1f" % divmod(game.best_time, 60), "", "Press ENTER to race again"]
        else:
            self.text(self.big, "PAUSED", (mid, 250), center=True)
            lines = []
        for i, s in enumerate(lines):
            self.text(self.font, s, (mid, 280 + i * 32), center=True)
