---
name: demoreel
description: Turn a hackathon project into a 60-second PangeAI-style video - PangeAI intro, the project cut from real screen recordings with titles and captions, team card, "Created with PangeAI" outro, music from the user. Use whenever someone wants a hackathon video, demo video, submission video, pitch clip or "one-minute video of my project" for a PangeAI hackathon or in the PangeAI look, even if they only say "make a video of what we built" or "natoč video o našem projektu".
---

# demoreel

One minute, 1920x1080, 60 fps, captions and music, no voiceover:

`PangeAI intro (3 s) -> hook -> problem -> project name -> the product in action (real recordings) -> result -> team -> "Created with PangeAI" (5 s)`

Everything runs through one script. `HV` below means `python3 <this skill>/scripts/hv.py`.
The work folder is `pangeai-video/` inside the user's project; `video.json` in it is the whole film.

Needs: `ffmpeg`, `node`/`npx` (HyperFrames 0.9.7 is fetched by npx) and Python 3 (`python` on Windows). No
browser has to be installed: web recording uses the headless browser HyperFrames downloads for itself.

## 0. Check the machine

```bash
HV doctor
```

It checks ffmpeg, Node and Python and says how to install what is missing. Tell the user before the first
recording or build that it downloads about 500 MB into their home folder (`~/.npm`, `~/.cache/hyperframes`,
`~/.cache/demoreel`) and needs a network connection; everything else stays inside the project's
`pangeai-video/` folder.

## 1. Ask once, then find the rest yourself

Send one short message asking for:

1. project name and team (names as they should appear)
2. one sentence: what it does and for whom
3. where it runs: a URL (localhost is fine) or the repo
4. any footage or images of their own (optional)
5. **music: a track from the library, a score generated for this film, or one track of their own**

Everything except the music choice you can recover from the project: read the README and the code, start
the app the way the README says, look at it.

**Music.** Three ways, offered in this order; the user picks, you never pick silently:

```bash
HV music                                   # list the library and the score styles
HV music pangeai-video --track clearpath   # a track from the PangeAI library
HV music pangeai-video --score lift        # score generated to this cut with ElevenLabs
```

- **Library** (default): ten tracks picked by PangeAI for product demos, eight instrumental and two with
  wordless vocal chops; none has sung lyrics, so nothing fights the captions. The list shows which is
  which. The chosen file is downloaded from PangeAI's music folder into `pangeai-video/music/`. If the
  download is refused, the folder is not open to this machine: the message gives the folder link and the
  path to save the file to by hand.
