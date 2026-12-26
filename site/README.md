# MedBill Bench landing page

A static site. No build step, no outside requests.

## Preview

```
python3 -m http.server 8000 --directory site
```

Open http://localhost:8000. Opening `site/index.html` directly also works.

## Sync the numbers

```
python3 site/scripts/sync_leaderboard.py
```

It reads the result files, the probe files and `data/manifest.json`, and writes two files with the same data: `data/leaderboard.json` and `js/leaderboard.fallback.js` (used on file:// or if the JSON does not load). It writes nothing outside `site/`.

A v3 model shows up only after a finished run with all 30 cases graded. An invalid answer counts as a miss. The same rule holds for the dispute track with 20 scenarios. Partial runs are never written. The four-step pipeline above the score tabs (`js/pipeline.js`) works out every status and score from the same JSON. While the v3 run is still going, the v3 tab shows the finished runs plus a "Live v3 model run in progress" note.

Change by hand when the facts change: the trap examples in `js/trap-data.js`, the five animations, trap chips, patient stories and glossary in `index.html`, the chart explanations in `js/leaderboard.js`, the color cut-offs in `js/pipeline.js`, and the table and case counts in the hero, trap explainer and method text of `index.html`.

## How the visuals work

* The five animations in "Why bills go wrong" are CSS loops in `css/why.css`. Each element's plain style is the end state, so reduced motion and no-JavaScript both show the ending. `js/minis.js` runs a loop only while it is on screen.
* Each story in `index.html` has four `.beat` items. `js/stories.js` shows one at a time and keeps the bill next to the rule on beat 3. Without JavaScript they stack.
* Inline terms are `<button class="gl" data-g="ncci">`. The tooltip text comes from the matching `g-ncci` entry in the glossary drawer, so each definition lives in one place.

## Publish

Serve this folder with GitHub Pages. All paths are relative and `.nojekyll` is in place.

## Vendor files

* `vendor/three.classic.min.js`: Three.js 0.160.0 (MIT). It is `three.module.min.js` with its last export line turned into `window.THREE`, so it also loads from file://.
* `vendor/fonts/`: Atkinson Hyperlegible Next, weights 400 and 500, from the fontsource npm package 6.0.0 (SIL OFL 1.1). The license text sits next to them.
