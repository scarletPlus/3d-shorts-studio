# The tools

The functions are in `engine/kit/blender/`; the header of each file shows working calls. Study the finished examples in `engine/examples/` once: `snow-cave` (a person, a cutaway) and `old-barge` (sea, a floating boat, smoke, an explosion, a camera that travels along). Change only files in `videos/<slug>/`, never `engine/` or `app/`.

## Commands (`node studio.mjs …`; alone it prints the full list)

| Step | Command |
|---|---|
| Start, voice, times | `new <slug> "Title" [--from snow-cave\|old-barge]` · `voice <slug> [ids]` · `timeline <slug> [--estimate]` |
| Test pictures | `still <slug> 0,1.5,3 [--set s] [--res .5] [--samples 16] [--cpu]` · `sheet <slug> stills\|frames\|video [every]` |
| Whole video, small | `rough <slug> [--lines 03,04] [--cpu]` · `strip <slug> [rough\|video]` (the swipe check) |
| Render | `estimate <slug>` · `render <slug> [--frames a-b] [--sets a,b] [--samples 32]` · `redo <slug> a-b` · `cloud <slug>` · `stop` |
| Finish | `page <slug> 0,1.5` (captions on the frames) · `build <slug>` · `check <slug>` · `merge <slug>` |
| Cover | `thumb <slug>` · `thumb <slug> new ["WORD"]` · `thumb <slug> <name>\|all` · `thumb <slug> <name> --use [--wide]` |
| Learn | `lesson <slug> "what we learned" [--after 24h\|48h\|7d --stayed 71% --watched 82% --views 1200]` · `lessons` |
| Material | `assets …` · `archive <slug> <link> <name> "<title · credit · licence>"` · `yt search "…"` · `yt channel <link>` |

## A video's files

`video.json` (title; `"sets"`: the Blender files in order, default `["build"]`) · `lines.json` (the script) · `timeline.json` (every line's and word's time) · `blender/build.py` (the scene, one function per line) · `main.js` (captions, labels, archive pictures) · `mix.py` (sound, see `finish.md`).

## The scene: `core.py` (K), `plan.py`

```python
film = K.Film(__file__); film.make_camera(sc); S, E, W = film.S, film.E, film.W     # S('02') line starts, E('02') ends, W('02', 'dig') a word is said (it must be in that line)
film.CUTS['02'] = [W('02', 'So') - .05]                        # a hard cut inside a line; st['sub'] counts them
def shot02(t, st):                                             # one per line id; shot_default for the rest
    st['cam'] = fly(t, [(S('02'), camd((0,-6,1), (0,0,1), 50)), (E('02'), camd((2,-3,1.2), (0,0,1), 30))])
    ev(st, 'whoosh', S('02')); st['anch']['head'] = V([0,0,1.8]); return st
def apply(f, st): ...                                          # every frame: place people, key objects
film.run(shots=globals(), apply=apply, render_setup=lambda s, r: SG.eevee(sc, samples=s, res=r))
```

Import what you use at the top: `from core import V, camd, fly, ride, hand, jolt, ev, ss, seg`. The short name in brackets behind a file is how we import it. All angles are in radians unless it says degrees.

**Cameras** (lens in mm, times in seconds)
- `camd(pos, target, lens=30, fstop=16, focus=None, roll=0)`; `focus` = a point or metres, otherwise the target.
- `orbit(target, distance, az, el, lens, fstop)`: az 0 looks along +Y, at people's fronts.
- `fly(t, keys)` flows through every key. `glide(t, keys)` stops softly at every key.
- `ride(cam, place, yaw)`: travels with a thing; write the keys as if it stood at (0,0,0). `lag(way, t, .3)`: a place slightly behind `way(t)`, for `ride`.
- `hand(cam, t, a=1)`: held by a person. `st['shake'] = jolt(t, t0)`: a knock. `st['shutter'] = .28`: less blur (normal .5).

**Easing:** `seg(t, a, b)` gives 0 to 1, then `ss`, `sss`, `eout`, `ein`, `back`; `lerp`.

**Keys, in `apply`:** `film.kloc / kquat / keul / kscale(obj, f, value)` · `film.hide([objs], f, True)` · `film.nval(material, 'node', f, value)` · `film.B.key(thing, 'property', index or None, f, value)`; `thing` can be an object, light or modifier.

