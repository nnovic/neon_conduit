# Drones

How the drones of Neon Conduit behave, and the rules every kind follows. It is a reference
for designing new kinds and tuning existing ones. The code is in `neon_conduit/drones/`. Each
kind's module holds its own numbers, and `tools/drone_viewer.py` shows any kind in the tube or
in the open.

## Shared rules

### Fairness
- **A drone can't crash into the sled unless the player could see it coming.** A drone that
  comes from behind can't collide with the sled, even if they touch, until it has gone past
  and is in front of the player. Only then does it become dangerous.
- **A drone is never met by surprise.** It is drawn and in reach of the guns for long enough
  to be shot or steered round: a hauler drops its mine only once it is well within firing
  range itself (`DROP_AT`, 20 units ahead), and the mine, in plain sight under it until then,
  takes about 0.7 s to reach the sled.
- **Shots are always welcome.** As soon as a drone is in play and drawn in front of the
  guns, the beams can down it, whatever it is doing (a stinger still overtaking included).
  It can't be shot only while it isn't there yet (a stinger waiting for the sled) or when
  it is armoured (the warden).

### Beams
- Each volley is two straight laser beams that strike at once (no travel time). Each beam
  ends on the first drone it meets. Walls don't stop beams.
- A beam hits what it is **drawn over** on screen (the nearest such drone), whatever the
  depths say. The rules of physics are bent on purpose.
- Straight beams (level, or lowered with Up) hit only drones on the ground or walls. Beams
  aimed up (Down held) hit only flying drones (`FLYING = True`). A beam passes through the
  drones it can't hit as if they weren't there.
- An armoured drone (`ARMOURED = True`) stops the beam with sparks and isn't harmed.

### Crashes
- Crashing into a drone costs speed: the sled keeps `CRASH_KEEP` (20 %) of it. The drone is
  downed by the crash (or loses the piece that was hit). An armoured one stays, harmless
  from then on.
- The crash zone reaches `CRASH_BACK` behind the sled, `CRASH_FRONT` ahead and `CRASH_WIDTH`
  to either side along the wall. A wider drone (`HALF_W`) reaches that much further.
- A drone flying higher than `CRASH_HIGH` above the surface passes over the sled: it can't
  crash into it.
- **A boost makes the sled invincible**: it rams through any drone unharmed. A rammed drone
  counts as downed, except an armoured one, which stays (harmless).

### Look
- Each kind has a colour and shape of its own, readable at a glance in any tunnel pattern
  or outdoor theme. Each casts a see-through shadow on the surface under it.
- The warden, which can't be shot, says so in its look: a thick slab of armour, silvery
  white where the others are coloured; a shot sends a ripple of light over its plate (the
  game sets `o["struck"]`), and its rim goes dull grey once it is met.
- "Drones", never "enemies", in the game, code and docs.
- A downed drone counts in the tally (bottom-left corner). There is no score.

## The kinds

In **bold**, what each difficulty level sets (`edit_drones.py`).

| Kind | Where | Pack | Standard move | Alternate move | Aggressive | Crash |
|---|---|---|---|---|---|---|
| **wisp** | ahead, on the floor or low on the walls; on a road, between its kerbs | alone | met from the front, swaying from side to side, up to its **swing** and **swing speed** | met from the front on one line, coming fast; close in front of the sled it slows down on screen, stops, backs away for a moment, then comes on fast again (each change taking its **change time**) | darts like an angry wasp towards the sled's line, to get in its way, buzzing as it hovers between darts; none once the sled is about to reach it | yes |
| **stinger** | behind, then ahead: a ring round the tube, or across a road | a ring, as many as its **spacing** fits, with or without a **gap** | the ring overtakes from behind all at once, then each turns round to face the sled | the same ring, overtaking one after the other | once turned round, it steers for the sled, slower than the sled swerves | once it has gone past |
| **chain** | ahead, on one line: in a tube, no higher than its **max angle**; on a road, anywhere across | its wagons, 1 to 8 (**pods**) | a train flying straight on | the train scatters ahead, its wagons fanning out to lines of their own | a train turns a quarter round its middle wagon ahead of the sled, its wagons side by side across the track: a wall, in a tube on the floor's middle or a side wall, at most 3 wagons; on a road, as many as fit across it | yes, per wagon |
| **warden** | ahead, on the floor or low on the walls | alone, or a pair | creeps forward on one line, no sway | a second warden beside the first, on its left or its right, with room for the sled to fly in between; on a narrow road, one ahead of the other, on opposite sides, to slalom through | sways slowly from side to side, a pair as one; in a slalom, the two change sides at the same time, again and again, until the sled is close. It looks the same as a calm one (no red) | once; then harmless (each of a pair on its own) |
| **hauler** | ahead (or behind, then ahead), flying high | alone | flies in a straight line just ahead of the sled, drops one mine (or more: **1 to 5**, one by one, keeping its distance), then rushes at the sled and passes over it | overtakes from behind, high over the sled, slows down just ahead of it, drops its mines there, then goes back over it to where it came from | its mines are red, and thrown straight at where the sled is as each leaves the clamps (no homing: swerve) | no: too high |
| **mine** | on the surface, just ahead of the sled where a hauler drops it (or where a level sets it) | — (not on its own) | falls straight down, staying below its hauler, then slides to a stop (seen from the sled, it starts coming slowly) | — | — | yes |

