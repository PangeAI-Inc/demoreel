# demoreel

Say "make a video of our hackathon project" inside the project's folder and you get a one-minute film in the
PangeAI look: PangeAI intro, the project in action, the team, and a "Created with PangeAI" outro.

Read time: 3 minutes.

---

## What you get

- **One 60-second MP4**, 1920x1080, 30 fps, captions and music, no voiceover.
- **A fixed structure**: intro (3 s), hook, problem, project name, three to six clips of the product in action,
  result, team, outro (5 s).
- **Real recordings.** A web app is driven and recorded in a headless browser; anything else (desktop or
  mobile app, terminal, any browser you are signed in to) is captured with a plain screen recording. Then the
  clean seconds are cut out. No mock-ups, no fake camera moves over screenshots.
- **A storyboard first.** A low-fi hand-drawn `storyboard.html` with timings, so you agree on the beats before
  anything is recorded.
- **Music written to the cut.** With an ElevenLabs API key, `hv.py music` generates a score whose sections
  follow your film: quiet under the titles, a drop on the first product clip, a variation halfway, a resolve
  on the team card. Five styles. Or supply one track of your own, 60 seconds or longer.

**What it asks you for:** project name and team, one sentence about what it does, where it runs (URL or repo),
and which music to use. Everything else it finds in the project.

**What it refuses to do:**
- Generate paid images, video or music without telling you the price and getting a yes.
- Claim numbers, customers or speed the project does not have.
- Generate music without asking: it uses your own ElevenLabs minutes.

---

## Install

```
claude plugin install demoreel --marketplace PangeAI-Inc/demoreel
```

Or inside a Claude Code session: `/plugin marketplace add PangeAI-Inc/demoreel`, then
`/plugin install demoreel@demoreel`.

## Requirements

`ffmpeg`, Node.js with `npx` and Python 3. No browser has to be installed: HyperFrames 0.9.7 downloads its own
headless browser, which the web recorder reuses. `puppeteer-core` is fetched on first use into
`~/.cache/demoreel`.

The first run needs a network connection and downloads about 500 MB (HyperFrames, its browser and
`puppeteer-core`); on a clean machine the first recording and render took under a minute. Later runs work
from the caches.

## How it works

Everything runs through `skills/demoreel/scripts/hv.py`; the film is described by one
`video.json` in a `pangeai-video/` folder inside your project.

| Step | Command | Result |
|---|---|---|
| Preflight | `hv.py doctor` | whether ffmpeg, Node and Python are ready |
| Start | `hv.py init` | `video.json` with the default one-minute structure |
| Plan | `hv.py storyboard` | `storyboard.html` |
| Record | `hv.py webrec` (web app, headless) or `hv.py record` (screen, window or region of any app) | `rec/*` |
| Cut | `hv.py frames`, `hv.py clip` | `clips/*.mp4` |
| Build | `hv.py build` | `out/<project>_vN.mp4` |
| Music | `hv.py music` | a score generated to the cut's timings (needs `ELEVENLABS_API_KEY`) |
| Check | `hv.py sheet` | a contact sheet of the cut |

ffmpeg does the cutting. HyperFrames renders only the graphics (titles, the recording in its panel with
captions, team card, intro, outro), one small cached composition per beat.

## Licences

The code is MIT. The PangeAI logo and the intro and outro videos are not covered by MIT; see `LICENSE`
for their terms. The Onest font is under the SIL Open Font License (`skills/demoreel/assets/fonts/LICENSE.txt`).
The plugin bundles no music: the ElevenLabs Music Terms do not allow a collection of generated tracks to be
handed to third parties, so each user generates the score for their own film on their own account.

## Known gaps

- Tested on macOS only. Screen recording on Windows and X11 Linux goes through ffmpeg and is untested.
- 16:9 only; no vertical version yet.
