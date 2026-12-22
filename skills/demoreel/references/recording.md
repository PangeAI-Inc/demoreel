# Recording the product

## Route A: `webrec` (headless, scripted)

```bash
HV webrec <dir> --name demo1 --url <url> --steps rec/demo1.steps.json [--size 1600x900] [--scheme dark] [--realtime]
```

Opens the URL in a headless browser at 2x pixel density (a 1600x900 viewport records at 3200x1800), runs the
steps, and writes `rec/demo1.mp4` at 60 fps. `--name` is a plain file name, without folders or `..`.

Recording is frame by frame: the page runs ten times slower than normal (its clock, timers, animation
frames and CSS animations are all slowed together) and one frame is captured for every sixtieth of a second
of page time. Nothing is dropped, motion plays back at its true speed, and timings in the step list are
exact. A 10 s recording therefore takes about 100 s. Two things do not slow down with the page: the network
(a request that takes a second looks ten times quicker in the film, so loading states flash by) and media
elements such as `<video>`. For an app whose picture depends on a live server over time (streamed chat
tokens, a progress bar driven by a backend, video playback), add `--realtime`: that records the screen as
it happens and may drop frames on a busy machine.

Steps are a JSON array, one key per step:

| step | does |
|---|---|
| `{"wait": 1.2}` | hold, seconds |
| `{"focus": "css", "pad": 40, "aspect": "16:9"}` | scroll that element to the middle and report its rectangle as a `--crop` value; `pad` (CSS px) and `aspect` are optional and grow the rectangle |
| `{"start": true}` | begin recording here; everything before it is setup and is not in the file |
| `{"eval": "js"}` | run JavaScript in the page, e.g. to set state or `localStorage` |
| `{"move": T}` / `{"hover": T}` | glide the pointer there |
| `{"click": T}` | glide, press, release |
| `{"drag": [T, T]}` | press at the first, glide to the second, release |
| `{"type": "text", "delay": 45}` | type into the focused field, ms per key |
| `{"press": "Enter"}` | one key |
| `{"scroll": 600}` | smooth wheel scroll, pixels |
| `{"mark": "name"}` | note the time; printed in the result so you know where to cut |

`T` is a CSS selector, `"text=Visible label"`, or `[x, y]` in viewport pixels. `text=` looks at buttons,
links, tabs and inputs first (exact label, then a label that contains it; one that is on screen wins over
one that is not, then the first in the page)
and only then at other text. When a label appears more than once, use a CSS selector.

Example:

```json
[{"focus": "#demo .stage"}, {"wait": 1.2}, {"mark": "go"},
 {"click": "text=Run analysis"}, {"wait": 2.6}, {"click": "text=Back"}, {"wait": 2}]
```

`--steps` is looked up in the current folder first, then in the work folder. `--scheme dark` or `light`
sets the `prefers-color-scheme` the page sees.

The result line is JSON: `marks` (seconds into the recorded file) and `crops`; the line after it gives the
file's real length. Pass a crop straight to
`HV clip --crop`, and start the clip at the mark.

Good practice:

- Read the app's markup first and target stable selectors (ids, aria labels). A failed step is printed and
  skipped, so read the output.
- Put `focus` first. Later targets only scroll the page when they are off screen, so the crop stays valid.
- Focus on the smallest element that holds the action, with `aspect: "16:9"`. A crop of a whole wide stage
  leaves a small component in a long strip.
- Do the setup (theme switch, opening a tab, scrolling) before `{"start": true}` so the file begins on the
  moment that matters.
- Leave a wait after each action long enough for the animation to finish, plus a beat to read it.
- One recording per clip. Short recordings are easier to cut than one long tour.
- Pages that need a login: route B, or ask the user for a demo account and never type real passwords.
- A local file works as the URL too (`file:///.../index.html`).
- A scouting pass (`[{"wait":1},{"scroll":800},{"wait":1}, ...]` then `HV frames`) is a quick way to see
  what the app looks like before planning beats.

## Route B: `record` (plain screen recording)

For anything that is not a page you can script: desktop and mobile apps, a terminal, a game, or a site
that only works in the user's signed-in browser, whichever browser that is.

```bash
HV record <dir> --name demo1 --seconds 14                      # whole screen
HV record <dir> --name demo1 --seconds 14 --region 80,120,1440,900
HV record <dir> --name demo1 --seconds 14 --app Safari --back Claude   # macOS: that app's front window
```

- macOS uses `screencapture`; `--app` brings the app forward and records its front window (reading the
  window needs Accessibility permission; without it the whole screen is recorded). `--url` opens a page in
  that app first. `--back` returns focus to another app afterwards.
- Windows and X11 Linux use ffmpeg (`gdigrab`, `x11grab`); these two paths are untested. On Wayland, or
  whenever this fails, have the user record with the system tool and put the file in `rec/`.
- It records whatever is on screen for those seconds, so tell the user first, and run it in the background
  while the app is being used. If no file appears on macOS, the app running the command lacks Screen
  Recording permission (System Settings > Privacy & Security).

A screen recording contains things that must not reach the film: toolbars and tabs, notifications, the
user's name or avatar, a browser extension's overlays, a second pointer. Use `HV frames` and pick the panel
and the time window where none of them show, then crop to that panel.

## Cutting

```bash
HV frames <video> [--step 0.5] [--from 2 --to 9]
HV clip <dir> --src rec/demo1.mp4 --name demo1 --ss 2.1 --to 8.3 [--crop w:h:x:y] [--speed 1.5]
```

`frames` prints how tile positions map to seconds and source pixels; each tile is the exact frame at its
time. `--from` and `--to` zoom the sheet into a part of a long recording. `--speed` above 1 shortens slow
waits (a loading state), but never speed up typing or pointer travel so far that it looks unreal; 2x is
the ceiling. Clips come out at 60 fps, at most 1920 wide.
