# 3D Shorts Studio

A small local app and a skill for making 3D story Shorts with Claude and Blender. The way of working is in `.claude/skills/shorts3d/SKILL.md`: read it before making, planning or fixing a video.

- People normally use the app (`Start.cmd` or `sh start.sh`, then http://localhost:4848). In a plain Claude Code chat, do the same steps and ask the gate questions in the chat.
- One command for everything: `node studio.mjs` (run it alone for the list), from this folder.
- Folders: `videos/<slug>/` one per video · `engine/` the Blender kit, render tools and template · `app/` the app · `assets/` free models, skies, textures, sounds · `channel/profile.json` the owner's channel and niche, `channel/LESSONS.md` the numbers and lessons of their videos · `data/` settings and the running job. `videos/`, `channel/`, `data/` and `.env` are private and never committed.
- Making a video changes only `videos/<slug>/`. Change `engine/` or `app/` only when the owner asks you to improve the studio itself.
- Never read, print or ask for keys: they live in `.env` and are typed in the app under Setup.
- Never spend money, rent a GPU or publish. The owner does that.
- `rough`, `render` and `build` run in the background. In the app, end your turn with `next: "job"` and it wakes you. In a plain chat there is nobody to wake you: add `--wait`, or look with `status`.
- Lessons are written with `node studio.mjs lesson`, never by editing the file.
- One Blender job at a time; they share the graphics card. `rough` and `still` can also draw on the processor (`--cpu`).
