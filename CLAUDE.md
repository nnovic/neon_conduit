# Neon Conduit

A neon tunnel racer in Python with pygame-ce (2.5.8), drawn by its own software 3D renderer
(no OpenGL). `python3 play.py` plays it; `python3 edit_patterns.py` and `python3 edit_level.py`
open the tunnel-pattern and level editors. See README.md for controls, options and the layout.

## Workflow

- **Commit only when asked** ("commit"), and **push only when asked** ("commit and push").
  Never commit on your own after finishing a change: report, then wait.
- Stage only the files of the change you made. Leave the user's own unrelated edits
  (e.g. in play.py) out of the commit unless asked.
- Commit messages: one imperative subject line saying what changes for the player
  ("Start the race music a second after passing the race's first door"), optionally a short
  body, then the Co-Authored-By trailer.
- **Never commit `neon_conduit/music/`**: its files are not licensed for distribution. It is
  git-ignored; keep it that way.
- Any third-party asset (music, sound, font, image) gets an entry in CREDITS.md (title,
  author, where it is used, file, source, license, any conversion), and the title screen's
  credits banner (`CREDITS_LINE` in hud.py) if it is music or a font.
- New features, keys and command-line options go in README.md; refresh the screenshots in
  docs/ when a screen changes noticeably.

## Testing

There is no test suite: check changes by running the game headless.
- `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 -m neon_conduit --frames 600 --screenshot out.png`
  self-plays with the autopilot (`Game.autopilot()`) and saves the last frame; look at it.
- To test menus and editors, build `App` / `LevelEditor` in a script, post pygame key and
  mouse events, and draw frames (the level editor has `run(frames, screenshot, script)`).
- Keep scratch screenshots and scripts out of the repo.
- Say plainly what was only tested headless and not in a real window.

## Code conventions

- Tunable numbers are named constants with a comment saying what they mean and in which
  unit: in config.py when shared, otherwise at the top of their module.
- Comments and docstrings in plain English, explaining why and what the player sees.
- Performance matters: it is a software renderer at 60 fps. Watch frame time with F3 / `--fps`
  and prefer cheap drawing (shared projections, cached surfaces) over per-pixel effects.
- Angles round the tube: 0 = middle of the floor, positive = towards the right wall,
  ±π = ceiling. Bend > 0 turns right, slope > 0 climbs.

## Game design decisions

These were settled with the user; don't change them without asking.

### Title and modes
- The title screen has a waving chequered flag, a wireframe tunnel in a dark band, the title
  in Russo One with a neon gradient, a game-mode menu above a scrolling credits banner, and
  "Hero Immortal" playing.
- Game modes are listed in `MODES` (app.py), chosen with Left / Right, started with Enter.
  **Challenge** comes first and is selected by default, but is greyed out ("Coming soon",
  Enter does nothing) until it is implemented. **Voyage** (the only playable mode so far) is
  the endless, randomly generated track with the tutorial on the first race. A new mode needs
  its entry in `MODES` (name, description, playable or not) and its own start code.

### Track and race
- Every race starts on a long straight in the "original" pattern; the tutorial runs until a
  door into the real game, and Tab skips it (with a fade) until that door is in view.
- At least `TUNNEL_MIN` (100) segments of tube between two outdoor runs; outdoor runs are
  ground-level or in the air, and their doors sit in a bulkhead.
- The sled is invincible while it boosts.
- A Voyage has `VOYAGE_GATES` (100) gates. Past the last one it goes on as an endless victory
  lap: no drones (none placed, any left vanish), no hint stars, no boost pads, no clock;
  a large "You made it !" caption, "Press TAB to return to the main menu" in the clock's
  place; short sections and outdoor runs often (`LAP_*` in config.py, overriding
  `TUNNEL_MIN`); festive decorations (festive.py): fireworks over ground runs, an aurora
  over air runs, coloured lightbulbs on the tunnel walls. tools/play_festive.py plays a
  Voyage cut to 1 gate, to try it.
- When time is up the engine cuts out (no hum, no flames, boost and shield gone) and the
  sled glides to a stop, gently, in `COAST_TIME` (sled.py); steering on, guns off, boost
  pads no use. A gate crossed while gliding saves the race: the engine restarts, the music
  comes back (the next song), and the gate gives its time as usual. The race is over
  (TIME UP) only once the sled stands still.

### No score
- There is no score system: no points anywhere. A Voyage race is measured by its distance
  (in metres, shown on "TIME UP" with the best distance), a level by its finishing time.

