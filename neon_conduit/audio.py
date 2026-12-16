"""Sound effects, mostly synthesized at start-up, and the music, streamed from assets/."""
import math
import os
import random
import time
from array import array

import pygame

from .config import (ALARM_SOUND, ALARM_SOUND_VOLUME, BOOM_SOUND_VOLUME, BOOST_MULT, BOOST_SOUND, BOOST_SOUND_VOLUME, DOOR_SOUND,
                     DOOR_SOUND_VOLUME, GATE_SOUND, GATE_SOUND_VOLUME, HIT_SOUND_VOLUME, SCRAPE_SOUND_VOLUME,
                     SPARK_SOUND_VOLUME, SHOT_SOUND, SHOT_SOUND_VOLUME,
                     ENGINE_BUZZ, ENGINE_FADE, ENGINE_IDLE_HZ, ENGINE_IDLE_VOLUME, ENGINE_LEAD, ENGINE_RING, ENGINE_SHIMMER,
                     ENGINE_THROB, ENGINE_TOP_HZ, ENGINE_VOLUME, RACE_MUSIC_DIR, RACE_MUSIC_EXTS, RACE_MUSIC_FADE, RACE_MUSIC_VOLUME, STAR_SOUND,
                     SPEED_CAP, STAR_SOUND_VOLUME)
from .nowplaying import read_tags

ENGINE_TOP_SPEED = SPEED_CAP * BOOST_MULT   # the speed at which the engine is at its highest
ENGINE_TABLE = 1024         # samples in the engine's one-cycle waveform
ENGINE_HARMONICS = 12       # overtones in it: a buzzy hum that small speakers still carry
DOOR_PEAK = -5.0            # dBFS the door's slide is raised to at its loudest: the recording
                            # peaks near -14 dBFS, too quiet for the mix even at full volume
DOOR_TRIM = 0.15            # seconds cut from the start of the door's slide: its quiet lead-in,
                            # so the scrape comes as the panels start to move
NOISE_GRAIN = 3675.0        # times a second the noise bursts jump to a new random level: lower
                            # sounds coarser and crunchier


def engine_tone(speed):
    """The engine's pitch (Hz) and loudness (0 .. 1) at this speed: rising evenly in musical
    steps from idle at a standstill to their highest at ENGINE_TOP_SPEED."""
    k = max(0.0, min(1.0, speed / ENGINE_TOP_SPEED))
    return (ENGINE_IDLE_HZ * (ENGINE_TOP_HZ / ENGINE_IDLE_HZ) ** k,
            ENGINE_IDLE_VOLUME + (ENGINE_VOLUME - ENGINE_IDLE_VOLUME) * k)


def race_playlist():
    """The race music's files (paths), in a random order; empty if there are none."""
    try:
        names = [n for n in os.listdir(RACE_MUSIC_DIR) if n.lower().endswith(RACE_MUSIC_EXTS)]
    except OSError:
        names = []
    random.shuffle(names)
    return [os.path.join(RACE_MUSIC_DIR, n) for n in names]


def sound_volumes():
    """Each sound effect's loudness, 0 .. 1, as the mix in config.py sets it. Read when
    called, so tools/sound_mix.py can change them as they play."""
    return {"shot": SHOT_SOUND_VOLUME, "boost": BOOST_SOUND_VOLUME, "hit": HIT_SOUND_VOLUME,
            "boom": BOOM_SOUND_VOLUME, "gate": GATE_SOUND_VOLUME, "scrape": SCRAPE_SOUND_VOLUME,
            "door": DOOR_SOUND_VOLUME, "star": STAR_SOUND_VOLUME, "spark": SPARK_SOUND_VOLUME,
            "alarm": ALARM_SOUND_VOLUME}


