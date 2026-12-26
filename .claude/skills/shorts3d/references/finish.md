# Sound, checks, thumbnail, publishing, learning

## Sound (`mix.py`)

- Voice on top, always. Music sits about 11 dB under it, effects about 8, ambience about 19. `m.master()` does this.
- `m.music('playful'|'wonder'|'tense', energy=…, bpm=…, key=…, stops=[…], hits=[…])` is written in code, so nobody can claim it. Change bpm and key for each video. A third of a second of silence before the reveal is worth more than any hit.
- `m.amb('wind'|'rain'|'sea'|'engine'|'fire'|'room', mask)`: every place has a sound.
- **Everything that moves on screen has its own sound:** `m.on('step', …)`. `m.KN('footstep_snow')` finds a Kenney sound, `m.FS('wind')` a Freesound one, plus `whoosh`, `thump`, `click`. Real recordings beat synthetic ones for anything with weight.
- A whoosh on every cut is noise. Use it on three or four.

## Judge it like a stranger

1. The swipe check again. `build` already did it on the finished video: open `sheets/strip_1.jpg` and the ones after it, and fix every stretch where neighbouring pictures look the same.
2. Open at least eight full-size pictures: 0.0, 1.0, each reveal, and the last frame before the busiest cuts.
3. Look at the pictures without the captions: is the story still clear?
4. Does any moment before the end feel like the end? Does the last picture lead back to the first?
5. Would the person who knows this subject best find a mistake? Check against `FACTS.md`.
6. Fix the **weakest shot**, then look again. Do not add; replace.

The automatic checks (`check <slug>`) measure loudness, length, black frames, reading time, still stretches and whether the voice says the script. All must pass, or you say why one is fine.

**You cannot hear.** Tell the owner exactly what to listen for: names, numbers, the joke, whether the music is too loud.

## The thumbnail

In the Shorts feed almost nobody sees it: in 2023 YouTube said [most Shorts thumbnails are never seen](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/). It counts on the channel page and in search. So: one good hour, not a day.

- **Use the video's own strongest frame**, cropped and brightened. The click is then paid off by the same shot.
- **One thing to look at, one to three words** that push the title further instead of repeating it. Five things at once are noise.
- **A new design each time**, in colour, lettering and layout: they stand side by side on the channel page.
- In a two-sided story show both sides (a flag, a uniform, a colour), each with a job in the picture, not as a sticker.
- A phone shows it about 170 pixels wide. Letters at least 200 of the 1,920 pixels tall, and all words between 200 and 1,700 from the top: the channel page cuts the rest.

How: `thumb <slug>` shows the pictures to choose from, `thumb <slug> new "WORD"` makes three starting designs in `thumb/`. Change them until each is its own idea, draw them with `thumb <slug> all`, and judge the small sizes on `thumb/<name>_sheet.jpg`. `thumb <slug> <name> --use` makes one the thumbnail: only after the owner chose. The design format stands at the top of `app/public/thumb-draw.js`: a word goes behind a person with `only: { points: [[x, y], …] }` on the sky; a flag belongs on a thing (`pole` for a mast, or `quad` with `light` and `only` on a wall, a wing, a shirt). The owner uploads it in YouTube Studio on a computer and can change it later.

## `COPY.md` (for the owner to paste)

One `##` heading per piece, with only the text to paste under it; the app turns each into a box with a copy button:

- `## Title` (rule in `ideas.md`), and `## Spare titles` with two more.
- `## Description`: two sentences, "3D reconstruction", the sources as links, the credits that licences ask for, three hashtags.
- `## Pinned comment`: a question that both sides can answer honestly ("Who won this round: the storm or the engineer?"), plus one or two facts that did not fit.

`CREDITS` is a file of its own: every model, texture, sound and photo that is not CC0 or needs a name, with its licence.

## Publishing

The owner uploads by hand. Remind them: answer truthfully when YouTube asks about [altered or synthetic content](https://support.google.com/youtube/answer/14328491?hl=en) (a realistic scene that never happened counts), and mark "not made for kids" unless it is.

**The hour** matters less than people think: YouTube's Shorts lead called it "not a factor to optimize for", except for news (same article as above). To find the owner's own: YouTube Studio, Analytics, Audience, "When your viewers are on YouTube". Post an hour or two before the darkest part. Not enough data yet? Take the early evening of the country with the most viewers. Keep one hour for five videos before comparing, and never judge by the hours of a single hit.

## After posting

Ask for the numbers after **24 hours, 48 hours and 7 days** (YouTube Studio, the Short, Analytics).

| Number | What it tells you | If it is low |
|---|---|---|
| **Stayed to watch** | how many did not swipe away in the first moments. The best Shorts of a [2023 study](https://nowbam.com/decoding-the-youtube-shorts-algorithm/) had 70 to 90%; under 60% rarely did well | a stranger or clearer first two seconds |
| **Average percentage viewed** | how much of it the people who stayed watched. YouTube uses it [for ranking](https://support.google.com/youtube/answer/11914225?hl=en), with the average time | find the bend in the curve |
| **The retention curve** | the exact second where people leave | look at that shot: still picture, paper, date line, false ending, long goodbye? |
| **Likes and comments per 1,000 views** | whether anyone cared. No promise of reach | a side to take, an ending that surprises |

- **24 h:** read only the first two numbers. Views can stay flat for most of a day and then climb [O].
- **48 h:** read the curve against the shot list. **7 days:** decide what the lesson is.
- Compare with the channel's own usual, not with famous channels.
- People stay and watch, but few see it: a small subject, or bad luck. Do not change the craft for that.
- **Change one thing in the next video** and say which. With five changes at once nobody learns anything.
- If a viewer corrects a fact, check it and help the owner answer honestly.

## `channel/LESSONS.md`

The channel's memory: one block per video with its numbers and lessons. It is private; git ignores it. Write in it with the command:

- When the final is approved: `lesson <slug> "Opening: … Ending: … Light and thumbnail: … Trouble: … fixed by …"`. This is how the next video knows what not to repeat.
- When the numbers come: `lesson <slug> "What we learned, in one sentence. Next time we change …" --after 24h --stayed 71% --watched 82% --views 1200` (then `48h`, `7d`). Name the second and the shot where people left.

Call something a rule only when two or three videos show the same. When later numbers disagree, write that down too.
