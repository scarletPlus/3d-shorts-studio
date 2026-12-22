# The tools

Read the header of a file before using it (`engine/kit/blender/<name>.py`): the comments show working calls. Study the finished example once: `engine/examples/snow-cave/` (scene, character, cutaway, cues, captions, sound). Change only files in `videos/<slug>/`, never `engine/` or `app/`.

## Commands (`node studio.mjs …`)

`new` · `voice <slug> [ids]` · `timeline <slug> [--estimate]` · `still <slug> 0,1.5,3 [--set s] [--res 1] [--samples 32]` · `page <slug> 0,1.5` · `sheet <slug> stills|frames|video [every]` · `estimate` · `render [--frames a-b] [--sets a,b]` · `redo <slug> a-b` · `build` · `check` · `assets …` · `archive …` · `yt search "…"` · `status` · `stop`. Run `node studio.mjs` alone for the full list.

## A video's files

| File | What |
|---|---|
| `video.json` | title, `"sets"`: the Blender files to render, in order (default `["build"]`) |
| `lines.json` | the script → `timeline.json` gives every line and word its time |
| `blender/build.py` | the scene and one function per line |
| `main.js` | captions, labels, numbers and archive pictures over the frames |
| `mix.py` | music, ambience and a sound for every cue |

## The scene: `core.py`

```python
film = K.Film(__file__); S, E, W = film.S, film.E, film.W     # S('02') line start, E('02') end, W('02','dig') when a word is said
film.CUTS['02'] = [W('02', 'So') - .05]                        # an extra hard cut inside a line; st['sub'] counts them
def shot02(t, st):                                             # one per line id; shot_default for the rest
    st['cam'] = glide(t, [(S('02'), orbit((0,0,1), 4, -.3, .1, 35)), (E('02'), orbit((0,0,1), 3, -.1, .05, 40))])
    ev(st, 'whoosh', S('02')); st['anch']['head'] = V([0,0,1.8]); st['shake'] = .3
    return st
def apply(f, st): ...                                          # every frame: place people, key objects
film.run(shots=globals(), apply=apply, render_setup=lambda s, r: SG.eevee(sc, samples=s, res=r))
```
- Camera: `camd(pos, target, lens, fstop)`, `orbit(target, distance, azimuth, elevation, lens, fstop)`, `glide(t, keys)`.
- Easing: `seg(t,a,b)` 0..1, then `ss`, `sss`, `eout`, `ein`, `back`. `lerp`.
- Keys: `film.kloc/kquat/keul/kscale(obj, f, value)`, `film.hide(objs, f, True)`, `film.nval(material, 'node', f, value)`, `film.B.key(datablock, 'path', index, f, value)`.
- `st['anch'][name]` = a 3D point the page can point a label at. `ev(st, type, time)` = a sound cue.
- Several places in one video: one file per set and `plan.py` (its header shows how).

## Places: `stage.py`, `sky.py`, `lib.py`, `cover.py`, `fields.py`

- `SG.world(sc, 'day'|'dusk'|'golden'|file.hdr|'#hex')`, `SG.sun(sc, d=, energy=, color=)`, `SG.ground(kind, size)` (snow, sand, ice, mud, or a texture folder: concrete asphalt bricks gravel grass dirt planks rock plaster tiles rusty-metal metal-plates forest_leaves_02), `SG.cutaway(kind, box)`, `SG.dig(block, cutter)`, `SG.water()`, `SG.night_sky(sc)` (needs `assets hdri rogland_clear_night 8k`).
- `sky.world(sc, hdri, sun_az=…)` turns the sky so its sun is where you want it; `sky.deck()` = clouds seen from above.
- `lib.model(key, 'polyhaven/<id>', size=3)` loads a model from `assets/models/`, `lib.inst(collection, loc, rot, scale)` places it. `lib.tex_mat`, `lib.mat`, `lib.emit_mat`, `lib.ground_disc`, `lib.sandbags`, `lib.flat_paint`.
- Effects: `lib.plume` (smoke column; its strength node `k` starts at 0, so nothing shows until you key it with `film.nval`), `lib.mist`, `lib.Blast`, `lib.Tracers`, `lib.aerial(sc, depth=900.)` (distance haze: call it inside `render_setup`, right after `SG.eevee`).
- `cover.meadow(name, cams, ok, zfn, c)`: grass, weeds and stones where the cameras look. The grass and mossy rocks it uses are already in `assets/`.
- `fields.ground_mat(name, season)`: farmland seen from the air.

## People and animals: `cast.py`

`CA.Actor(name, 'man'|'woman'|'dummy'|'dummy_f', outfit=dict(shirt=, pants=, shoes=), sleeves=True, hair='parted'|'long'|'buns'|'buzz'|'buzz_f'|'beard', height=1.8, coll=c)`, `.play([(time, 'Walk_Loop'), (t2, 'Idle_Loop', dict(blend=.3))])`, `.place(film.B, f, pos, yaw)` every frame, `.attach(prop, 'hand_r')`, `.head_world()`. Yaw 0 looks toward −Y. `CA.walk_path(points, t0, speed)`. List the clips: `print(sorted(CA.library()))` in a still run.
`CA.Creature(SG.ASSETS + '/models/animals/<file>.glb', length=.7, coll=c)` has its own clips (`.clips`).

## Aircraft: `air.py`; looks: `fx.py`

`air.airliner(...)`, `air.clouds()`, `air.land()`, `air.runway()`, our own liveries only. `FX.xray`, `FX.outline`, `FX.frost`, `FX.arrow`, `FX.toon`.

## Words on the picture: `main.js`

Captions: `makeCaptions` (big pop), `makeWordCaptions` (one calm word), `makePhraseCaptions` (documentary). Pick one per video. Then `makeLabels` (name + pointer), `hudPill` (live number: give it an id that starts with `hud`), `termCard`, `stepPill`, `stamp`, `polaroid`, `endCard`, `drawIcon`. For a full-frame archive picture load it in `main.js` and draw it instead of the frame for that shot.

## Free assets (`node studio.mjs assets …`)

`hdri <id> 2k`, `ph-tex <id> 1k <name>`, `ph-model <id>` from polyhaven.com (skies, ground, trees, grass, props), `acg <id> 1K <name>` from ambientcg.com, `freesound "<words>" 3 <folder>` (needs the free key), `zip <link> <folder> "<source, licence>"` for CC0 packs (kenney.nl, quaternius.com). All CC0, all logged in `assets/LICENSES.md`. Look for a model before you build one. When nothing free exists, build the silhouette from simple meshes with real measurements.