### Music and HUD
- The race music comes from `neon_conduit/music/`: its files are listed once at start-up and
  shuffled, then played in that order, one after the other, round and round (no song again
  before all have played; the next race goes on where the last stopped). In Voyage it starts
  1 s after the first door (the end of the tutorial); in a level, 1 s after the start.
- As a song starts, a panel bottom-left, about the speedometer's size, shows its title in
  quotation marks (big), artist (medium), and album + release date (small). It comes back
  every minute while the song plays. No border, except an orange outline the first time it
  shows for each song.
- The same corner holds the tally when no song panel is up: stars, boosts and drones downed,
  each a count beside a picture (no words). The song panel drops in from above and pushes
  the tally down off the screen, and the other way round as it goes.

### Guns
- The twin guns fire laser pulses, not bullets: each volley is two straight beams that strike
  at once (no travel time), drawn from the guns out to their vanishing point, each ending on
  the first drone it meets (a warden stops it with sparks). Walls don't stop a beam.
- A beam hits what it is *drawn over* on screen (the nearest such drone), whatever the depths
  say: the rules of physics are bent on purpose.
- Straight beams (level, or lowered with Up) hit only drones on the ground or walls; beams
  aimed up (Down held) hit only flying drones (`FLYING = True` in their module: the hauler).
  A beam passes the drones it can't hit as if they were not there.

### Drones
- It is a race first, not a shooter: drones must never swamp it. On the random track the
  Voyage plan sets exactly how many packs of each kind come between two gates, spread evenly
  along the run (this replaced the rule keeping other drones 110 segments clear of a pack).
- Drones can come in packs, each kind with patterns of its own (`PACKS` in its module), shown
  in the drone viewer, picked at random by the random track and chosen in levels.
- DRONES.md holds the drone guidelines (fairness, beams, crashes, each kind, adding one):
  keep it up to date when a drone changes.
- Neon Conduit has drones, not "enemies". Each kind of drone is a module of its own in
  `neon_conduit/drones/` (when the random track brings it, its set-up, moves and look; the
  interface is described in `drones/__init__.py`), registered in `TYPES` there. Beams
  and crashes are shared (`Game._shoot`, `Game._objects`). A boost lets the sled ram through
  any drone unharmed.
