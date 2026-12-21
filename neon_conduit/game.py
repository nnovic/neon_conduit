"""Game state and rules: the objects on the track, the guns, distance and clock. The sled's
own moves and look are in sled.py.

Nothing here draws or reads the keyboard: each update takes a Controls value,
and sounds go to whatever audio object the game was given.
"""
import math
import random
from collections import namedtuple

from . import difficulty, drones, sled
from .audio import Silent
from .config import (ALARM_TIME, BASE_SPEED, CLOCK_MAX, GATE_SEGS, PAR_START, PAR_STEP, PAR_TOP, SPLIT_SHOW, BOOST_HW, AIM_DOWN, AIM_UP, BOOST_TIME, CRASH_BACK, CRASH_FRONT, CRASH_KEEP, CRASH_WIDTH, DRONE_HIT_R, FIRE_INTERVAL, INVINCIBLE_TIME,
                     DOOR_HEAR_NEAR, DOOR_OPEN_AT, DOOR_SLIDE, DRAW, BEAM_TIME, GUN_SPREAD, MUZZLE, LINE_TOL, PLAYER_D,
                     SEG, SPEED_CAP, START_TIME, VOYAGE_GATES,
                     DRONE_SPEED, RACE_MUSIC_DELAY, RACE_MUSIC_FADE, RING_AHEAD, RING_DRONES,
                     RING_WARDENS)
from .geometry import floor_limit, inside, lat_dist, wall_xy, wrap
from .track import Track
from .tutorial import COURSE, SKIP_FADE, SKIP_TO, TIPS, Tutorial

# steer: -1 .. 1, fire: bool, aim: -1 (lowered) .. 0 (along the slope) .. 1 (raised)
Controls = namedtuple("Controls", "steer fire aim", defaults=(0,))
IDLE = Controls(0, False)


BEAM_REACH = (DRAW - 2) * SEG   # how far ahead of the guns a beam can down a drone: the
                                # whole tube in view (world units)
# A beam glancing off a warden (or the sled crashing into one): a small white-blue flash.
JUMP_PAST = 3                   # developer mode's jump to a gate lands this many segments past it
SPARK = {"cols": ((255, 255, 255), (120, 190, 255)), "size": 0.5, "life": 0.2}


def cruise_speed(gates):
    """Cruising speed (world units a second) after that many gates."""
    return min(SPEED_CAP, BASE_SPEED + 4.0 * gates)


def pace(gates):
    """Voyage's pace for the run after that many gates, as a share of cruising speed."""
    return min(PAR_TOP, PAR_START + PAR_STEP * gates)


def run_time(gates):
    """Seconds Voyage's clock gives for the run to the next gate after that many gates: the
    run at its pace (see Game._gate_clock)."""
    return GATE_SEGS * SEG / (cruise_speed(gates) * pace(gates))


