# 3D Shorts Studio

Make 3D story Shorts on your own computer. You talk to Claude, pick an idea, and watch it build the scenes in Blender.

## Start

1. Download this folder (green **Code** button, **Download ZIP**, then unzip it), or `git clone` it.
2. **Windows:** double-click `Start.cmd`. **Mac:** open Terminal in the folder and run `sh start.sh`.
3. Your browser opens the studio. Follow the five setup steps. The first one installs what is missing.

If Windows says it protected your PC, choose **More info**, then **Run anyway**.

## What you need

- A **Claude plan** (Pro or Max). Claude does the thinking and the building, and uses your plan's limit. Max is the comfortable choice.
- A **graphics card**. An NVIDIA card with 8 GB is a good start. The studio measures yours and tells you how long a video will take.
- About 15 GB of free space.

Everything else is free. These are optional, and you can add them any time in Setup:

| Extra | What it gives | Cost |
|---|---|---|
| YouTube key | Claude counts how many Shorts already tell a story | free |
| Freesound key | more real sounds | free |
| ElevenLabs key | a more natural narrator | paid |
| RunPod | rent a faster graphics card for one render | paid by the hour |

## How it works

1. **Give me ideas.** Type what you want, or nothing. With **Only stories nobody has told** on, Claude keeps only stories that have no popular Short yet.
2. **Pick one and confirm.** You see how long it will take before anything starts.
3. **Answer as it goes.** Claude shows you the script, then the look, then the final video. Press an answer or type your own.
4. **Watch.** Test shots appear on the right, then the live render with its percentage, time left and speed on your card.
5. **Download it and post it yourself.** The title, description and credits are written for you.

**Auto mode:** after you confirm an idea, Claude takes its own recommended answers until the video is finished. It still never spends money and never posts anything.

## Rent a faster card (optional)

Turn on RunPod in Setup. When a video is ready to render, press **Use a rented GPU**. You start the pod on runpod.io, paste its SSH line and set a spending limit. The studio sends the scene, brings the frames home as they finish, and stops at your limit. **Stop the pod yourself afterwards:** it charges until you do.

## Only want the know-how?

Copy `.claude/skills/shorts3d` into the `.claude/skills` folder in your home folder. Claude Code then knows the method in every project: finding a niche, untold stories, hooks, scripts, and what makes 3D look good.

## What stays private

Your keys (`.env`), channel, videos and settings stay on your computer, and git ignores them. The app answers only to your own browser. Claude can read this folder, search the web, write inside `videos/` and run the studio's one command. The scenes it writes are programs that Blender runs on your computer, as with any code you let Claude write.

## If something goes wrong

- **A render stopped:** press Continue. Finished frames are kept.
- **Claude's limit is reached:** the studio tells you when it comes back. Press Continue then.
- **Blender crashes in big scenes:** tell Claude "use fewer things in this shot".
- **Reading your channel from Chrome does nothing:** install the [Claude in Chrome](https://claude.com/chrome) extension and sign in with the same account, or paste the channel link instead.
- `node studio.mjs doctor` in a terminal shows what is missing.

## Good to know

Tested on Windows 11 with an RTX 3070 and Blender 5.3. The Mac and Linux paths are written but not tested yet. The studio's own code is free to use and change (MIT, see `LICENSE`). Other people's work in this repo keeps its own licence, listed in `THIRD-PARTY.md`.
