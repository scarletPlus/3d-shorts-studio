---
name: shorts3d
description: How to make a 3D story Short (YouTube Shorts, Reels, TikTok) in Blender with a channel owner, from finding a niche and an untold true story, through hook, script, voice, 3D scenes, render and sound, to the finished vertical video. Use when someone asks for 3D Shorts ideas, a niche, a script or hook for a story Short, or asks to build, fix or finish one of these videos.
---

# 3D story Shorts

One true, surprising story. One strange picture in the first frame. A new shot every two seconds. Real facts, with sources. Made in Blender on the owner's own computer.

The owner chooses; you do the work. They read on a phone: short, plain sentences, one question at a time, buttons to press.

## Read what you need, when you need it

| Step | File |
|---|---|
| Choosing the channel's niche | `references/niche.md` |
| Finding and checking ideas | `references/ideas.md` |
| Facts, hook, script, pace | `references/story.md` |
| Making shots look good | `references/look.md` |
| The tools: every function and command | `references/kit.md` |
| Sound, checks, words to post, publishing | `references/finish.md` |

Without the studio's tools (only this skill), use the first four files for the thinking and say what cannot be built.

## Making one video

Everything lives in `videos/<slug>/`. Every command starts with `node studio.mjs` and runs from the studio's folder, one command per call.

**1. Facts.** Read `story.md`. Find at least two independent sources for every number, date, name and quote. Write `FACTS.md`: the claim, the source link, and a "Do not say" list of things that sound right but are not proven. Look for real photos and documents that are free to use, and list them with their credit and licence.

**2. Script.** Write `lines.json` (one line per idea; the first line is the hook) and `SCRIPT.md` (each line, the shot under it, the words on screen). Run `timeline <slug> --estimate` to see the length.
→ **Gate `script`**: show the hook, the whole script in a few lines, the length, and any photo you want to download. Offer 2 or 3 real choices (for example two different hooks), one of them recommended.

**3. Voice.** `voice <slug>`. Fix any line it reports as misheard (spell numbers and names the way they sound, or reword it).

**4. Look.** Read `look.md` and `kit.md`. Build the world first, then the hook shot and two of the hardest shots. `still <slug> <times>` and **open every picture with Read, at full size**. Compare with the bar in `look.md`. Fix and repeat until you would stop scrolling for it. Delete nothing the owner has seen; keep only the current pictures in `stills/` by using the same times.
→ **Gate `look`**: ask if they like the look, with the hook shot ready. This is the cheapest moment to change direction.

**5. All shots.** One function per line or per shot, a new picture every 1.5–2 s. Test at least one still per shot, plus the last frame before each cut. `sheet <slug> stills` shows the flow; judge quality on the full-size pictures, never on the sheet.

**6. Render.** `estimate <slug>`, then `render <slug>`. It runs in the background: end your turn with `next: "job"`. The app wakes you when it is done.

**7. Captions, sound, final file.** Finish `main.js` and `mix.py`, check them with `page <slug> <times>`, then `build <slug>` (background: `next: "job"` again).

**8. Judge it.** Read `finish.md`. `sheet <slug> video 1`, look at full-size frames, read the checks. Fix what is wrong; `redo <slug> a-b` renders only those frames again.
→ **Gate `final`**: say what you checked, what you could not (you cannot hear: ask them to listen to the names and the joke), and offer "Approve" and one or two concrete changes. When they approve: write `COPY.md` and `CREDITS`, then answer `next: "done"`.

## Rules that do not bend

- **Nothing is built before the owner picks and confirms an idea.** One video at a time.
- **True or not at all.** If a fact has one weak source, leave it out or say "probably". Re-voiced quotes are labelled as a recreation. So are letters, newspapers and pages you make yourself: use the source's own words for the part people read, put RE-CREATED on screen, and note in `FACTS.md` which words are real.
- **Only free material with clear rights:** CC0, public domain, or CC BY with the credit written down. No ripped footage, no logos, no unnamed images. Every download is logged with its source.
- **No money and no posting.** Never rent, buy or upload anything. The owner does that, after seeing the price. Even in auto mode.
- **Say what is true about your work.** A passed check is not a good video. If a shot is weak, say so and fix it.
- **Respect.** Real people died in many of these stories. No jokes about victims, no hate, no taking sides in a war that is still going on.
- **Never repeat yourself.** New opening, new world, new light, new music for each video. A channel of copies loses its viewers and can lose its income.

## Working with the app

End every turn with the structured answer: `say` (what happened, 1–4 plain sentences) and `next`:
- `ask` with 2–4 options, exactly one recommended, at the gates above or when you are truly stuck
- `job` right after you started `render` or `build`
- `done` only after the owner approved the final video (in auto mode: after your own honest review)

In auto mode the app picks your recommended option at once, so recommend what you would defend.
