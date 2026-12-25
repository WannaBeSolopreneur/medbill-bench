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

A v3 model shows up only after a finished run with all 30 cases graded. An invalid answer counts as a miss. The same rule holds for the dispute track with 20 scenarios. Partial runs are never written. The step-by-step summary above the score tabs is built from the same JSON. While the v3 run is still going, the v3 tab shows the finished runs plus a "Live v3 model run in progress" note.

Change by hand when the facts change: the trap examples in `js/trap-data.js`, the trap explainer, patient stories, score summary and glossary in `index.html`, the chart explanations in `js/leaderboard.js`, and the table and case counts in the hero, trap explainer and method text of `index.html`.

## Publish

Serve this folder with GitHub Pages. All paths are relative and `.nojekyll` is in place.

## Vendor files

* `vendor/three.classic.min.js`: Three.js 0.160.0 (MIT). It is `three.module.min.js` with its last export line turned into `window.THREE`, so it also loads from file://.
* `vendor/fonts/`: Bricolage Grotesque, Instrument Sans and IBM Plex Mono (SIL OFL 1.1). License texts sit next to them.