`st['anch'][name]` = a 3D point for a label. `ev(st, type, time)` = a sound cue inside that line's time.

**Several places:** one file per set and `plan.py` (its header shows it): `PL = Plan(film, PLAN)`, `PL.dispatch(globals())`, `PL.spans('sky')`. Shot functions are then `(t, st, a, b)`.

## Places: `stage.py` (SG), `sky.py`, `lib.py` (often imported as LB), `cover.py`

- **Renderer**, only in `render_setup`: `SG.eevee(sc, samples, res, bloom=.4)`, fast. `SG.cycles(sc, samples=48, res)`, exact and 3 to 20 times slower. `--cpu` draws the same scene without the graphics card; light and smoke look a little different there.
- **Sky:** `SG.world(sc, 'day'|'dusk'|'golden'|file.hdr|'#hex', strength, rot in degrees, tint)` with `SG.sun(sc, d=(toward the sun), energy, color)`. Or `sky.world(sc, hdri, sun_az=…)`, degrees from +X toward +Y: it turns the picture's sun there and makes the lamp itself, so no `SG.sun`. `SG.night_sky(sc)` needs `assets hdri rogland_clear_night 8k`.
- **Clouds from above:** `obj, m = sky.deck(world=…)`; `sky.key_deck(film, f, m, x)` moves them.
- **Ground:** `SG.ground(kind, size)`: grass dirt concrete asphalt gravel rock tiles snow sand ice mud, nothing else. Other pictures: `lib.tex_mat(name, 'planks', scale)`; also bricks plaster metal-plates rusty-metal forest_leaves_02.
- **Cutaway:** `SG.cutaway('soil'|'sand'|'snow'|'rock', (x0,x1,y0,y1,z0,z1))`, cut face toward −Y; `SG.dig(block, cutter)` makes the hole.
- **Materials:** `lib.mat(name, color, rough, metal)`, `lib.emit_mat(name, color, k)`, `lib.flat_paint(collection, color)`.
- **Models:** `lib.model(key, 'polyhaven/<id>', size=3, fwd='-Y')` loads from `assets/models/`; `size` = its longest side in metres, `fwd` = where its nose points in the file (it is turned to +X); `lib.inst(model, loc, rot, scale)` places it.
- **Plants:** `cover.meadow(name, cams, ok, zfn, c)`: grass, weeds, stones where the cameras look. `cams = [(name, Vector pos, Vector target, lens)]`; `ok(x, y)` and `zfn(x, y)` take whole numpy arrays and give allowed / height back. Also `lib.grass_patch`, `lib.sandbags`, `lib.ground_disc(name, (x, y), radius, zfn)` (fine ground for a close camera). `fields.py`: rice fields seen from low planes, `fields.ground_mat(name, 'wet'|'dry')`; its header explains the rest.

## Fire, smoke, haze: `blast.py` (BL), `trail.py` (TR), `lib.py`

`Burst`, `Fire`, `Blast` and `Tracers` are made once; then `.key(film, f, t)` runs every frame in `apply`. `t0` = the second it happens.

- `BL.Burst('fuel'|'charge'|'dust', place, t0, size=9)`: petrol (rolling fire, black smoke), explosives (flash, grey cloud), or only dust. `size` = width in metres after a third of a second. Also `thick`, `smoke` (three colours), `wind`, `glow` (.5 when the fire looks pale instead of orange), `stay` (seconds until the smoke is gone). The first use of a kind takes 2 to 4 minutes, once; it is kept in `data/fx-cache/` (25 to 70 MB each, never shared, safe to delete).
- `BL.Fire(place, size=1.5)`: burns the whole shot, repeats every four seconds; `.key(film, f, t, k)`, k = how strongly.
- `BL.Shards(place, t0, n=120, ground=0, toward=camera, near=5)`: torn pieces. `BL.Sparks(place, t0, n=150)`. For both `.key(film, f)`.
- `TR.Trail('smoke'|'steam'|'dust'|'vapour', way, t0, t1, size=1, wind=(x,y,z), floor=0)`: what a moving thing or a chimney leaves behind; `way(t)` = where it comes out. `.key(film, f, on)`. Do not let it drift in front of the thing the shot is about.
- Quick and simple instead: `lib.Blast(name, loc, t0, size)`, `lib.Tracers`, `lib.plume(name, base, height)` (a column that shows from the start; key `film.nval(m, 'k', f, 0…1)` to let it grow).
- Fog in one place: `lib.mist(name, (x0,x1,y0,y1,z0,z1), top, band=40)` for a valley (smaller `band` in a small place), `lib.puffs(name, [(x,y,z,radius,height)])` near the ground, `lib.mist_cards` far away.
- Distance haze: `lib.aerial(sc, start, depth)`, right after the renderer in `render_setup`; needs `bloom` above 0.

