# Install on another PC

This package makes Claude Code able to turn a script into a motion-graphics video: storyboard first, then the build.

## What the PC needs

| Thing | Needed for | Notes |
|---|---|---|
| Claude Code (desktop app or terminal), any account | everything | The skill is a folder on the PC, not part of an account. |
| Windows 10 or 11 | the After Effects build | The scripts that drive After Effects are Windows only. |
| Python 3.10 or newer | all scripts | python.org or `winget install Python.Python.3.12` |
| ffmpeg | video and sound files | `winget install Gyan.FFmpeg`, then open a new terminal |
| Microsoft Edge or Google Chrome | the browser prototype | Edge is already on Windows. |
| An ElevenLabs account, with its key in the environment variable `ELEVENLABS_API_KEY` | voiceover and sound effects | You set the key yourself. Without it you give Claude the voice and effect files. |
| Adobe After Effects (made and tested on 2027; other versions are not tested) | the real video and the .aep | Without it the video is drawn by the browser prototype: same timing and layout, no project to hand-edit. |

## Steps

1. Copy `mgd.zip` to the PC.
2. Unzip it into `C:\Users\<your name>\.claude\skills\` so that this file exists:
   `C:\Users\<your name>\.claude\skills\mgd\SKILL.md`
3. Start Claude Code (a new session) and say: **"Set up the motion video skill."**
   Claude runs the check, tells you what is missing, and asks before it installs the Python packages (about 200 MB).
4. Then say what you want, for example: **"Make a 30 second video from this script: ..."**
   Claude writes the brief, the script and the storyboard and stops for your approval before it builds anything.

## What is in the package, and what is not

- In: the scripts, the instructions, the measured knowledge (199 videos: playbook, statistics, eases, script formulas per style, a script and storyboard outline of every video), templates.
- Not in: the reference videos, their frame sheets and clips, projects, and the settings of the PC it was packed on.
- Analysing new reference videos and the training lessons need the video library and several GB of extra tools. They are not set up by this package.

Packed 2026-12-06.
