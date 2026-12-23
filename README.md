# mgd: motion graphic designer

> **Easiest way to install:** [video-skills](https://github.com/aashath0317/video-skills) has this skill together with the 2D and 3D skills it needs, and an installer you double-click.

A skill for Claude Code. You give a script or an idea; Claude writes the storyboard, waits for your approval, then
builds the video in Adobe After Effects, adds voice and sound effects, and delivers the files.

The timing, easing, transitions and script structure it uses were measured on about 200 professional
motion-graphics videos. This repository holds the numbers, not the videos.

## Install

Windows, in a terminal:

```bash
git clone https://github.com/aashath0317/mgd "%USERPROFILE%\.claude\skills\mgd"
```

Then open Claude Code (any account) and say:

> Set up the mgd skill.

Claude checks the PC, tells you what is missing, and asks before it installs the Python packages (200 MB download).

To update later:

```bash
git -C "%USERPROFILE%\.claude\skills\mgd" pull
```

No git? Use **Code > Download ZIP** on GitHub and unzip it so that this file exists:
`C:\Users\<your name>\.claude\skills\mgd\SKILL.md`

## What the PC needs

| Thing | Needed for | Notes |
|---|---|---|
| Claude Code (desktop app or terminal) | everything | The skill is a folder on the PC, not part of an account. |
| Windows 10 or 11 | the After Effects build | The scripts that drive After Effects are Windows only. |
| Python 3.10 or newer | all scripts | `winget install Python.Python.3.12` |
| ffmpeg | video and sound files | `winget install Gyan.FFmpeg`, then open a new terminal |
| Microsoft Edge or Google Chrome | the browser prototype | Edge is already on Windows. |
| Adobe After Effects (made and tested on 2027; other versions are not tested) | the real video and the .aep | Without it the video is drawn by the browser prototype: same timing and layout, no project to hand-edit. |
| An ElevenLabs account, key in the environment variable `ELEVENLABS_API_KEY` | voiceover and sound effects | You set the key yourself. Without it you give Claude the voice and effect files. |

## Use

> Use mgd. Make a 30 second video from this script: ...

Say the style (SaaS UI, 2D character, 3D, mobile app promo, collage, kinetic typography, logo promo), the length
and the format (16:9, 9:16). Claude writes the brief, the script and the storyboard and stops for your approval
before it builds anything. It asks you for the real logo and screenshots: it never draws a logo or a product screen
for a real brand.

## What is here

| Folder | What |
|---|---|
| `SKILL.md`, `references/` | The instructions Claude follows. `references/scripts.md` has the script formula per style. |
| `scripts/` | Spec compiler, browser prototype, After Effects builder, render check, sound, delivery, setup. |
| `knowledge/` | Measured playbook, statistics, eases, script structure per style, and a structure-only storyboard of every analysed video. |
| `templates/` | Brief, script, storyboard and starter spec. |

The storyboards in this public copy carry structure only (scenes, timing, beats, word counts, moves). The wording of
the reference videos is not included. The reference videos, their frames and clips are not included either.

## Limits

- Tested on one PC. The install was tested by unpacking into an empty folder, not on a second machine.
- Analysing new reference videos and the training lessons need the video library and several GB of extra tools;
  they are not set up by this repository.
- Beat names in the storyboards (hook, problem, feature ...) are guesses from keywords and position.