## Packs

A kind of drone can come in packs, in patterns of its own (`PACKS` in its module). A kind
that comes in packs has exactly **one main pattern and one alternate** (`MAIN_PACK`,
`ALT_PACK`), no more, no less: the game refuses to start otherwise. The random track brings
the alternate with the chance its difficulty level gives (where no level says, `ALT_ODDS`),
else the main one; a hand-made level chooses any pattern (the object's `pack` setting); the
drone viewer lists them under the kind (P to pick).
Each member of a pack is a drone of its own: shot, rammed or crashed into alone.

Neon Conduit is a race first: a pack must never be one more thing among many. On the random
track, the Voyage plan sets exactly how many packs of each kind come in the run between two
gates, and they are spread evenly along it (below), so keep the counts low enough to leave
room: a pack takes about 3 to 5 s to overtake, hold ahead and be passed, some 110 segments
at cruising speed, and a run is 425.

| Kind | Pattern | What the player sees | Random track |
|---|---|---|---|
| **wisp** | single | one wisp alone, swaying as a hand-made level or the tutorial sets it (and the drone viewer) | never |
| | sway | a lone wisp swaying from side to side, up to its **swing** and **swing speed** (below), as wisps always came | main |
| | straight | a lone wisp on one line, coming at the sled fast: it flies slowly itself (`STRAIGHT_SPEED`, a tenth of the top speed, where other drones fly at half). Close in front of the sled it speeds up past the sled's speed, so that on screen it slows down, stops (`HOLD_AHEAD`, 30 units in front of the sled: a third of a second at cruising speed) and backs away, up to `BACK_SPEED` (45 units a second), then the other way round: it stops backing away and comes at the sled fast again, back to its own speed (from 30 units it backs away to about 65). All in one smooth dip of how fast it seems to come (a sine squared: no jolt anywhere, easing in and out), twice its level's **change time** long, laid over how fast the sled comes at it at any moment; it starts just so as to stop there | alternate (0 % where a level doesn't say) |
| **stinger** | single | one stinger alone (hand-made levels and the drone viewer only) | never |
| | ring | a number of stingers (see below) evenly round the tube, one on the sled's line (as it was when the pack set off), overtaking all at once; each keeps its place in the ring instead of cutting across, turns round there to face the sled and slows down: a ring to shoot or slip between. On an outdoor run they spread across the floor instead | main |
| | ring in turn | the same ring, the stingers setting off one after the other, 0.4 s apart, going round the ring | alternate |
| **chain** | single | one chain alone, its wagons coupled (hand-made levels and the drone viewer only) | never |
| | train | the same: its wagons coupled, one behind the other on one line | main |
| | scatter | a train that, met coupled, uncouples when the sled would reach it in `SPLIT_LEAD` (1.6 s), its wagons fanning out over `SPLIT_TIME` (0.7 s) to lines of their own, spread evenly within its level's max angle (across a road: over its whole width), shuffled, each turning its nose into its swerve, the room between them growing; settled 0.9 s before the sled comes, then flying straight on. Each wagon is a one-wagon chain, shot or crashed into on its own line | alternate |
| | wall | an aggressive train, drawn red from the start: when the sled would reach its middle wagon in `WALL_LEAD` (1.3 s), it turns a quarter (`WALL_TURN`) round that wagon over `WALL_TIME` (0.7 s), a wall 0.6 s before the sled comes, its wagons ending side by side across the track, end on to the sled (each then as wide as a wagon is long: `half_w`). In a tube the train flies on one of `WALL_LINES`, drawn at random whatever its level's max angle: the middle of the floor (0°) or either side wall (±90°), and its wall has at most `WALL_TUBE` (3) wagons, along the surface (every wagon is a trapezoid seen from its side, the same shape everywhere: on the curved wall its ends point at the middle of the tube, so neighbours fit together round the curve; on the floor or a road they leave a narrow V between them). On a road its wall has at most as many wagons as fit across it side by side (3 on a road of the tube floor's width, more on a widened one). The size is decided as the train sets off (`trim`, `WAKE` ahead: out of sight), from the `WALL_SPAN` segments it will turn on (a tube anywhere there: 3; else the narrowest road's fit); the wagons over leave the track then (`o["gone"]`). Should it still meet a road too narrow for it, it turns in stretches as wide as the road, each round its own middle: rows, one behind the other. Steer round it, shoot a hole in it (a hole one wagon wide is a tight fit), or boost through. Each wagon is a one-wagon chain | a train, with its level's aggressive chance; also in hand-made levels and the drone viewer |
| **warden** | single | one warden alone, on its line, as a hand-made level sets it (and the drone viewer) | never |
| | lone | one warden, creeping forward on one line, no sway | main |
| | pair | two wardens side by side, the second on the first's left or right, at random, their middles always `PAIR_GAP` (11 units) apart along the surface. The sled crashes within 3.7 units of a warden's middle, so its own middle has a lane 3.6 units wide between them. In a tube the sled can also go round them; on a wide road the pair moves over as a whole to stay between the kerbs, never closer together. If a road narrower than `PAIR_ROAD` (7.9 units of half-width: any road not widened, and the ends of the widened ones) is among the `PAIR_SPAN` (40) segments ahead as the pair sets off (`form`, `WAKE` ahead: out of sight), it comes in a slalom instead: the second warden `SLALOM_GAP` (90 units: 1.1 s to cross over between them at the first gate, 0.8 s at the top cruising speed) further on, each `SLALOM_SIDE` (2.5 units) off the middle of the floor, one either side, so that neither closes the way past it and there is no straight way through both | alternate (0 % where a level doesn't say) |

On the random track, packs follow the kind's **difficulty levels** (`edit_drones.py`,
saved in `difficulty.json`, read by `difficulty.py`): each level sets the **chance of the
alternate pattern**, 0 to 100 % (else the main one comes), and, shared by both patterns, its
**spacing**, the metres between neighbours, plus the kind's `EXTRAS`, given to its `pack()`.
A kind without `size_for` (the wisp, the chain: its pack is its wagons, the warden: one or two) has no spacing, only the
alternate's chance and its extras.
Its difficulty rating is the kind's `rate()` for each pattern, averaged by their chances. The spacing, not a number of drones, so a pack
suits where it forms: the kind's `size_for(spacing, track, z)` works out how many drones
fit there (a stinger ring: the tube's whole wall, about 61 m round, or across a road's
floor: 6 stingers in a tube at 10 m, 1 to 3 on a road). A ring under 3 places has no gap. Which level comes on which gates is the **Voyage plan**
(`edit_voyage.py`, a calendar); on gates it leaves empty, that kind doesn't come at all (it
replaces `UNLOCK`'s gate; its weight no longer counts). Each span of the plan also says how
many **packs** of that kind come in the run to each of its gates, exactly, 1 to 20
(`"packs"` in the file, `difficulty.packs`; an old `"max"` is read as it, 2 where a file has
neither; a pack: a ring, or a lone drone). As the track is built, each run's packs, of all
kinds, are shuffled and spread evenly along it, from just past its last gate (or the end
of the tutorial) to just before the next, each shifted a little at random within its share
(`Track._plan_run`, `RUN_MARGIN`, `PACK_JITTER`). For stingers:
- **gap** (a number, in the module's `COUNTS`, from 0 to half the ring in a tube,
  `count_max`): 0, no gap; else the ring has an escape route, one of its places left empty,
  that many places from the one on the sled's line, either side at random (1: a short
  swerve away; half the ring: straight overhead). The ring keeps its size, so it has one
  stinger less. A smaller ring (on a road) has it as far as it goes. On a road the ring's
  first place is the one nearest the sled, and the ring is turned over if that keeps the
  gap on the road;
- **aggressive**: each stinger's chance to be aggressive: drawn red from the start (fair
  warning), once turned round to face the sled it steers for it, at `HOME_RATE` (1.2
  radians a second, where the sled swerves at up to about 4.6), instead of holding its place.

