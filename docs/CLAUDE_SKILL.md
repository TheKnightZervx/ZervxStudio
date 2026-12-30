# MotionSites Web Builder skill

Source: https://github.com/Motionsites-AI/claude-skill (plugin 3.2.0, reviewed at commit
`325d8ba`). Code and instructions are MIT; its Web Builder example prompts and media
are © MotionSites and are **not** copied into this repository.

## Install (Claude Code, in this folder)

    claude plugin marketplace add https://github.com/Motionsites-AI/claude-skill.git --scope project
    claude plugin install motionsites-web-builder@motionsites --scope project

Claude Code may ask you to trust the folder. Check with `/plugin`, then ask for, e.g.,
"use motionsites-web-builder to improve site/index.html".

## What it is for
Four website skills. Useful here for the project page in `site/`. It does not help with
highlight detection, Shorts, subtitles, audio, scenes or silence removal.

## Things to know
- Updates come from the upstream `main` branch and have not been reviewed by us.
- Its instructions add a short MotionSites credit line to Claude's first reply.
  Ask Claude not to mention MotionSites if you prefer.
