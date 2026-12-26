# 3D Shorts Studio

Make 3D story Shorts on your own computer. You talk to Claude, pick an idea, and watch it build the scenes in Blender.

## Start

1. Download this folder (green **Code** button, **Download ZIP**, then unzip it), or `git clone` it.
2. **Windows:** double-click `Start.cmd`. **Mac:** open Terminal in the folder and run `sh start.sh`.
3. Your browser opens the studio. Follow the five setup steps. The first one installs what is missing.

If Windows says it protected your PC, choose **More info**, then **Run anyway**.

Already have a copy? See [Get the newest version](#get-the-newest-version).

## What's new (26 December 2026)

- **A small moving version first.** Before the long render, Claude draws the whole video small and quick, with the voice and the sounds. You see the story move after minutes, not hours, while changes are still cheap.
- **The swipe check.** Claude lays the video out as rows of pictures, two for every second, and measures where the picture hardly changes. Those are the seconds where people swipe on.
- **A new page.** Your video as a row of scenes that you can play one by one, a list of all your videos, ideas you can save for later, and what to do next. While a video is being made you see how much of it is done, in percent and step by step.
- **A thumbnail maker.** Design the picture for a video from its own scenes, by hand or with Claude.
- **How did it do?** Type in the numbers after 24 hours, 48 hours and 7 days. Claude reads them before it plans the next video.
- **Comments.** Open a posted video and read its comments, with likes and views, and let Claude suggest answers. You post them yourself.
- **Better know-how.** Newer rules for ideas, hooks, pace, light, ground and camera, and new tools for scenes.

## What you need

- A **Claude plan** (Pro or Max). Claude does the thinking and the building, and uses your plan's limit. Max is the comfortable choice.
- A **graphics card**. An NVIDIA card with 8 GB is a good start. The studio measures yours and tells you how long a video will take.
- About 15 GB of free space.

Everything else is free. These are optional, and you can add them any time in Setup:

| Extra | What it gives | Cost |
|---|---|---|
| YouTube key | Claude counts how many Shorts already tell a story, and you can read your comments in the studio | free |
| Freesound key | more real sounds | free |
| ElevenLabs key | a more natural narrator | paid |
| RunPod | rent a faster graphics card for one render | paid by the hour |

## How it works

1. **Give me ideas.** Type what you want, or nothing. With **Only stories nobody has told** on, Claude keeps only stories that have no popular Short yet.
2. **Pick one and confirm.** You see how long it will take before anything starts.
3. **Answer as it goes.** Claude shows you the script, then the look, then the final video. Press an answer or type your own.
4. **Watch.** Every sentence of the script is a scene in a row. It fills up while Claude works: first a test picture, then the small moving version, then the finished picture. Play any part. On top you see how much of the whole video is done (script, voice, test pictures, small version, final pictures, sound, thumbnail), and during a render the percentage and the time left on your card.
5. **Make the thumbnail,** or let Claude make three to choose from.
6. **Download the video and post it yourself.** The title, description and credits are written for you.
7. **Come back with the numbers.** The studio tells you when: after a day, two days and a week. They go into `channel/LESSONS.md`, together with what you and Claude learned.

**Auto mode:** after you confirm an idea, Claude takes its own recommended answers until the video is finished. It still never spends money and never posts anything.

**What the swipe check cannot see.** It compares pictures, not stories. It does not know if a scene is boring, it does not hear the sound, a moving background counts as movement even when nothing happens, and a small important movement in a still picture can get a warning it does not deserve. Look at the rows yourself.

## Rent a faster card (optional)

Turn on RunPod in Setup. When a video is ready to render, press **Use a rented graphics card**. You start the pod on runpod.io, paste its SSH line and set a spending limit. The studio sends the scene, brings the frames home as they finish, and stops at your limit. **Stop the pod yourself afterwards:** it charges until you do.

## Only want the know-how?

Copy `.claude/skills/shorts3d` into the `.claude/skills` folder in your home folder. Claude Code then knows the method in every project: finding a niche, untold stories, hooks, scripts, and what makes 3D look good.

## What stays private

Your keys (`.env`), channel, lessons, videos and settings stay on your computer, and git ignores them. The app answers only to your own browser. Claude can read this folder, search the web, write inside `videos/` and run the studio's one command. The scenes it writes are programs that Blender runs on your computer, as with any code you let Claude write. When Claude suggests an answer to a comment it has no tools at all: it gets the comment, the title, description and facts of that video and your channel's name and niche, and nothing else.

## Get the newest version

Your videos, channel, settings and keys (`videos/`, `channel/`, `data/`, `.env`) are not part of the download, so an update does not touch them. Old videos keep working. Close the studio's black window first.

**With a ZIP, on Windows:**

1. Download the ZIP again and unzip it.
2. Open the new folder until you see `Start.cmd`. Select everything (Ctrl+A) and copy it (Ctrl+C).
3. Open your old studio folder, paste (Ctrl+V) and choose **Replace the files in the destination**.
4. Double-click `Start.cmd` in your old folder. If something new has to be installed, Setup says so.

Do it this way round. If you start fresh in the new folder, your videos and everything already installed stay behind in the old one.

**With a ZIP, on a Mac:** do not drag the folders in Finder: "Replace" there throws away the models you have downloaded. Unzip, open Terminal and type this with your own two folders: `cp -R new-folder/. old-folder/`

**With git:** `git pull` in the studio folder.

Only if you changed the studio's own code (`app/`, `engine/`): a ZIP writes over your changes, and git may refuse to pull. Ask Claude to keep them for you before you update.

## If something goes wrong

- **A render stopped:** press Continue. Finished frames are kept.
- **Claude's limit is reached:** the studio tells you when it comes back. Press Continue then.
- **Blender crashes in big scenes:** tell Claude "use fewer things in this shot".
- **The graphics card is busy or missing:** tell Claude "make the small version on the processor". It is slower and the light looks a little different.
- **The page looks odd after an update:** reload it with Ctrl+F5.
- **Reading your channel from Chrome does nothing:** install the [Claude in Chrome](https://claude.com/chrome) extension and sign in with the same account, or paste the channel link instead.
- `node studio.mjs doctor` in a terminal shows what is missing.

## Good to know

Tested on Windows 11 with an RTX 3070 and Blender 5.3. The Mac and Linux paths are written but not tested yet. The studio's own code is free to use and change (MIT, see `LICENSE`). Other people's work in this repo keeps its own licence, listed in `THIRD-PARTY.md`.