For chains: **pods** (1 to 8), **max angle** (0 to 90°, in a tube), and **aggressive**,
a train's chance to come as a wall (above; a train that scatters never does).

The drone editor rates each level (100: its packs as they came before levels) from the kind's
optional `rate(pattern, size, **extras)`, averaged over the level's sizes.
For stingers it is rough weights (`RATE_*`): a ring's size to the power 1.3, x0.8 one after
the other, with a gap n places away one stinger less and x(1 - 0.4 / n), x(1 + 0.8 aggressive). A judgement, not measured: retune them if a
level plays harder or easier than its rating says.

Without levels (a hand-made level's packs, or a kind with none), `drones.spawn()` takes a
`size`, or the kind's `pack_size(pattern, gate)` decides: 6 stingers.

For wardens: **aggressive**, a pack's chance to sway (a pair: both or neither), 0.5 to 1.1
radians either side, 7 to 13 s there and back; nothing in its look tells it apart, only its
moves. A pair side by side sways as one, its gap unchanged. In a slalom the two cross to each
other's side at once, in `CROSS_TIME` (0.6 s), hold for `CROSS_HOLD` (0.3-0.8 s, the pair's own)
and cross again; none starts unless it can be done `CROSS_CALM` (0.6 s) before the sled
reaches the first warden, late enough to test the reflexes; then they keep their sides until
it is past both, so quick reflexes always find the way through. Hand-made levels have it as the warden's `aggressive` setting.