- Kinds: **wisp** (the basic one, met from the front, 1 shot; on the random track it comes
  swaying (main pattern) or straight (alternate, 0 % where a level doesn't say: on one line,
  coming at the sled fast; close in front of it, it slows down on screen, stops, backs away
  for a moment, then comes on fast again: all as seen from the sled; a level sets its change
  time, the same both ways); a swaying wisp swings up to its level's `swing`, in percent of the width: a road's between its kerbs, a
  tube's whole way round, measured along the surface, 0 % a straight line; and at most its
  `swing_speed`, swings a minute: each wisp draws its own up to both; the tutorial's don't
  swing; a level's aggressive chance makes it an angry wasp, red, darting towards the
  sled's line to get in its way, buzzing between darts, no new dart in the
  last 0.6 s before the sled reaches it), **stinger** (overtakes from
  behind, unable to crash into the sled until it has gone past, though shots can down it
  any time; then cuts across ahead, 1 shot; in packs (never alone on the random track; a level may place one alone): a ring round the tube,
  all at once or one after the other 0.4 s apart, each holding its place in the ring and
  turning round to face the sled; a ring may have a gap (one place left empty,
  a level's `gap` places from the sled's line, either side, 1 to half the ring, 0: none) and stingers may be aggressive (red, homing in on the sled once turned round,
  at most `HOME_RATE`, slower than the sled swerves)) and **chain** (3 linked pods in a
  line, flying straight forward on one line of the wall, no sway; 1 shot each, nearest
  first; or, its alternate pattern, a train that scatters: met coupled, it uncouples about
  1.6 s before the sled would reach it, its wagons fanning out to lines of their own (spread
  within its max angle, or across a road), noses turned into the swerve, settled 0.9 s
  before the sled comes; each wagon then a drone of its own; a train may be aggressive
  (a level's chance; red from the start): about 1.3 s before the sled reaches it, it turns
  90° round its middle wagon, its wagons side by side across the track, a wall to steer
  round, shoot a hole in or boost through; in a tunnel it is on the middle of the floor
  (0°) or a side wall (±90°), at most 3 wagons; in the open, at most as
  many as fit across the road), **warden** (can't be shot: shots spark off it; dodge it, or boost through it
  unharmed; it stays, harmless once met; it creeps forward on one line, no
  sway unless aggressive; main pattern: alone; alternate, 0 % where a level
  doesn't say: a pair, a second warden on its left or right, with room for the sled to fly
  in between; on a narrow road, never side by side but one ahead of the other, on opposite
  sides, so that the sled slaloms through; a level's aggressive
  chance makes it sway, a pair as one, with no change of look; in a slalom the two change
  sides at the same time instead, settled 0.6 s before the sled reaches the first: late, to
  test the reflexes) and **hauler** (flies high, in a straight line (it doesn't follow the sled):
  aim up with the Down key, 1 shot; keeps ahead and drops a single **mine**, which falls
  straight down, staying right below the hauler until it lands, close to the
  sled (dropped 20 units ahead: only once the hauler is well within firing range, even in a
  bend, so that it can be shot down before), then brakes to a stop in 0.7 s (so that, seen from the sled, it starts
  coming slowly, then faster), 1 shot, that crashes the sled; it matches the sled's speed so it
  always comes at the same slow pace in front of it, whatever the sled's speed; a level can give it up to 5 mines: it
  then keeps its distance and drops one every 0.6 s; once its last mine has landed, it rushes at the sled, faster and
  faster, and passes over it; main pattern: met from the front; alternate, 0 % where a level
  doesn't say: it comes from behind, overtaking high over the sled, drops its mines just ahead
  and goes back over it to where it came from; aggressive (a level's chance): its mines are red
  and thrown straight at where the sled is at that moment, reaching it in 0.78 s, one every 0.9 s, no homing).

### Drone difficulty
- On the random track (Voyage), packs follow each drone kind's difficulty levels, saved in
  `neon_conduit/difficulty.json` (difficulty.py). Every kind the random track brings has
  them; all have patterns (only a stinger's levels have
  a spacing: a wisp comes alone, a chain's pack is its wagons, a warden's one or two), its levels are
  a lone drone (with the kind's extras: a wisp's swing, swing speed, change time and
  aggressive chance; a chain's number of pods, 1 to 8, and its max angle,
  how high up a tube's wall its line may be, 0-90° (0°: along the bottom; on roads it
  has no effect, a chain goes anywhere across), and its aggressive chance (a wall);
  a warden's aggressive chance; a hauler's number of mines, 1 to 5, and aggressive chance).
  `edit_drones.py` defines what each level is (each kind that comes in packs has exactly
  one main and one alternate pattern, `MAIN_PACK` / `ALT_PACK`; a level sets the alternate's
  chance, 0-100 %; shared by both, its spacing:
  metres between drones, the count worked out where the pack forms, so packs suit narrow
  roads as well as tubes; the kind's `EXTRAS`: stinger `gap` a number of places, `aggressive` a chance in percent), with no
  gate. `edit_voyage.py`, a calendar (a column per drone, gates 1-100 down the page, blocks
  of levels to drag), plans which level comes on which gates: a level can be used on several
  spans; where no block is, that drone doesn't come at all (it replaces UNLOCK's gate).
  Each block has a number of packs, 1 to 20 (shown as a strip that wide, 2 for a new
  block): exactly how many packs of that drone the run to each of its gates brings, all the
  run's packs shuffled and spread evenly along it (`Track._plan_run`). Row N is the run up to gate N. Each editor saves only its own part of the file.
  Hand-made levels place their packs as they are.

### Boost view effect
- Above cruising speed (~400) the view widens (focal) and bends (perspective warp), eased in
  and out with the boost, scaled by the chain of boosts: barely noticeable for one, very
  noticeable for three or more.
- **No pixelation**: tried and dropped for good.

### Levels (finite courses)
- Levels are JSON files in levels/ (format documented in level.py): sections of tube,
  ground or air track with length, bend, slope, width and pattern / theme, plus objects, and a
  finish line. They are raced with `--level FILE [--from SEG]`, without the tutorial; the finish
  screen shows the time taken and the best time.
- Object types (boost, drone, stinger, gate, and future obstacles) are entries in
  `OBJECT_KINDS` (level.py); a new one also needs its behaviour in `Game._objects` and its
  look in `Renderer._object`, or for a drone, its module in `drones/`.
- The level editor shows the course as a map (sections, bend and slope curves, the tube
  unrolled, the ruler) with a live 3D preview; P races the level as it stands.