- **Score** (needs `ELEVENLABS_API_KEY`, uses the user's own ElevenLabs music minutes, so get a yes first):
  five sections written to the film's timings, quiet under the titles, a drop on the first product clip,
  a variation halfway through the clips, a resolve on the team card, a final chord under the outro.
  Styles: lift, pulse, breathe, groove, horizon. Generate it once the clips are cut; again if the first
  clip moves.
- **Their own track**: set `"music"` to the file, 60 s or longer. Do not suggest named commercial songs.

With `"music_start": "auto"` (the default) the build finds where the track opens up and starts it so that
moment lands on the first product clip. Work with `--no-music` until the music is decided.

## 2. Plan the minute, as a storyboard

```bash
HV init pangeai-video --name "Project" --team "Ann, Bo" --line "What it does" --event "Hackathon name"
```

`--event` is optional; without it the team card is headed "The team" instead of "Built at ...".

Rewrite the `beats` in `video.json` for this project (schema: `references/video-json.md`). The template
lines start with `REPLACE:` and `build` refuses to run while any are left. Then:

```bash
HV storyboard pangeai-video
```

It writes `storyboard.html`: low-fi hand-drawn panels with timings. Show it and get a yes before recording.
The storyboard stays a sketch on purpose: it is there to agree on beats and order, and a polished frame
anchors the look too early. Never generate images for it.

Writing the beats:

- **Hook** (3-4 s): the feeling or the question, not the product name. **Problem** (4-5 s): one concrete pain.
  **Name** (3-4 s). **In action** (about 30 s): three to six clips of 4-7 s, each showing ONE thing with a
  caption of at most seven words. **Result** (4 s): what changed. **Team** (4 s).
- Mark the one or two words that carry a line with `*asterisks*`; they get the brand gradient. One emphasis
  per line, otherwise nothing stands out.
- Claim only what the project really does. No invented numbers, customers or speed promises.
- Text in the video is English unless the user asks otherwise.
- Lines wrap balanced on their own, so a title never leaves one orphan word; still keep titles under about
  50 characters and the one-liner under about 70.
- `storyboard` and `build` print the total; land between 55 and 62 s. Before anything is recorded, a clip
  counts at its planned `dur` (6 s when unset), so give every clip a `dur` while planning; once the clip
  exists its real length is used.

## 3. Record the product for real

Product moments are short real recordings of the running project. Never fake a camera move (zoom, pan,
push-in) over a still screenshot: it looks cheap and viewers can tell. If something cannot be recorded,
show it as a still panel that simply holds, or leave it out.

**Route A, for anything that runs in a browser: headless and scripted.** Needs no installed browser, no
extension and no screen permission, and gives a clean picture (no toolbar, no stray overlays):

```bash
HV webrec pangeai-video --name demo1 --url http://localhost:5173/ --steps rec/demo1.steps.json
```

The steps file drives the page; the script draws a pointer so every change on screen has a visible cause.
Details and step types: `references/recording.md`. Use `{"focus": "css", "pad": 40, "aspect": "16:9"}` on
the smallest element that contains the action; the result prints a ready `--crop` value for it. Pointer travel takes longer over longer distances and
rests briefly after a click, so plan about half a second to a second per move. The recorder runs the page ten times slower and captures every frame at 60 fps, so motion is smooth and at
its true speed however slow the machine is; a 10 s recording takes about 100 s.
An app that streams from a live server (chat tokens, progress from a backend) needs `--realtime`. A page
that should be recorded in its dark theme takes `--scheme dark`; steps before `{"start": true}` set the
page up without being recorded.

**Route B, for everything else: plain screen recording.** Desktop apps, mobile simulators, a terminal, a
site that needs the user's own login in whatever browser they use:

```bash
HV record pangeai-video --name demo1 --seconds 14 --app Safari
```

It records the whole screen, a `--region`, or on macOS the front window of any `--app`, while the user (or
you, with whatever control you have) works the app. See `references/recording.md`. A recording the user
made themselves with any tool works too: put the file in `rec/` and cut it.

Then find the clean window and cut it:

```bash
HV frames pangeai-video/rec/demo1.mp4
HV clip pangeai-video --src rec/demo1.mp4 --name demo1 --ss 2.1 --to 8.3 --crop 1632:908:1008:524
```

`frames` makes a contact sheet; look at it (Read the jpg) before choosing times. Start a clip no more than
0.3 s before its first action and end it when the last change has settled: a second of nothing at the head
of every clip is the most common reason a cut feels slow. Crop to the component or panel that matters, so
it fills the frame, rather than showing a whole page with small content.

Before using a recording, check that it shows nothing private: logged-in names and emails, tokens, real
customer or company data, other people's work. Use demo data, or crop it out.

## 4. Build

```bash
HV build pangeai-video            # full cut -> pangeai-video/out/<project>_vN.mp4
HV build pangeai-video --no-music # silent working cut while the track is missing
HV build pangeai-video --only demo2
HV sheet pangeai-video            # contact sheet of the newest cut
```

How it is put together, and why:

- **ffmpeg does the cutting.** Segments are joined with a `filter_complex` concat and re-encoded
  (`setsar=1,fps=60,format=yuv420p` per input). `-c copy` concat silently freezes frames when segments come
  from different encodes.
- **HyperFrames only renders graphics**: title cards, a recording inside its panel with kicker and caption,
  the team card, intro and outro. Each beat is its own small composition in `hf/<id>/`, cached, so a change
  to one beat re-renders one beat.
- A clip with `"frame": "full"` and no caption skips HyperFrames and goes through ffmpeg alone.
- Music is trimmed to the film, brought to a steady level without flattening its dynamics, faded in
  (0.4 s) and out (2.5 s). `music_start` in `video.json` is `"auto"` (lift lands on the first clip) or a
  number of seconds to skip. A track shorter than the film is looped, with a note.
- Intro and outro are ready-made files in `assets/` (`HV brand` re-renders them from the logo block).

Always look at the sheet after a build. Things to catch: text running off or wrapping badly, a crop that
drifted, a panel that is mostly empty space, a caption that repeats the kicker.

For a beat the standard kinds cannot express (animated UI built from the project's own components, a
diagram that draws itself), use a `custom` beat: `references/graphics.md`.

## 5. Review, then fix

Review the contact sheet (`HV sheet`) against the checklist in `references/review.md`, and check each
finding on the frames before changing anything.

Paid generation (images, video, voices) is not part of this template. If the user asks for a generated
shot, tell them the price first and wait for a yes.

## The look

These are fixed by the script; keep to them in custom beats too.

- Near-black ground `#0A0B0B` with two soft corner glows; Onest; all text solid white. Emphasis is the brand
  gradient `#37E1FB -> #ACC893`, never grey or translucent text.
- UI enters once (a short rise), settles flat and sharp, then plays untouched. No tilt, no blur on UI.
- No hexagons as decoration, no shapes drawn over footage, no visible 3D renders.
- Lower thirds (`nameplate`) carry a name and a real job title or role.
- No real customer names or data, no photos or likeness of real people without their consent.
- "PangeAI" is one word with a capital P and AI.

## Files

- `scripts/hv.py` - everything above. `scripts/record_web.mjs` - the headless recorder behind `webrec`.
- `assets/intro.mp4`, `assets/outro.mp4`, `assets/brand/logo_block.html`, `assets/fonts/onest-var.woff2`
- `references/video-json.md` - beat kinds and fields
- `references/recording.md` - step lists, plain screen recording, cropping
- `references/graphics.md` - custom HyperFrames beats and their gotchas
- `references/review.md` - the review step
