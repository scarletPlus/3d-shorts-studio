# Making it look good

## The bar

Put your picture next to a frame from the best channel in the niche, both full size. If yours looks like a test, it is not finished. The four things that give a cheap render away:

1. **An empty world.** A flat plane to the horizon, one prop, blank sky. Fill three depths: something near the lens, the subject, something far away.
2. **Bare shapes standing in for things.** A box is not a truck. Find a real model, or build the silhouette and three true details.
3. **Clean, even ground.** Real ground is worn: two textures mixed by noise, tracks, stones, tufts at the edges, darker where wet.
4. **Flat light.** One strong low sun, long shadows toward the camera or across the frame, a sky that matches it. **Night and indoor scenes still have to read on a phone in daylight:** the subject is the brightest or clearest thing in the frame, and no more than about a third of the picture is near black. Add a warm key light and a soft cool fill rather than raising everything.

Technical checks passing says nothing about these. Look.

## One look per video

Decide it before building: the place, the hour, one accent colour, one lens feel, what the people look like. Write it in one line in `SCRIPT.md`. Do not reuse the last video's.

## Composing for a phone

- 1080×1920. The subject fills 40 to 70% of the width. One subject per shot.
- Keep faces and text inside the middle 80%; the app's buttons cover the right edge and the bottom fifth.
- Low cameras make things big, high ones make them small and lonely. Start low for the hook.
- Move the camera for a reason, quickly in, then hold. A camera that moves the whole time blurs everything.
- Something must pass the camera or the subject looks still: poles, clouds, tracks, birds.
- For a cutaway, keep the camera nearly front-on and hide nothing behind side walls.
- `fstop` 2 to 4 for close-ups, 8 to 16 for wide shots. Clear grass and branches from right in front of the lens; out of focus they become blobs.

## People

Give each person one colour and keep it. Feet on the ground, eyes on what matters, one clear action per shot. Small and doing something beats close and staring. Prefer hands, backs, silhouettes and tools over long face shots: these are simple faces.

## Ground and nature that hold up

- Within 40 m of the camera use real grass, weeds and stones as instances (`cover.meadow`), only where the camera looks. Far away, the shader is enough.
- Fields, roads and paths go into the ground's material, not laid on top as strips.
- Judge the ground at full size and full samples: `still <slug> <t> --res 1 --samples 32`.
- Trees: real models, five kinds at most, turned and scaled at random. Never one tree copied in a row.

## Text on the picture

The picture tells the story; text helps. Captions, plus at most **one** other thing at a time: a label with a pointer, or one live number (altitude, speed, temperature). If a shot needs a sentence to be understood, redesign the shot.

## Blender 5.3 traps we already fell into

- A world volume makes EEVEE frames black. For distance haze use `lib.aerial(...)` or `sky.world(...)`; for fog in one shot use `lib.mist(...)`.
- Smoke, fire and fog are the slowest things you can add (10 to 50 s a frame). Keep them to the shots that need them, and few in number.
- A hard cut needs two camera keys less than a frame apart. The kit does this: declare cuts inside a line in `film.CUTS`, or use `plan.Plan`.
- Give people their height in metres (`height=1.8`), not a scale.
- Models with their own rig use quaternions; key them with `film.kquat`.
- Too much for the graphics card shows as black or tiny frames, or a crash. The render command keeps the good frames and continues. If it keeps failing, use fewer instances and smaller textures.
- Strong glowing colours turn white. Lower the strength and deepen the colour.
- Always test the last frame before a cut. That is where mistakes show.