For wisps: **swing**, a swaying wisp's widest swing in percent of the section's width, and
**swing speed**, its fastest swings a minute (each wisp draws its own up to them);
**change time**, how long each of a straight wisp's changes of speed takes (0.1 to 5 s,
saved in tenths of a second, `change_time`: 10, the default, is 1 s); and **aggressive**, a wisp's
chance to be an
angry wasp: drawn red, whatever its swing, it darts towards the sled's line to get in its
way, each dart `WASP_DART` (0.15-0.35 s) long and at most `WASP_REACH` (6 units), landing
up to `WASP_MISS` (2 units) off the line at random (on a road, between its kerbs), hovering `WASP_HOVER` (0.1-0.45 s) between them, buzzing; no dart
starts once the sled would reach it in `WASP_CALM` (0.6 s), so it can still be dodged).

The hauler looks like a heavy flying freighter, in 3D, seen from behind and below: gull wings
swept back, an engine glowing under each, two tail fins, and its mine held in two clamps under
its belly, seen from afar; they open as it drops, then close round
the next one coming down out of the belly, or stay open, empty, after the last. Its solid pieces are
painted, like the warden's, by `drones/solid.py` (smooth even far off).

Its difficulty level sets how many mines it drops (`mines`, 1 to `MINES_MAX`: 5). With more
than one, it stops closing in on the sled once the first drops (`HOVER_EASE`) and drops one
every `MINE_EVERY` (0.6 s), all on its line: shooting it down stops the rest, leaving its
line avoids them all.

The hauler comes alone, in one of two patterns (`PACKS`). `ahead`, the main one: met from the
front. `behind`, the alternate (a level's chance, 0 % where it doesn't say): out of play until
the sled reaches its place, it then sets off from `FROM` (28 units) behind, overtakes high over
the sled, slowing towards `PASS_TO`, and drops its first mine 20 units ahead, about 1.3 s after
it comes into view; the rest is the same for both, its way back over the sled included.

