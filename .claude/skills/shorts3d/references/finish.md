# Sound, checks, words, publishing

## Sound (`mix.py`)

- Voice on top, always. Music sits about 11 dB under it, effects about 8, ambience about 19. `m.master()` does this.
- `m.music('playful'|'wonder'|'tense', energy=…, bpm=…, key=…, stops=[…], hits=[…])` is written in code, so nobody can claim it. Change bpm and key for each video. Silence for a third of a second before the reveal is worth more than any hit.
- `m.amb('wind'|'rain'|'sea'|'engine'|'fire'|'room', mask)`: every place has a sound.
- One sound per visible event: `m.on('step', …)`. `m.KN('footstep_snow')` finds a Kenney sound, `m.FS('wind')` a Freesound one, plus `whoosh`, `thump`, `click`. Real recordings beat synthetic ones for anything with weight.
- A whoosh on every cut is noise. Use it on three or four.

## Judge it like a stranger

1. `sheet <slug> video 1`: is there a stretch of 3 s where nothing changes?
2. Open at least eight full-size frames, including 0.0, each reveal, and the last frame before the busiest cuts.
3. Cover the captions with your hand: is the story still clear?
4. Does the last picture lead back to the first?
5. Would the person who knows this subject best find a mistake? Check against `FACTS.md`.
6. Fix the **weakest shot**, then look again. Do not add; replace.

## The automatic checks (`check <slug>`)

Loudness −14 LUFS ±1 and peak under −1 dBTP, under 3 minutes, no black frames, on-screen text long enough to read, the voice says the script. All must pass, or you say why one is fine. They measure mistakes, not quality.

**You cannot hear.** Tell the owner exactly what to listen for: names, numbers, the joke, whether the music is too loud.

## `COPY.md` (for the owner to paste)

- Title under 60 characters: the paradox, not the answer. Two spare titles.
- Description: two sentences, the sources as links, the credits that licences ask for, three hashtags.
- A pinned comment that asks a real question about the story.
- `CREDITS`: every model, texture, sound and photo that is not CC0 or needs a name, with its licence.

## Publishing

The owner uploads by hand. Remind them of two things: say truthfully whether the realistic scenes are made on a computer when YouTube asks about altered or synthetic content (check its current rule), and mark "not made for kids" unless it is.

## After a day, a week, a month

Ask for three numbers from YouTube Studio: viewed against swiped away, average percentage viewed, and where the curve drops. Swiped away early means the first frame is weak. A drop in the middle means a shot held too long or a missing problem. Good watching but few views means the topic is small. Change one thing in the next video and say which.