class Game:
    def __init__(self, seed=None, audio=None, course=None, start_seg=0):
        """course: a level (see level.py) to race to its finish line, instead of the endless
        random track; start_seg: the segment of it to start from (to try part of a level)."""
        self.seed = seed
        self.audio = audio or Silent()
        self.course = course
        self.start_seg = start_seg
        self.best_distance = 0.0    # Voyage: the furthest any race went (world units)...
        self.best_time = None       # ...a level: its fastest finish (seconds), None before one
        # "title", "brief" (on the start line), "play", "over" (out of time) or "finished"
        # (over a level's finish line)
        self.state = "title"
        self.tutorial = None
        self.reset()

    def reset(self):
        self.rng = random.Random(self.seed)
        if self.course:
            # A level: no tutorial, the clock running from the start, the level's own track.
            self.tutorial = Tutorial(())
            self.track = self.course.build()
        else:
            # The tutorial is for the first race only: once that is under way, later ones get none.
            self.tutorial = Tutorial(() if self.tutorial and self.tutorial.started else TIPS)
            # With a tutorial, the track starts on its fixed course; the random track comes after.
            self.track = Track(self.rng, COURSE if self.tutorial.tips else ())
        self.cam_z = 0.0
        sled.reset(self)        # the sled's own state: theta, speed, boost... (see sled.py)
        self.time_left = self.course.start_time if self.course else START_TIME
        self.race_t = 0.0       # seconds since the start (a level's finishing time)
        self.alarm_beat = None  # the sled's red blinks so far, while it rings (sled.alarm_beat)
        self.distance = 0.0     # world units travelled this race (skipping the tutorial adds none)
        self.level = 0
        self.beams = []
        self.effects = []
        self.spawned = []           # objects added by drones as they move (a hauler's mines)
        self.stars_taken = set()    # segments whose hint star has been picked up (it stays on the track)
        self.stars_got = 0          # this race's tally, shown bottom left: hint stars picked up,
        self.boosts_got = 0         # boost pads run over,
        self.drones_down = 0        # and drones shot down or rammed out of the way while boosting
        self.cooldown = 0.0
        self.aim = 0.0          # gun elevation off the track slope, -1 (low) .. 1 (high)
        self.view = None        # the Renderer that last drew this race (it sets it): beams hit
                                # what they are drawn over there
        self.shake = 0.0
        self.flash = 0.0
        self.msg = ("", 0.0)
        self.heading = 0.0
        self.dive = 0.0         # how far the track has tipped downhill lately (< 0: uphill)
        self.t = 0.0
        self.sparks = []
        self.gate_from = 0.0    # depth from which the run to the next gate counts: the last
                                # gate passed, or where the clock started
        self.gate_clock = self.time_left   # the clock then (before its bonus)...
        self.pace = None        # ...and the time the last gate gave for this run (Voyage; None
                                # before the first gate, as the clock's start is no gate)
        self.split = (0.0, 0.0) # seconds gained (> 0) or lost on the last run against the
                                # pace, and how long that stays on screen
        self.skipping = None    # seconds into skipping the tutorial, or None
        self.lap_t = None       # game time Voyage's last gate was passed (the victory lap began)
        self.blast_t = None     # game time the last gate was passed: its blast (Renderer._blast)
        self.door_sounds = []   # (channel, sound, depth) of each door sliding open within earshot
        if self.course and self.start_seg:
            self.cam_z = max(0.0, self.start_seg * SEG - PLAYER_D)
            self.prev_z = self.gate_from = self.sled_z
        self.music_at = None    # game time the race music is due (once the first door is passed)
        self.now_playing = None # the race music's tags, as it starts (see nowplaying.read_tags)...
        self.music_t = 0.0      # ...and the game clock then

    @property
    def veil(self):
        """How dark the screen is while skipping the tutorial: 0 .. 1 (black) .. 0."""
        if self.skipping is None:
            return 0.0
        return max(0.0, 1.0 - abs(self.skipping - SKIP_FADE) / SKIP_FADE)

    @property
    def can_skip(self):
        """True while the tutorial can be skipped (and is not being skipped already)."""
        return self.tutorial.can_skip and self.skipping is None

    def skip_tutorial(self):
        """Skip the tutorial, if it still can be: the screen fades to black, the racer
        jumps to just short of its door, and the screen fades back in."""
        if self.can_skip:
            self.skipping = 0.0

    def _skip_jump(self):
        """The jump under the black: on to the tutorial's last straight, centred, at speed."""
        self.tutorial.skip()
        self.cam_z = SKIP_TO * SEG - PLAYER_D
        self.prev_z = self.gate_from = self.sled_z
        self.theta = self.omega = self.roll = self.dive = self.flat = self.off_line = 0.0
        self.speed = max(self.speed, self.max_speed)
        self.beams, self.effects, self.sparks = [], [], []

    def jump_to_gate(self, n):
        """Developer mode: on to Voyage's gate n (0: the start), as if the n gates before had
        been passed, to try the drones and track of later gates. A new random track is built
        up to there, each gate's stretch at its own difficulty, and the sled set down just
        past gate n (at the start for 0), at cruising speed, the clock started afresh. The
        tutorial is over, and the race music starts if it isn't playing."""
        self.tutorial = Tutorial(())
        self.skipping = None
        tr = self.track = Track(self.rng)           # (each run at its own difficulty)
        self.level = n
        self.cam_z = (tr.gate_seg(n) + JUMP_PAST) * SEG - PLAYER_D if n else 0.0
        pz = self.prev_z = self.gate_from = self.sled_z
        tr.ensure(int(pz // SEG) + DRAW + 80, n)
        tr.objects = [o for o in tr.objects if o["z"] > pz]   # gate n and all before it: passed
        sled.reset(self)                            # engine back on, if time was up
        self.speed = self.max_speed
        self.beams, self.effects, self.sparks, self.spawned = [], [], [], []
        self.stars_taken = set()
        self.time_left = self.gate_clock = START_TIME
        self.pace, self.split, self.lap_t = None, (0.0, 0.0), None
        self.msg = ("ON TO GATE %d" % (n + 1), 2.0)   # the gate ahead: the planner's row
        if self.now_playing is None:
            self.music_at = self.t + RACE_MUSIC_DELAY

    def dev_packs(self):
        """Developer mode, Voyage: for each kind of drone in the run to the next gate (the plan
        has it there, or it came), (kind, packs the sled has reached, packs in the run)."""
        n, pz = self.level, self.sled_z
        met, total = {}, {}
        for kind, level, z in self.track.pack_log:
            if level == n:
                total[kind] = total.get(kind, 0) + 1
                met[kind] = met.get(kind, 0) + (z <= pz)
        return [(kind, met.get(kind, 0), total.get(kind, 0))
                for kind in difficulty.kinds() if kind in total or difficulty.level(kind, n) is not None]

    @property
    def gate_progress(self):
        """How far the racer has come from the last gate (or the clock's start) to the
        next one, 0 .. 1."""
        tr, pz = self.track, self.sled_z
        nxt = min((o["z"] for o in tr.objects if o["kind"] == "gate" and o["z"] > pz),
                  default=tr.next_gate * SEG)               # the next gate, placed or not yet
        return max(0.0, min(1.0, (pz - self.gate_from) / max(1e-6, nxt - self.gate_from)))

    @property
    def festive(self):
        """True once Voyage's last gate is passed: the victory lap, endless, with no drones and
        no clock, festive decorations all along, until Tab takes the racer back to the title."""
        return not self.course and self.level >= VOYAGE_GATES

    @property
    def alarm(self):
        """True while the alarm rings: a Voyage race with the clock running and ALARM_TIME
        seconds or less left on it, until it reaches zero (the sound in App, the sled
        blinking red in sled.draw)."""
        return (self.state == "play" and not self.course and not self.festive
                and self.tutorial.clock and 0 < self.time_left <= ALARM_TIME)

    @property
    def rush(self):
        return sled.rush(self)

    @property
    def view_rush(self):
        return sled.view_rush(self)

    @property
    def max_speed(self):
        return cruise_speed(self.level)

    @property
    def sled_z(self):
        return self.cam_z + PLAYER_D

    def autopilot(self):
        """Controls that steer for the fast line and keep firing (self-play and demos)."""
        aim = self.track.line(int(self.sled_z // SEG))
        return Controls(max(-1, min(1, wrap(aim - self.theta) * 2 - self.omega)), True)

    # -------------------------------------------------------------- update
    def update(self, dt, controls):
        self.t += dt
        self.race_t += dt
        if self.skipping is not None:
            jump = self.skipping < SKIP_FADE <= self.skipping + dt
            self.skipping += dt
            if jump:
                self._skip_jump()
            if self.skipping >= 2 * SKIP_FADE:
                self.skipping = None
        if self.engine_off:             # time is up: steering on, the guns quiet
            controls = controls._replace(fire=False)
        self.steer = controls.steer

        self._move(dt)
        pz = self.sled_z
        seg = int(pz // SEG)
        sled.steer(self, dt, controls.steer, pz, seg)
        self.aim = controls.aim         # at once: the guns tilt as Up / Down goes down, and back as it lifts
        self._shoot(dt, controls.fire, pz)
        self._objects(dt, pz)
        self._hint_stars(pz)
        self._effects(dt)

        self.shake = max(0.0, self.shake - dt)
        self.flash = max(0.0, self.flash - dt)
        self.msg = (self.msg[0], self.msg[1] - dt)
        self.split = (self.split[0], self.split[1] - dt)
        self._race_music(pz)
        clock = self.tutorial.clock
        gone = self.tutorial.update(dt, seg)
        came = self.tutorial.came
        if came and came.now:
            self._tutorial_event(came.now, pz)
        if gone and gone.then:
            self._tutorial_event(gone.then, pz)
        if self.tutorial.clock and not clock:   # the clock starts: so does the run to the next gate
            self.gate_from = pz
            self.gate_clock = self.time_left
        if self.tutorial.clock and not self.festive:   # held back by the tutorial, stopped for the
            self.time_left -= dt                          # victory lap
        sled.alarm_beat(self, dt)
        if self.time_left <= 0 and self.state == "play":
            self.time_left = 0.0
            if not self.engine_off:             # time up: the engine cuts out, the music fades
                sled.stop_engine(self)          # as the sled glides to a stop
                self.audio.stop_music(sled.COAST_TIME)
                self.now_playing = None         # the music is going: so is its panel
            self.msg = ("TIME UP", 1.0)
            if self.speed <= 0:                 # standing still: the race is over
                self.best_distance = max(self.best_distance, self.distance)
                self.state = "over"
                self.msg = ("", 0.0)            # the end screen says it, bigger

    def _race_music(self, pz):
        """The race music starts a little after the sled passes the race's first door (the
        tutorial's, in the first race); songs then follow each other (Audio.tick)."""
        if self.music_at is None:
            if self.course:                         # a level: soon after the start
                self.music_at = self.t + RACE_MUSIC_DELAY
            elif any(self.track.is_door(i) for i in range(int(self.prev_z // SEG) + 1, int(pz // SEG) + 1)):
                self.music_at = self.t + RACE_MUSIC_DELAY
        elif self.music_at <= self.t:
            self.music_at = float("inf")            # once only
            self.now_playing, self.music_t = self.audio.race_music(), self.t
        if self.now_playing is not None:            # the next song on: its panel comes up
            tags = self.audio.new_song()
            if tags is not None:
                self.now_playing, self.music_t = tags, self.t

    def _move(self, dt):
        """The sled on along the track (sled.move); the track built on ahead, and the doors
        back into the tube sliding open as it draws near."""
        tr = self.track
        sled.move(self, dt)
        pz = self.sled_z
        ahead = int(pz // SEG) + DRAW + 80
        if not self.course and self.level < VOYAGE_GATES:
            # Voyage: the whole run to the next gate is there, so its drones are known (the
            # developer HUD counts them)
            ahead = max(ahead, tr.gate_seg(self.level + 1) + 1)
        tr.ensure(ahead, self.level)
        for i in range(int((self.prev_z + DOOR_OPEN_AT) // SEG) + 1, int((pz + DOOR_OPEN_AT) // SEG) + 1):
            if tr.is_door(i):
                channel = self.audio.play("door")
                if channel:
                    self.door_sounds.append((channel, channel.get_sound(), i * SEG))
        self._door_volume(pz)

    def _door_volume(self, pz):
        """A door's slide is heard with the panels moving: at full volume while they slide
        open, then fading as the sled goes on, as a sound left behind would."""
        # Drop the slides that are over, even if their channel now plays something else.
        self.door_sounds = [(c, snd, z) for c, snd, z in self.door_sounds
                            if c.get_busy() and c.get_sound() is snd]
        for channel, _, z in self.door_sounds:
            since = max(0.0, DOOR_OPEN_AT - DOOR_SLIDE - (z - pz))   # gone on since it was open
            channel.set_volume(DOOR_HEAR_NEAR / (DOOR_HEAR_NEAR + since))

    def _shoot(self, dt, fire, pz):
        """Fire a volley of laser pulses when fire is set (once per Space press, see app.py;
        no sooner than FIRE_INTERVAL after the last): a beam from each gun that strikes at
        once, ending on the first drone in its way (see _beam_target), and glows for BEAM_TIME.
        The drones are where they are on screen."""
        self.cooldown -= dt
        for b in self.beams:
            b["age"] += dt
        self.beams = [b for b in self.beams if b["age"] < b["life"]]
        if fire and self.cooldown <= 0:
            self.cooldown = FIRE_INTERVAL
            z0 = pz + MUZZLE
            hit = set()             # drones this volley has already hit: the other beam goes
                                    # through them (a chain moves on to its next pod as it moves)
            for side in (-GUN_SPREAD, GUN_SPREAD):              # twin guns, side by side
                x, y = wall_xy(self.theta, side, 1.0, True, self.flat)
                vx, vy = self.free_aim(side, x, y)              # along the slope, Up / Down aim
                o = self._beam_target(x, y, vx, vy, z0, gone=hit)
                # The beam follows the guns while it glows: kept as its gun and its drift.
                self.beams.append({"side": side, "vx": vx, "vy": vy, "age": 0.0, "life": BEAM_TIME,
                                   "end": o and o["z"]})
                if o:
                    self._zap(o)
                    if not drones.armoured(o):                  # a warden stops both beams
                        hit.add(id(o))
            self.audio.play("shot")

    def _beam_at(self, x0, y0, vx, vy, z0, z):
        """Where a beam from (x0, y0) at depth z0 with drift (vx, vy) is at depth z, in the
        cross-section frame: its start, plus its drift over the distance, plus the track's
        turning under it (the same whatever the drift). Walls don't stop it."""
        tx, ty = self._drift(z0, z)
        k = (z - z0) / SEG
        return x0 + vx * k + tx, y0 + vy * k + ty

    def _drone_xy(self, o):
        """Drone o's middle in the cross-section frame, where it is now (as _objects places it)."""
        flat = self.track.open[int(o["z"] // SEG)]
        return wall_xy(o["a"], 0.0, drones.height(o), True, 1.0 if flat else 0.0)

    def beam_can_hit(self, o):
        """Whether the guns, as aimed now, can hit drone o: beams aimed up (the Down key) hit
        only flying drones, straight ones (level, or lowered with Up) only those on the ground
        or a wall. A beam goes past the others as if they were not there."""
        return drones.flying(o) == (self.aim > 0)

    def _beam_target(self, x0, y0, vx, vy, z0, gone=()):
        """The first drone a beam from (x0, y0) at depth z0 with drift (vx, vy) meets (a
        warden too, which it glances off); None if it meets none. Drones whose ids are in gone
        are skipped, and so are those the guns can't hit as aimed (see beam_can_hit).

        Once the race is drawn, a beam hits what it is drawn over on screen, whatever the
        depths say (Renderer.beam_target). Undrawn (no view yet), it meets a drone whose middle
        it passes within the hit radius of, within BEAM_REACH."""
        if self.view is not None and self.view.game is self:
            return self.view.beam_target(x0, y0, vx, vy, z0, gone)
        end = min(z0 + BEAM_REACH, (len(self.track.open) - 1) * SEG)
        best = None
        for o in self.track.objects:
            z = o["z"]
            if (o["kind"] != "drone" or not z0 < z < end or (best and z >= best["z"])
                    or id(o) in gone or not drones.shootable(o) or not self.beam_can_hit(o)):
                continue
            bx, by = self._beam_at(x0, y0, vx, vy, z0, z)
            ox, oy = self._drone_xy(o)
            if math.hypot(bx - ox, by - oy) < DRONE_HIT_R + drones.reach(o):
                best = o
        return best

    def _zap(self, o):
        """Drone o hit by a beam: downed (or a piece of it), or, a warden, sparks."""
        z, high = o["z"], drones.height(o)
        if drones.armoured(o):                              # it glances off
            o["struck"] = self.t                            # (its look may show where)
            self.effects.append({"z": z, "a": o["a"], "age": 0.0, "h": high, **SPARK})
            self.audio.play("spark")
            return
        self.effects.append({"z": z, "a": o["a"], "age": 0.0, "h": high})
        self.audio.play("boom")
        if drones.hit(o):                                   # downed (or only a piece of it)
            self.track.objects.remove(o)
            self.drones_down += 1

    def free_aim(self, side, x, y):
        """Drift (vx, vy) of a beam from the gun at side (at x, y):
        along the slope, raised or lowered by the Up / Down aim, each way up to its own angle.
        Beams are straight: in a bend or on a slope the tunnel turns away from them.

        "Along the slope" turns smoothly from one segment's heading to the next's as the guns
        cross it (frac of curv / pitch, as the camera turns: Renderer._centre_line), so a beam
        doesn't swing in steps each time the guns pass a ring."""
        ux, uy = wall_xy(self.theta, side, 2.0, True, self.flat)
        ux, uy = ux - x, uy - y                                    # one unit up, for the sled
        most = AIM_UP if self.aim > 0 else AIM_DOWN                # full aim's angle that way
        lift = self.aim * math.tan(math.radians(most)) * SEG       # sideways drift per segment
        z0 = self.sled_z + MUZZLE
        s = int(z0 // SEG)
        frac = z0 / SEG - s                                        # how far across its segment
        return ux * lift + frac * self.track.curv[s], uy * lift + frac * self.track.pitch[s]

    def _drift(self, z0, z1):
        """How far a straight line (a beam) with no drift from z0 moves off its start in the
        cross-section frame by z1 (the track turning under it), as _fly moves a point."""
        tr = self.track
        x = y = vx = vy = 0.0
        z = z0
        while z < z1:
            s = int(z // SEG)
            nxt = min(z1, (s + 1) * SEG)
            x += vx * (nxt - z) / SEG
            y += vy * (nxt - z) / SEG
            z = nxt
            if z >= (s + 1) * SEG:
                vx -= tr.curv[s]
                vy -= tr.pitch[s]
        return x, y

    def volley_hits(self):
        """The drones a volley fired now would down, as ids: each gun's beam downs the first
        drone it meets (as _shoot fires them, the second gun's past what the first downed); a
        warden stops it."""
        z0 = self.sled_z + MUZZLE
        hits = set()
        for side in (-GUN_SPREAD, GUN_SPREAD):
            x, y = wall_xy(self.theta, side, 1.0, True, self.flat)
            o = self._beam_target(x, y, *self.free_aim(side, x, y), z0, gone=hits)
            if o and not drones.armoured(o):
                hits.add(id(o))
        return hits

    def _fly(self, b, dz):
        """Move point b ({z, x, y, vx, vy, life}) dz along a straight line, so it does not
        follow the bends (the aim tuner traces beams with it, to see where they leave the tube).

        It lives in the cross-section frame, which turns with the track: x, y is the offset
        from the tube centre and vx, vy its drift per segment. At each ring the track turns by
        curv / pitch, so the straight line drifts that much the other way. Outside the tube
        (past a wall or the floor), its life is set to 0.
        """
        tr = self.track
        z, end = b["z"], b["z"] + dz
        while z < end:
            s = int(z // SEG)
            nxt = min(end, (s + 1) * SEG)
            f = (nxt - z) / SEG
            b["x"] += b["vx"] * f
            b["y"] += b["vy"] * f
            z = nxt
            if z >= (s + 1) * SEG:
                b["vx"] -= tr.curv[s]
                b["vy"] -= tr.pitch[s]
        b["z"] = end
        if not inside(b["x"], b["y"], tr.open[int(end // SEG)]):
            b["life"] = 0

    def _tutorial_event(self, name, pz):
        """What a tutorial tip sets off as it goes."""
        z = pz + RING_AHEAD
        ring = [2 * math.pi * k / RING_DRONES for k in range(RING_DRONES)]   # from the floor's middle
        if name == "drone_ring":
            # Drones evenly round the tube, too close together to slip between: the only
            # way through is to shoot one. They hang still, so the racer rushes at them.
            for a in ring:
                self.track.objects.append({"kind": "drone", "z": z, "v": 0.0, "a0": a, "a": 0.0,
                                           "amp": 0.0, "w": 0.0, "ph": 0.0})
        elif name == "hauler":
            # A hauler, ahead in the racer's lane, flying high: only shots aimed up (the Down
            # key) reach it. It drops no mine here: the lesson is the aim. (Its own rng, not
            # the race's, which the track draws on.)
            self.track.objects.append(drones.new("hauler", z, random.Random(0), a0=self.theta,
                                                 a=self.theta, mine=False))
        elif name == "boost_ring":
            # Boost pads evenly round the tube, too close together to miss. Spaced from the
            # floor's middle, none of them straddles a corner between floor and wall. Just
            # past them, a ring of wardens hanging still, as close together: no way round
            # them, nor through them by shooting; the boost takes the racer through unharmed.
            for a in ring:
                self.track.objects.append({"kind": "boost", "z": z, "a": a})
                self.track.objects.append(drones.new("warden", z + RING_WARDENS, random.Random(0), a0=a, a=a,
                                                     amp=0.0, w=0.0, ph=0.0, v=0.0))

    def _objects(self, dt, pz):
        """Drones, boost pads and gates: movement, hits and pick-ups."""
        tr = self.track
        keep = []
        for o in tr.objects:
            z, kind = o["z"], o["kind"]
            if z < self.cam_z - 20:
                continue
            alive = True
            flat = kind != "gate" and tr.open[int(z // SEG)]
            if kind == "drone":
                if not drones.move(o, self, dt, pz):        # a type with moves of its own, or:
                    if z - pz < 320:
                        o["z"] = z + o.get("v", DRONE_SPEED) * self.max_speed * dt
                    o["a"] = o["a0"] + o["amp"] * math.sin(self.t * o["w"] + o["ph"])
                if o.get("gone"):                           # left the track (not downed)
                    continue
                z = o["z"]
                flat = tr.open[int(z // SEG)]
                if drones.harmless(o):
                    keep.append(o)
                    continue
                armoured = drones.armoured(o)
                reach = drones.reach(o)                     # bigger than a wisp: hit further out
                high = drones.height(o)
                if flat:
                    lim = floor_limit(1.0, tr.hw_at(z))
                    o["a"] = max(-lim, min(lim, o["a"]))
                if (alive and high < drones.CRASH_HIGH and -CRASH_BACK < z - pz < CRASH_FRONT
                        and lat_dist(o["a"], self.theta, flat) < CRASH_WIDTH + reach):
                    if armoured:                        # nothing downs it: the sled goes through
                        drones.hit(o)                   # (it is then harmless until left behind)
                        if self.invincible <= 0:        # ...unharmed only while boosting
                            sled.crash(self, CRASH_KEEP)
                            self.effects.append({"z": z, "a": o["a"], "age": 0.0, "h": high, **SPARK})
                    elif self.invincible > 0:             # rammed out of the way: counts as downed
                        self.shake = max(self.shake, 0.15)
                        self.audio.play("boom")
                        if drones.hit(o):
                            alive = False
                            self.drones_down += 1
                    else:
                        sled.crash(self, CRASH_KEEP)
                        alive = not drones.hit(o)
                    self.effects.append({"z": z, "a": o["a"], "age": 0.0})
            elif kind == "boost":
                if not self.engine_off and z <= pz <= z + 10 and lat_dist(o["a"], self.theta, flat) < BOOST_HW + 1.0:
                    if self.boost < BOOST_TIME - 0.6:       # not while still on the same pad
                        self.chain = self.chain + 1 if self.boost > 0 else 1
                        self.audio.play("boost")
                        self.boosts_got += 1
                        # The exhaust bursts: an explosion ring that rides along on the nozzle.
                        self.effects.append({"z": pz - 1.5, "a": self.theta, "age": 0.0,
                                             "follow": -1.5, "drift": 4.0, "h": 0.55, "size": 1.5, "life": 0.22,
                                             "cols": ((230, 255, 240), (40, 255, 130))})
                    self.boost = BOOST_TIME
                    self.invincible = max(self.invincible, INVINCIBLE_TIME)
            elif kind == "gate":
                if self.prev_z < z <= pz:
                    alive = False
                    self.level += 1
                    self.gate_from = z
                    if self.engine_off:             # gliding after time up, but it reached a
                        self._rescue()              # gate: the race goes on
                    self.blast_t = self.t           # a blast as it is crossed
                    if self.festive:                # Voyage's last gate: the victory lap
                        self._last_gate()
                    elif self.course:                 # a level keeps the old, generous rule
                        bonus = max(11.0, 16.0 - 0.6 * self.level)
                        self.time_left += bonus
                        self.msg = ("GATE %d   +%d s" % (self.level, bonus), 2.0)
                    else:
                        self._gate_clock()
                    self.audio.play("gate")
            elif kind == "finish":
                if self.prev_z < z <= pz and self.state == "play" and not self.engine_off:
                    self._finish()                  # (gliding over it, time up: too late)
            if alive:
                keep.append(o)
        tr.objects = keep + self.spawned
        self.spawned = []
        if self.festive:
            self._vanish()

    def _rescue(self):
        """Time was up, but the sled glided on through a gate: the engine comes back on, the
        music too (the next song, as the last one faded out), the TIME UP message goes, and
        the gate gives its time as usual (see _objects)."""
        sled.restart_engine(self)
        self.msg = ("", 0.0)
        if self.music_at == float("inf"):       # the race music had started: it plays again
            self.now_playing, self.music_t = self.audio.race_music(), self.t

    def _gate_clock(self):
        """A gate passed in Voyage (self.level already counts it): the clock gets the time the
        next run takes at the pace, up to CLOCK_MAX; the gain or loss on the run just done
        against the pace is put up under the gate message."""
        if self.pace is not None:
            self.split = (self.pace - (self.gate_clock - self.time_left), SPLIT_SHOW)
        bonus = run_time(self.level)
        self.time_left = min(CLOCK_MAX, self.time_left + bonus)
        self.gate_clock, self.pace = self.time_left, bonus
        self.msg = ("GATE %d   +%.1f s" % (self.level, bonus), 2.0)

    def _last_gate(self):
        """Voyage's last gate passed: the clock stops (see update), and the drones still about
        vanish (see _vanish); none come after it."""
        self.lap_t = self.t     # the HUD's "You made it !" fades in from now
        self.msg = ("", 0.0)
        self.split = (0.0, 0.0)

    def _vanish(self):
        """The victory lap: any drone left on the track vanishes in a burst of colour."""
        tr = self.track
        for o in tr.objects:
            if o["kind"] == "drone":
                self.effects.append({"z": o["z"], "a": o["a"], "age": 0.0, "h": drones.height(o),
                                     "size": 1.5, "life": 0.8, "cols": ((255, 255, 255), (255, 80, 200))})
        tr.objects = [o for o in tr.objects if o["kind"] != "drone"]

    def _finish(self):
        """Over a level's finish line: the time it took is what counts."""
        if self.best_time is None or self.race_t < self.best_time:
            self.best_time = self.race_t
        self.state = "finished"
        self.audio.play("gate")
        self.audio.stop_music(RACE_MUSIC_FADE)
        self.now_playing = None

    def _hint_stars(self, pz):
        """Ride through a hint star (on the fast line) to pick it up."""
        tr = self.track
        for i in range(int(self.prev_z // SEG) + 1, int(pz // SEG) + 1):
            if (tr.has_star(i) and i not in self.stars_taken
                    and lat_dist(self.theta, tr.line(i), tr.open[i]) < LINE_TOL):
                self.stars_taken.add(i)
                self.stars_got += 1
                self.audio.play("star")

    def _effects(self, dt):
        """Age explosions and sparks; bursts that follow the sled stay on it."""
        for e in self.effects:
            e["age"] += dt
            if "follow" in e:                       # ...sliding back off the sled by drift
                back = e.get("drift", 0.0) * e["age"] / e.get("life", 0.45)
                e["z"], e["a"] = self.sled_z + e["follow"] - back, self.theta
        self.effects = [e for e in self.effects if e["age"] < e.get("life", 0.45)]
        for p in self.sparks:
            p["age"] += dt
            p["z"] += p["vz"] * dt
            p["x"] += p["vx"] * dt
            p["vh"] -= 30.0 * dt
            p["h"] = max(0.0, p["h"] + p["vh"] * dt)
        self.sparks = [p for p in self.sparks if p["age"] < p["life"]]

    # ------------------------------------------------------------- events
