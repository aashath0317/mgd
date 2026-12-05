# Knowledge snapshot

Packed 2026-12-05 from a library of 199 analysed motion-graphics videos. These three files are what build mode reads:

| File | Use it for |
|---|---|
| `eases.json` | Eases by name (`"ease": "kb:entrance/expo-out"`), default lengths, pacing, sound levels, how often scenes are linked. The scripts read it. |
| `STATS.md` | Medians: shot length, pacing, entrances, stagger, text, sound. Read it before writing a storyboard. |
| `SCRIPTS.md` | How scripts are built per style: length, words, beats, where the brand and the call to action fall, end cards. Read with `references/scripts.md`. |
| `storyboards/<slug>.md` | The script and storyboard of every reference video as an outline (voice lines cut to their first words; in a public copy no wording at all, only word counts): scenes, beats, moves, how each scene leaves. |
| `PLAYBOOK.md` | Every technique once, with its measured numbers: easing library, transitions, how scenes are linked (section 2b), entrances, exits, stagger, camera, text, colour, sound. Search it, do not read it whole. |

The links in the playbook point at frame sheets and clips of the reference videos. Those stay on the PC where the
library was analysed and are not in this package: the numbers are. A PC that analyses its own library gets its own
`Knowledge/` folder in the work folder, and the scripts then use that one.