An aggressive hauler (a level's chance) carries red mines, in sight in its clamps as a
warning, and throws them (`mine.throw`): each flies straight at where the sled is as it leaves
the clamps, on its line and down to its height, in `THROW_TIME` (0.78 s) whatever the sled's
speed. It doesn't steer after the sled: a swerve dodges it, holding the line doesn't. It
throws one every `THROW_EVERY` (0.9 s). Simulated pilots reacting in 0.35 s dodge nearly
all of them (five in a row on a narrow road: five in six); in 0.45 s, a third of the lone ones
and most of five in a row, except on a narrow road (a third).

Every kind with an `UNLOCK` has difficulty levels: for a kind without packs a level is
a lone drone with only the kind's `EXTRAS`, given to its `single()`,
or nothing (`{}`), and their
Level 1 on a plan from the `UNLOCK` gate on is how they came before levels: wisps from
gate 1, chains from 3, wardens from 4, haulers from 5. Giving such a kind packs (`PACKS`,
its two patterns `MAIN_PACK` and `ALT_PACK`, `ALT_ODDS`, `size_for`...) brings the
alternate's chance, the spacing and its extras into its levels.

Levels can place any kind as an object (`OBJECT_KINDS` in `level.py`), including mines.
The random track never places a mine on its own.

## Adding a kind

1. A module in `neon_conduit/drones/` with the interface described in `drones/__init__.py`:
   `UNLOCK`, `ARMOURED`, `setup`, `move`, `harmless`, `hit`, `draw`, and the optional
   `shootable`, `height`, `HALF_W`, `FLYING`, `SHADOW` / `shadow`, `pieces` (a drone long or
   in several parts, each drawn in its own segment so nearer walls and bulkheads hide it
   right, as the chain's wagons), and `PACKS`,
   `MAIN_PACK`, `ALT_PACK`, `ALT_ODDS`, `pack_size`, `pack` (and `size_for`, `EXTRAS`, `COUNTS` / `count_max` and `rate`, for its difficulty levels) if it comes in packs. Its tunable numbers are
   named constants at the top, each with a comment giving its meaning and unit.
2. Register it in `TYPES` and add its line to the list in that module's docstring (the
   drone viewer shows that line).
3. For levels, add an entry in `OBJECT_KINDS` (level.py) and its creation in `Level`.
4. Check it against the shared rules above, especially fairness: when can it crash into the
   sled, and when can it be shot?
5. Add it to this file, to README.md and to the design notes in CLAUDE.md, then look at it
   in the drone viewer in the tube, on a ground run and an air run.

## Ideas, not built yet

Patterns and behaviours to try someday. They were first thought of for stingers, but most
suit any kind that settles ahead of the sled or comes in packs. Each idea leans towards the
race: something to steer through, or one good shot that clears the way, not more to shoot.

### Pack patterns (a new entry in a kind's `PACKS`)
- **Slalom:** the drones settle on alternating sides of the fast line, each a little further
  ahead than the last: a course to weave through. You can shoot it down, but steering it is
  faster. On an outdoor run: left, right, left across the road.
- **Gate pair:** two drones settle either side of the fast line, a sled's width or two apart,
  like slalom poles. Holding the line takes the sled straight between them; drifting off it
  means a crash or a shot. Rewards good racing rather than good aim.
- **Spiral:** a ring where each drone settles a few metres further ahead than the one
  before, going round the tube, met one after another like a screw thread. Akin to the
  stingers' "ring in turn", the stagger in depth rather than in time.
- **Half ring (wall):** drones cover one side of the tube only, pushing the sled to the
  other. Cheap and readable; strongest just before a bend, where it fights the fast line.

### Behaviours (a kind's `EXTRAS`, set per difficulty level)
- **Turning ring:** once settled, the ring turns slowly round the tube, carrying its gap
  with it, so the player tracks the gap rather than waits for it. Capped (like the stinger's
  `HOME_RATE`) below how fast the sled swerves.
- **Breathing ring:** the ring pulls in towards the sled's line and spreads out again, a few
  times: the gaps open and close in a rhythm, to pick the moment.
- **Leader:** one drone of the pack in a colour of its own; shoot it and the rest break off
  and fly away. One precise shot clears a whole pack and keeps the race flowing.
- **Slipstream:** tucked in right behind a drone still overtaking, the sled gains a little
  speed from its draught: a drone to chase, a racing aid. Mostly a change to the speed in
  sled.py.

### Fairness, for any of them
- Show the behaviour on the drone before it acts (a colour, or a pulse), as the aggressive
  stinger's red does.
- Every pack leaves a way through once settled, as a ring's gap does.
- Weigh it in the kind's difficulty `rate()`, so the difficulty editor still compares levels
  fairly.
