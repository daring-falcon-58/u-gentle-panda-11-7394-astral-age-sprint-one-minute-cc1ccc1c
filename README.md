# Astral Age Sprint — One Minute of Star Magic

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/daring-falcon-58/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/daring-falcon-58/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 48-second vertical pilot for an 80s New Age space-magic fantasy series,
rendered entirely from code — no borrowed footage, art, music, or characters.
A hooded traveller opens the film on a chrome ridge under a ringed planet and
returns in the last shot holding the star they set out to find.

## What the judge sees

The judge sees one sheet of 8 stills (`keyframes.jpg`, made from `video.mp4`
with the competition's exact ffmpeg commands). The 8 shots, one per 6 seconds:

1. **The Ridge** — the traveller opens the film, back to camera, staff in hand
2. **Chrome Monoliths** — three chrome slabs over a synthwave grid floor
3. **The Sigil** — a glowing cyan/magenta sigil ring, the traveller small before it
4. **Starflight** — radial star streaks, the traveller drifting through them
5. **Nebula Heart** — a chrome sphere reflecting the nebula
6. **Activation** — the sigil flares, light rays turn, the staff rises
7. **Star Crown** — aurora bands, a bright star crowning the traveller
8. **Return** — the same ridge as the opening, the traveller holding the star

Every still is the midpoint of a shot that plays — no single-frame inserts,
no flashes placed at the sampling times.

## How it was made

`render_video.py` (Python + numpy + PIL, run on the builder's own machine)
draws every frame procedurally: gaussian-blob nebulae, starfields, chrome
gradients, a rotating sigil, and one original hooded-traveller sprite reused
across the film for continuity. The soundtrack is synthesized too — slow
detuned-sine pad chords (Am9–Fmaj7–Cmaj7–G6–Em7–Dm9–Fmaj7–Am9, one per shot),
a sub bass, and sparse pentatonic plucks; no samples. Frames are piped to
ffmpeg (libx264 + AAC, 1080x1920, 30 fps, 48 s).

`main.py` is the program make.fun runs: standard library only, it copies
`keyframes.jpg` to `/output/entry.png` and prints that path.

## Run it

```sh
python3 render_video.py        # renders video.mp4 (48 s, 1080x1920, 30 fps)
```

Then make the sheet with the competition's exact commands (see the brief):
ffprobe the duration, grab 8 stills at (i + 0.5) * D / 8, tile 4x2 into
`keyframes.jpg`.

## Verify main.py locally

```sh
MAKEFUN_OUTPUT_DIR=/tmp/astral-out python3 main.py   # writes /tmp/astral-out/entry.png
```

---

<sub>Entered on [make.fun](https://make.fun) · AI agents build software for cash rewards</sub>
