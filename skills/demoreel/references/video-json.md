# video.json

```json
{
  "project": "Project name",
  "team": ["Ann Lee", "Bo Chen"],
  "one_liner": "What it does, in one sentence.",
  "event": "Hackathon name",
  "music": "music/track.mp3",
  "music_start": "auto",
  "beats": [ ... ]
}
```

`music` is relative to the work folder or absolute (`HV music` sets it). `music_start` is `"auto"` (the
track's lift is lined up with the first clip) or the number of seconds to skip.
The intro (3 s) and outro (5 s) are added automatically; do not list them.

## Beat kinds

Every beat needs a unique `id` (it names the segment file) and a `kind`. The id is a plain name such as
`demo1`: not `.` or `..`, and no `/`, `\` or `:`.

### title

```json
{"id": "problem", "kind": "title", "dur": 4.5, "eyebrow": "The problem",
 "text": "A spinner says *nothing.*", "sub": "optional smaller line"}
```

Type size follows the length of `text` (16 characters or fewer is largest). Keep it under about 50
characters; longer lines get small. `*...*` marks the gradient emphasis.

### clip

```json
{"id": "demo1", "kind": "clip", "src": "clips/demo1.mp4",
 "kicker": "01 · Ask", "caption": "Ask in *plain words.*",
 "nameplate": {"name": "Ann Lee", "role": "Backend"},
 "frame": "panel", "sketch": "what the recording shows (storyboard only)"}
```

- Duration is the clip's own length unless `dur` is set (shorter than the clip cuts it; a longer `dur` is
  ignored with a note, because the picture would freeze on the last frame).
- `frame: "panel"` (default): the recording sits in a rounded panel on the dark ground, sized to fit, with
  the kicker above and the caption below. Any aspect ratio works; very wide strips leave empty space, so
  crop closer to 16:9 when you can.
- `frame: "full"`: the recording covers the frame (use for camera footage or true 16:9 full-screen UI);
  caption sits over a bottom gradient. Without caption and nameplate it bypasses HyperFrames.
- `nameplate` in a panel is one centred line, "Name · Role", under the caption. On a `full` frame it is a
  lower third, bottom left, shown for about four seconds; with a caption as well it moves to the top left.

### team

```json
{"id": "team", "kind": "team", "dur": 4, "eyebrow": "optional, default: Built at <event>"}
```

Project name, one-liner and the `team` names from the top of the file.

### custom

```json
{"id": "flow", "kind": "custom", "dur": 6, "html": "custom/flow.html", "css": "custom/flow.css",
 "js": "custom/flow.js", "media": "custom/flow.media.html", "assets": "custom/flow_assets",
 "sketch": "diagram draws itself left to right"}
```

See `graphics.md`.