## Water: `sea.py` (SEA)

- `sea = SEA.Sea(center=(x, y), waves=.8)`, `sea.key(film, f, t)`: .2 a lake, 1 open sea, 2 rough. Put `center` where the camera looks closely.
- `z, pitch, roll = sea.lift(t, (x, y), yaw, length, beam)` carries a boat (bow toward +X); turn it with `SEA.lift_quat(yaw, pitch, roll)`. `sea.wake(boat, length, beam)`: bow wave and foam.
- `SEA.Splash(name, speed=16, mist=1.15)`, `.put(place, frame)` as often as you like, `.key(film, f)`.
- `SG.water(size)`: flat, calm water.

## People and animals: `cast.py` (CA)

- `CA.Actor(name, 'man'|'woman'|'dummy'|'dummy_f', outfit=dict(shirt=, pants=, shoes=), sleeves=True, hair='parted'|'long'|'buns'|'buzz'|'buzz_f'|'beard', height=1.8, coll=c)`, height in metres.
- `.play([(time, 'Walk_Loop'), (t2, 'Idle_Loop', dict(blend=.3, speed=1, offset=0))])` once. `.place(film.B, f, pos, yaw)` every frame; yaw 0 looks toward −Y.
- `.attach(prop, 'hand_r', offset, rot)`, `.head_world()`, `.bone_world(bone)`, `.show(film.B, f, on)`. `CA.walk_path(points, t0, speed)` returns `(way, seconds)`; `way(t)` gives place and yaw.
- 86 movements: `print(sorted(CA.library()))` in a still run.
- `CA.Creature(SG.ASSETS + '/models/animals/<file>.glb', length=.7, coll=c)`: `.play`, `.place`, its own `.clips`.

## Aircraft and looks: `air.py`, `fx.py` (FX)

- `air.airliner('767'|'bac111'|'a380', livery=dict(body=, tail=, stripe=))` flies toward +X; move its `['root']`. `air.clouds(z)`, `air.land('lakes'|'farm'|'sea')`, `air.runway()`. Only liveries of our own.
- `FX.xray(objs)`, `FX.outline(obj)`, `FX.frost(material)`, `FX.toon(color)`, `FX.arrow(name, color)`, `FX.aim(arrow, from, to)`.

## Sound: `mix.py` (more in `finish.md`)

- `m.standard()` gives these picture events a sound: blast splash clang rubble passby steps whoosh pop hit ding. In the scene: `ev(st, 'blast', t, v=1)`. Your own: `m.on('door', lambda e: m.place(m.rec(m.KN('doorClose')), e['t'], .8))`.
- `m.place(sound, t, gain, pan)` ends a sound where the picture cuts and keeps it under the voice. Directly: `m.blast(t, far=0…1)`, `m.splash`, `m.clang`, `m.rubble`, `m.passby`, `m.steps(t, n, rate, on='concrete')`.
- `m.amb('sea', m.during('02', '04'))`: a place is heard only while its lines are on screen.
- `m.master()` names events without a sound and moments as loud as the voice. The environment variable `LEVELS=1` prints a table of levels.

## Words on the picture: `main.js`

One caption style per video: `makeCaptions` (big pop), `makeWordCaptions` (one calm word), `makePhraseCaptions` (documentary). Then `makeLabels`, `hudPill` (a live number; its id starts with `hud`), `termCard`, `stepPill`, `stamp`, `polaroid`, `endCard`, `drawIcon`. A full-frame archive picture is drawn instead of the frame.

## Free assets (`node studio.mjs assets …`)

`hdri <id> 2k`, `ph-tex <id> 1k <name>`, `ph-model <id>` (polyhaven.com) · `acg <id> 1K <name>` (ambientcg.com) · `polypizza …` · `freesound "<words>" 3 <folder>` (free key) · `zip <link> <folder> "<source, licence>"` for CC0 packs (kenney.nl, quaternius.com). Each download is logged in `assets/LICENSES-added.md`. Look for a model before you build one.
