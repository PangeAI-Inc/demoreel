# Custom motion graphics (HyperFrames)

Use a `custom` beat when a moment needs more than a title or a recording: the project's own UI components
animated large, a flow diagram that draws itself, a number counting up. Keep it to one or two per film;
real recordings carry the proof.

A custom beat supplies fragments that the script wraps in the standard page (1920x1080, Onest, the dark
ground, GSAP 3.15, a paused timeline `tl`, helpers):

- `html`: markup placed inside the graphics layer. Add `<div class="glow" id="ga"></div><div class="glow" id="gb"></div>` for the corner glows.
- `css`: extra styles.
- `js`: timeline code. `tl` exists already; do not create or register another. Helpers:
  `rise(selector, at, each)` (words or items rise in with a stagger), `show(selector, at)`, eases `O`
  (`expo.out`) and `IO` (`expo.inOut`).
- `media`: optional `<video>` tags placed at root level, outside the graphics layer. Each needs
  `class="clip" data-start data-duration data-track-index muted playsinline` and `src="assets/<file>"`.
- `assets`: a folder whose files are copied next to the composition as `assets/<file>`.

Useful classes from the base: `.full`, `.stack` (centred column), `.eb` (eyebrow), `.ti` (title),
`.sub`, `.cap`, `.g` (gradient text), `.w` (a word that starts hidden, for `rise`), `.panel`.

## Rules that save a render

- Animate `x`, `y`, `scale`, `rotation`, `opacity`. HyperFrames rejects tweens on `left`, `top`, `width`.
- Do not tween `scale` on live text; it shimmers. Bring text in with opacity and `y`.
- Every change needs a cause: a click, the previous element finishing, a pointer arriving.
- Components enter once and settle flat. If two cards sit side by side they start in the same default
  state; a hover or pressed state appears only when the pointer gets there.
- A click must open something real (a recording, the next state), never a dead end.
- Opacity fades on a large light panel over the dark ground read as a broken placeholder; snap opacity in
  one or two frames and let position do the easing.
- The composition is deterministic: no `Math.random()` without a seed, no timers, no network at render.

## Using the project's own components

The most convincing UI graphic is the real component, cloned: render the app, copy the element's
`outerHTML` with computed styles inlined (a small Playwright or puppeteer script), and embed that HTML in
the beat with the app's own font file. Redrawn imitations of a UI always look slightly wrong. Reset any
hover or focus state the clone captured.

## Preview and debug

Each beat's project is `hf/<id>/`. `npx hyperframes@0.9.7 preview hf/<id>` opens it in the studio;
`render.log` in the same folder has the last render's output. `HV build <dir> --only <id>` re-renders one
beat and re-joins the film.