class Audio:
    RATE = 22050                # the mixer format asked for: 16-bit mono at this rate

    def __init__(self):
        self.ok = False
        self.sounds = {}
        # The race music: every file in the folder, listed once at start-up and shuffled, then
        # played through in that order, round and round (no song again before all have played).
        self.playlist = race_playlist()
        self.song = 0               # the next song on the playlist...
        self.race_on = False        # ...whether the race music is on (songs follow each other)...
        self.new_tags = None        # ...and the tags of a song started since new_song() last looked
        try:
            pygame.mixer.init(self.RATE, -16, 1, 512)
            # pygame.init() may have started the mixer already, in a format of its own
            # (44100 Hz stereo, say): the sounds made here are made in whatever it runs.
            self.rate, size, self.channels = pygame.mixer.get_init()
            if size != -16:                  # not 16-bit samples: start it again as asked
                pygame.mixer.quit()
                pygame.mixer.init(self.RATE, -16, 1, 512)
                self.rate, size, self.channels = pygame.mixer.get_init()
            # Each made at full strength (or loaded); how loud it plays is the mix's business.
            self.sounds = {
                "shot": self._file(SHOT_SOUND) or self._sweep(900, 300, 0.09),
                "boost": self._file(BOOST_SOUND) or self._sweep(200, 900, 0.35),
                "hit": self._noise(0.3),
                "boom": self._noise(0.22),
                "gate": self._file(GATE_SOUND) or self._sweep(500, 1300, 0.45),
                "scrape": self._noise(0.14),
                "spark": self._sweep(2600, 1900, 0.06),     # a bright metallic ping
                "door": self._raised(self._file(DOOR_SOUND), DOOR_PEAK, DOOR_TRIM) or self._sweep(160, 60, 0.6),
                "star": self._file(STAR_SOUND) or self._sweep(1400, 2100, 0.07),
                "alarm": self._file(ALARM_SOUND) or self._sweep(1200, 800, 0.4),
            }
            self.apply_mix()
            # The engine plays on a channel of its own, out of reach of the other sounds: a
            # loop of ENGINE_RING seconds, played over and over, that engine() keeps writing
            # the coming sound into, just ahead of the part playing. (Queueing short sounds one
            # after the other crackles: pygame starts each from the audio thread, which then
            # waits on the game's Python code and misses the sound card's deadline.)
            # The alarm too has a channel of its own, so a burst of other sounds can't cut it off.
            pygame.mixer.set_reserved(2)
            self.engine_ch = pygame.mixer.Channel(0)
            self.alarm_ch = pygame.mixer.Channel(1)
            self.alarm_on = False           # whether the alarm is looping...
            self.alarm_held = False         # ...and held still, in pause
            self.engine_wave = self._engine_wave()
            self.engine_frames = int(self.rate * ENGINE_RING)   # sample frames in the loop
            self.engine_ring = pygame.mixer.Sound(buffer=bytes(2 * self.channels * self.engine_frames))
            self.engine_buf = memoryview(self.engine_ring).cast("B").cast("h")
            self.engine_t0 = None           # perf_counter() as the loop started, None: not playing
            self.engine_done = 0            # sample frames written since then
            self.engine_quiet = None        # frames written when it had faded out, if it has
            self.engine_f = ENGINE_IDLE_HZ  # the engine's pitch (Hz) and loudness at the end
            self.engine_vol = 0.0           # of what has been written...
            self.engine_phase = [0.0, 0.0]  # ...and where its two voices were in their cycles
            self.ok = True
        except pygame.error:
            pass

    def apply_mix(self):
        """Set each sound effect's loudness from its *_SOUND_VOLUME (see sound_volumes)."""
        for name, vol in sound_volumes().items():
            self.sounds[name].set_volume(vol)

    def _file(self, path):
        """The sound in the file at path, or None if it can't be loaded."""
        try:
            return pygame.mixer.Sound(path)
        except (pygame.error, OSError) as e:
            print("No sound (%s): %s" % (path, e))
            return None

    def _raised(self, snd, peak_db, trim=0.0):
        """Sound snd made louder, its loudest sample brought up to peak_db dBFS, and its first
        trim seconds cut off (None if snd is None)."""
        if snd is None:
            return None
        buf = array("h", snd.get_raw())[int(trim * self.rate) * self.channels:]
        top = max(1, max(buf), -min(buf))
        k = max(1.0, 32767 * 10 ** (peak_db / 20) / top)
        return pygame.mixer.Sound(buffer=array("h", (int(x * k) for x in buf)).tobytes())

    def _sound(self, buf):
        """A Sound from 16-bit samples made at the mixer's rate: the same in every speaker."""
        ch = self.channels
        if ch > 1:
            out = array("h", bytes(2 * len(buf) * ch))
            for c in range(ch):
                out[c::ch] = buf
            buf = out
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _sweep(self, f0, f1, dur, vol=1.0):
        """Square-wave pitch sweep from f0 to f1 Hz, fading out."""
        n = int(self.rate * dur)
        buf, phase = array("h"), 0.0
        for i in range(n):
            t = i / n
            phase += 2 * math.pi * (f0 + (f1 - f0) * t) / self.rate
            sq = 1.0 if math.sin(phase) > 0 else -1.0
            buf.append(int(32767 * vol * (1 - t) * sq))
        return self._sound(buf)

    def _noise(self, dur, vol=1.0):
        """Crunchy noise burst, fading out."""
        n = int(self.rate * dur)
        hold = max(1, round(self.rate / NOISE_GRAIN))   # samples each random level lasts
        buf, v = array("h"), 0.0
        for i in range(n):
            if i % hold == 0:
                v = random.uniform(-1, 1)
            buf.append(int(32767 * vol * (1 - i / n) * v))
        return self._sound(buf)

    def _engine_wave(self):
        """One cycle of the engine's hum, -1 .. 1: a fundamental and its overtones, each
        fainter than the last; ENGINE_BUZZ sets how fast they fade, from a near sine (0) to a
        sawtooth's brightness (1). Made again when ENGINE_BUZZ changes (tools/engine_sound.py)."""
        n, fall = ENGINE_TABLE, 3.0 - 2.0 * ENGINE_BUZZ   # the k-th overtone is 1 / k**fall as loud
        wave = [sum(math.sin(2 * math.pi * k * i / n) / k ** fall for k in range(1, ENGINE_HARMONICS + 1))
                for i in range(n)]
        top = max(abs(v) for v in wave)
        return [v / top for v in wave]

    def engine(self, speed):
        """Keep the engine going at this speed (0: idling at a standstill), or fade it out
        with None. Call it every frame: it writes the sound up to ENGINE_LEAD ahead."""
        if not self.ok:
            return
        if speed is None:
            if self.engine_t0 is None:
                return                       # silent already
            f, vol = self.engine_f, 0.0
        else:
            f, vol = engine_tone(speed)
            self.engine_quiet = None         # back on before it stopped: it plays on
        if self.engine_t0 is None:          # starting: a silent loop, then sound ahead of it
            self.engine_buf[:] = array("h", bytes(len(self.engine_buf) * 2))
            self.engine_done, self.engine_quiet, self.engine_vol = 0, None, 0.0
            self._engine_write(int(self.rate * ENGINE_LEAD), f, vol)
            self.engine_ch.play(self.engine_ring, loops=-1)
            self.engine_t0 = time.perf_counter()
            return
        now = int((time.perf_counter() - self.engine_t0) * self.rate)   # the frame playing
        if self.engine_quiet is not None and now >= self.engine_quiet:
            self.engine_ch.stop()            # faded out, and that has played: stop the loop
            self.engine_t0 = None
            return
        if self.engine_done < now:           # the game stalled: skip what is too late to write
            self.engine_done = now
        n = min(now + int(self.rate * ENGINE_LEAD), now + self.engine_frames // 2) - self.engine_done
        if n > 0:
            self._engine_write(n, f, vol)

    def _engine_write(self, n, f, vol):
        """Write the next n frames of engine sound into the loop, gliding from the pitch and
        loudness written last to f and vol (the loudness no faster than ENGINE_FADE allows)."""
        rate = self.rate
        step = n / rate / ENGINE_FADE * max(ENGINE_VOLUME, ENGINE_IDLE_VOLUME)
        v0 = self.engine_vol
        v1 = max(v0 - step, min(v0 + step, vol))
        f0 = self.engine_f
        wave, size = self.engine_wave, ENGINE_TABLE
        detune, chug = 1.0 + ENGINE_SHIMMER / 100.0, ENGINE_THROB
        p1, p2 = self.engine_phase           # in cycles; p1 runs over two, for the throb
        buf = array("h", bytes(2 * n))
        for i in range(n):
            t = i / n
            fi = f0 + (f - f0) * t
            p1 = (p1 + fi / rate) % 2.0
            p2 = (p2 + fi * detune / rate) % 1.0
            throb = 1.0 - chug * (0.5 + 0.5 * wave[int(p1 * 0.5 * size)])
            s = (wave[int(p1 * size) % size] + wave[int(p2 * size)]) * 0.5 * throb
            buf[i] = int(32767 * (v0 + (v1 - v0) * t) * s)
        self.engine_f, self.engine_vol, self.engine_phase = f, v1, [p1, p2]
        if v1 == 0.0 and vol == 0.0 and self.engine_quiet is None:
            self.engine_quiet = self.engine_done + n
        ch, frames = self.channels, self.engine_frames
        start = self.engine_done % frames    # where it goes in the loop, wrapping round its end
        first = min(n, frames - start)
        for c in range(ch):
            self.engine_buf[start * ch + c:(start + first) * ch:ch] = buf[:first]
            if first < n:
                self.engine_buf[c:(n - first) * ch:ch] = buf[first:]
        self.engine_done += n

    def play(self, name):
        """Play a sound; the Channel it plays on (to change its volume as it plays), or None."""
        if self.ok:
            return self.sounds[name].play()
        return None

    def alarm(self, on, paused=False):
        """Called each frame: the alarm loops, over and over, while on is true, and stops
        at once when it turns false. In pause it holds, to go on where it was (so it stays
        in step with the sled's red blink, which follows its rings)."""
        if not self.ok:
            return
        if on != self.alarm_on:
            self.alarm_on = on
            if on:
                self.alarm_ch.play(self.sounds["alarm"], loops=-1)
                self.alarm_held = False
            else:
                self.alarm_ch.stop()
        if on and paused != self.alarm_held:
            self.alarm_held = paused
            if paused:
                self.alarm_ch.pause()
            else:
                self.alarm_ch.unpause()

    def music(self, path, volume=1.0, fade=0.0, loops=-1):
        """Play the music file at path, over and over (or loops + 1 times), fading in over
        fade seconds. A file that can't be played is skipped: the game goes on without it.
        True if it plays. It ends the race music's run of songs."""
        self.race_on = False
        return self._play(path, volume, fade, loops)

    def _play(self, path, volume, fade, loops):
        if not self.ok:
            return False
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(volume)
            pygame.mixer.music.play(loops=loops, fade_ms=int(fade * 1000))
        except (pygame.error, OSError) as e:
            print("No music (%s): %s" % (path, e))
            return False
        return True

    def race_music(self):
        """Start the race music: the next song on the playlist, fading in, the others to
        follow (see tick). Its tags (see nowplaying.read_tags); None if none plays (an empty
        or missing folder, or no file that plays)."""
        tags = self._next_song(RACE_MUSIC_FADE)
        self.race_on = tags is not None
        self.new_tags = None                # this one is the caller's already
        return tags

    def _next_song(self, fade):
        """Play the next song on the playlist once (skipping files that won't play); its tags,
        or None."""
        for _ in range(len(self.playlist)):
            path = self.playlist[self.song]
            self.song = (self.song + 1) % len(self.playlist)
            if self._play(path, RACE_MUSIC_VOLUME, fade, 0):
                return read_tags(path)
        return None

    def tick(self):
        """Each frame (paused or not: the music plays on in pause): once a race song is
        over, the next one on the playlist starts."""
        if self.race_on and self.ok and not pygame.mixer.music.get_busy():
            self.new_tags = self._next_song(0.0)
            self.race_on = self.new_tags is not None

    def new_song(self):
        """The tags of a race song that started on its own since the last call (the one
        before it ended), or None: for the panel that shows the song playing."""
        tags, self.new_tags = self.new_tags, None
        return tags

    def stop_music(self, fade=0.0):
        """Fade the music out over fade seconds, or stop it at once; the race music's run of
        songs ends (the next race goes on with the playlist where it stopped)."""
        self.race_on = False
        if self.ok:
            pygame.mixer.music.fadeout(int(fade * 1000))


class Silent:
    """Stands in for Audio where no sound is wanted (tests, headless rendering)."""

    def engine(self, speed):
        pass

    def play(self, name):
        return None

    def music(self, path, volume=1.0, fade=0.0):
        return False

    def alarm(self, on, paused=False):
        pass

    def race_music(self):
        return None

    def tick(self):
        pass

    def new_song(self):
        return None

    def stop_music(self, fade=0.0):
        pass
