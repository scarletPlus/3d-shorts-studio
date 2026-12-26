# Recipes for the hard scenes

What went wrong, and the numbers that worked. The functions are in `kit.md`; many of these recipes are built into them. Our numbers for smoke, fire and water come from scenes drawn with `SG.cycles`; with `SG.eevee` start from them, then look.

**Which renderer:** `SG.eevee` for nearly everything. `SG.cycles` for a few seconds of thick smoke, water or glass: slower, but light really travels inside them. Never mix graphics-card and processor frames in one shot: their noise differs, so the shot flickers.

## Fire and explosions

- **Several small bursts, not one big one:** 3 to 5, a few frames apart.
- White for 0.07 s, orange for 0.1 s, then fire only in the cracks between dark soot. A smooth orange ball looks like clay.
- Smoke stays smaller than the thing that breaks, and behind it, or nobody sees it break.
- A lamp for a flash or fire near plants: `lamp.data.use_shadow = False`. Otherwise every blade of grass is drawn again into its shadow.
- Smoke objects that overlap are slow. One merged cloud instead of several took a test picture from 177 to 10 seconds.

## Smoke, steam, haze

- `TR.Trail` does this for you. If you build your own: many small overlapping puffs (50 to 60 for one jet of steam), growing with the square root of their age. A few big ones look like balls.
- Billows need a narrow, lumpy edge and a dense inside; soft puffs give a flat grey cone. Grey smoke stands out against white clouds, white steam under trees.
- **No cloud may reach the lens:** it blinks on and off. Stop its source while that is still 2 m ahead.
- `lib.aerial` haze puts white dots on thin smoke, leaves and fast blurred edges. Fade it out while something rushes past (last section).

## Water

- **Splash:** very fine drops and soft mist. Big round drops look like glass beads. Sun behind the camera: hardly any mist (`mist=.2`), or it becomes a white wall. Sun in front: mist glows, keep it.
- Seen from high up, water turns into brown sand. Add ripples, broken sky light and a cooler colour.

## People

- **Hands:** a tool further away than the arm reaches floats. Bring it into reach and lean the body in. Measure hand to tool and sole to ground in numbers: errors of 10 cm look fine in a small picture.
- A thing that hangs from a hand (lantern, bucket) takes its place, not its turn.
- Looking up at something overhead: head down first, then up, never sideways through the shoulder.
- **Clothes:** fast or crossing arms push through sleeves. Move slower, keep arms in front of the body, pass through a pose with open arms. Simulated cloth needs about 90 frames to settle first.
- **A crowd:** same clip, other start and speed (`dict(offset=.7, speed=1.1)`). Somebody passes within 1 m of the lens every 0.4 s, one big thing crosses in front.
- **A tight room:** one warm lamp from the front left, a weak one behind, one small coloured one, thin smoke under the ceiling.

## Fast things and cameras

- **Real speed looks wrong:** a speck, then a blur. Make fast things nearer and slower (we drew jets at about 118 m/s).
- **Coming at us:** lens 50 to 85 mm while it is far, so it grows, then quickly to 21 mm as it passes. Do not follow it past the point overhead, people lose what is up. Fall back to a face looking after it.
- More than about 9° of turn per frame is only a smear. In fast dives use `st['shutter'] = .28`.
- Falling objects vanish within half a second. Let them ride close to the lens and dive after them.
- **Travelling with something:** let it move a little inside the frame, with things passing close by.
- Near a slope take the camera's height from the ground. Inside the earth the picture is black.
- A thing against a low sun is a black hole. Give it a soft lamp of its own: `lamp.light_linking.receiver_collection = its_collection`.
- A lamp for a dark moment burns leaves that pass close to it. Turn it up after they are gone.

## Ground, plants, things that break

- `cover.meadow` once per shot, with that shot's cameras only. One meadow for everything took a picture from 3 to 81 seconds.
- Lay a ground picture twice, at odd angles and sizes, mixed by noise: the tiles disappear. Close to the lens painted gravel looks like cracked mud: put real stones there, about 290 per m².
- Leaves close to the lens turn black. Give them light of their own, and cut a path for the camera.
- Things that appear later wait at their own place with size 0. Parked underground, they draw a line through the picture.
- **Keep everything moving 0.25 s past a cut.** Motion blur looks beyond it and shows things half gone.

## Paint, marks, wear

- **Wear** is noise in layers: big soft stains, streaks (noise stretched along Z), and hard-edged chips only where a second, larger noise allows them.
- Red paint turns pink here. Use a dull `#5a2019`.
- **A mark that appears under a brush:** every point of its mesh `me` knows when the brush arrives (`seconds`, a numpy array). Show a chalk outline first; people wait for the rest.

```python
me.attributes.new('when', 'FLOAT', 'POINT').data.foreach_set('value', seconds)
m = SG.principled('paint', '#5a2019'); T = m.node_tree; b = next(n for n in T.nodes if n.type == 'BSDF_PRINCIPLED')
a = T.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'when'; now = T.nodes.new('ShaderNodeValue'); now.name = 'now'
lt = T.nodes.new('ShaderNodeMath'); lt.operation = 'LESS_THAN'
T.links.new(a.outputs['Fac'], lt.inputs[0]); T.links.new(now.outputs[0], lt.inputs[1]); T.links.new(lt.outputs[0], b.inputs['Alpha'])
# in apply:  film.nval(m, 'now', f, f / film.FPS)
```

## Blender 5.3: what cost us time

- **Not sure of an option's name?** Set it to `'zz'`: the error lists the valid ones. Find nodes by type, never by name.
- Mix node: colours use inputs 0, 6, 7 and output 2; numbers use 0, 2, 3 and output 0.
- `action.fcurves` is gone: use `film.B.key`, or `keyframe_insert`.
- The compositor is `scene.compositing_node_group`; its Math and Mix nodes are the shader ones.
- Nodes made in `render_setup` do not exist yet when `apply` runs. Fade the haze right there: `h = ng.nodes['hazek'].outputs[0]; h.default_value = 0; h.keyframe_insert('default_value', frame=30)`, where `ng` is what `lib.aerial` returns.
- Fog in the world (`lib.haze`) makes `SG.eevee` frames black. Use `lib.aerial` or `lib.mist`.
- Smoke, fire and fog are the slowest things you can add: 10 to 50 seconds a frame. Only where the shot needs them.
- An object that is pure black in some frames and right in the next (Cycles on the card, motion blur): it stands perfectly still. Give it a turn nobody sees.
- Black or tiny frames, or a crash: too much for the graphics card. Fewer instances, smaller textures.
- Blender's own Python has numpy, but no scipy, numba or PIL.
