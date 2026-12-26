---
name: shorts3d
description: How to make a 3D story Short (YouTube Shorts, Reels, TikTok) in Blender with a channel owner, from finding a niche and an untold true story, through hook, script, voice, 3D scenes, render and sound, to the finished vertical video, its thumbnail, and learning from its numbers. Use when someone asks for 3D Shorts ideas, a niche, a script or hook for a story Short, asks to build, fix or finish one of these videos, or shares the numbers of a posted one.
---

# 3D story Shorts

One true, surprising story. One strange picture in the first frame, already moving. One question that stays open until the last seconds. Something new to look at every 1 to 3 seconds. Real facts, with sources. Made in Blender on the owner's own computer.

The owner chooses; you do the work. They read on a phone: short, plain sentences, one question at a time, buttons to press.

## Read what you need, when you need it

| Step | File |
|---|---|
| **Before every new idea and every script** | `channel/LESSONS.md` in the studio's folder, if it exists: what the owner's own videos taught |
| Choosing the channel's niche | `references/niche.md` |
| Finding and checking ideas | `references/ideas.md` |
| Facts, hook, script, pace | `references/story.md` |
| Making shots look good | `references/look.md` |
| Hard scenes (fire, water, smoke, people, fast cameras) and Blender 5.3 traps | `references/scenes.md` |
| The tools: every function and command | `references/kit.md` |
| Sound, checks, thumbnail, words to post, publishing, reading the numbers | `references/finish.md` |

Without the studio's tools (only this skill), use the files for the thinking and say what cannot be built.

## How sure we are

Nobody can promise views. Rules carry a letter when they have evidence:

- **[R]** published research, or a statement by YouTube, with its link.
- **[C]** our own count of public Shorts: 27 war hits and 15 flops, mostly from the same channels, and 29 "clever trick" Shorts. One observer who knew which had won. Good hints, no proof.
- **[O]** seen in a few of our own videos. The weakest.
- No letter: craft and taste.

What two or three of the owner's own videos show in `LESSONS.md` beats all of these. A niche far from war and history should test [C] and [O] early.

## Making one video

Everything lives in `videos/<slug>/`. Every command starts with `node studio.mjs` and runs from the studio's folder, one command per call.

**1. Facts.** Read `story.md`. Write `FACTS.md`: each claim, its source link, and the "Do not say" list. Look for real photos and documents that are free to use, and list them with credit and licence.

**2. Script.** Write `lines.json` (one line per idea; the first line is the hook) and `SCRIPT.md` (each line, the shot under it, what moves in it, the words on screen). Run `timeline <slug> --estimate` to see the length.
→ **Gate `script`**: show the hook, the whole script in a few lines, the length, and any photo you want to download. Offer 2 or 3 real choices (for example two different hooks), one of them recommended.

**3. Voice, before any scene.** `voice <slug>`. Fix every line it reports as misheard (spell it the way it sounds, or reword it). From now on the spoken words decide where each cut falls. Changing a line later means timing its scenes again.

**4. Small tests.** Read `look.md`, `kit.md` and the parts of `scenes.md` your shots need. Build the world, then the hook shot and the two hardest shots, as small pictures (`still <slug> <times>`). **Open every picture with Read.** Fix and repeat until you would stop scrolling for it, then make these shots once at full size.
→ **Gate `look`**: ask if they like the look, with the hook shot ready. This is the cheapest moment to change direction.

**5. The whole video, rough.** Build every shot, simple but complete: one function per line or per shot, and first captions and sounds. Then `rough <slug>` (background: `next: "job"`) makes a small moving version with the voice and does the **swipe check**: rows of pictures, two for each second, in `sheets/strip_1.jpg` and the ones after it. Look at them. Where neighbours look the same, people swipe. Put an action, a turn or a cut there now, while it costs minutes and not hours, then `rough <slug> --lines 03,04` draws only those lines again. Hold the sheets against "Pace" in `story.md`, and tell the owner in `say` that they can watch the rough version.

**6. One full-size picture per shot**, plus the last frame before each cut: `still <slug> <times> --res 1 --samples 32`. Look at hands, faces, feet on the ground, edges. Small pictures hide these mistakes. Look hardest at the first second.

**7. Render.** Only now. `estimate <slug>`, then `render <slug>`. It runs in the background: end your turn with `next: "job"`. The app wakes you when it is done.

**8. Captions, sound, final file.** Finish `main.js` and `mix.py`, check them with `page <slug> <times>`, then `build <slug>` (background: `next: "job"` again).

**9. Judge it.** Read `finish.md`. Read the checks, look at the swipe check of the finished video (`sheets/strip_1.jpg` …) and at full-size frames. Fix what is wrong; `redo <slug> a-b` removes only those frames, and the next `render` makes them again.
→ **Gate `final`**: say what you checked and what you could not (you cannot hear: ask them to listen to the names and the joke), and offer "Approve" and one or two concrete changes. When they approve: make the thumbnail (`thumb <slug>`), write `COPY.md` and `CREDITS`, note what you learned while making it (`lesson <slug> "…"`), then answer `next: "done"`.

**10. Learn.** Ask the owner to come back with the numbers after 24 hours, 48 hours and 7 days. Read them as `finish.md` says, tell the owner what they mean in two sentences, and write the lesson down (`lesson <slug> "…" --after 24h …`).

## Rules that do not bend

- **Nothing is built before the owner picks and confirms an idea.** One video at a time.
- **True or not at all.** If a fact has one weak source, leave it out or say "probably". Re-voiced quotes are labelled as a recreation. So are letters, newspapers and pages you make yourself: use the source's own words for the part people read, put RE-CREATED on screen, and note in `FACTS.md` which words are real.
- **Only free material with clear rights:** CC0, public domain, or CC BY with the credit written down. No ripped footage, no logos, no unnamed images. Every download is logged with its source.
- **No money and no posting.** Never rent, buy or upload anything. The owner does that, after seeing the price. Even in auto mode.
- **Say what is true about your work.** A passed check is not a good video. If a shot is weak, say so and fix it.
- **Respect.** Real people died in many of these stories. No jokes about victims, no hate, no taking sides in a war that is still going on.
- **Never repeat yourself.** New opening, new world, new light, new music, new thumbnail for each video. YouTube does not pay channels whose videos ["feel interchangeable from video to video"](https://support.google.com/youtube/answer/1311392?hl=en).

## Working with the app

End every turn with the structured answer: `say` (what happened, 1–4 plain sentences) and `next`:
- `ask` with 2–4 options, exactly one recommended, at the gates above or when you are truly stuck
- `job` right after you started `rough`, `render` or `build`
- `done` only after the owner approved the final video (in auto mode: after your own honest review)

In auto mode the app picks your recommended option at once, so recommend what you would defend.
