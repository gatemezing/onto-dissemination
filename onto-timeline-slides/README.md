# onto-timeline slides

A 16-slide introduction to [onto-timeline](../onto-timeline/), the ERA ontology release roadmap simulator, and to the
domains it must place: which are mandatory because of ERA's draft Single Programming Document 2027–2029 (SPD), which
because of EU law, and which are our own plan. The ERA logo is top left on every slide.

**Live:** https://gatemezing.github.io/onto-dissemination/onto-timeline-slides/ (a slide: `#/5`), and the PowerPoint
version at https://gatemezing.github.io/onto-dissemination/onto-timeline-slides/onto-timeline.pptx. The Pages workflow
builds the Slidev deck and copies the committed `onto-timeline.pptx`: after a change, run `npm run pptx` and commit
the file.

The deck comes in two formats built from one data file, [`data/deck-data.json`](data/deck-data.json):

| Format | Source | Build |
|---|---|---|
| Slidev | [`slides.md`](slides.md), [`components/`](components/), [`slide-top.vue`](slide-top.vue) (logo, footer, page number) | `npm run dev`, `npm run build`, `npm run export` (PDF) |
| PowerPoint | [`build-pptx.cjs`](build-pptx.cjs) (pptxgenjs) | `npm run pptx` writes `onto-timeline.pptx` |

Run `npm install` first. Both decks have the same titles and speaker notes; edit a table, a date or a badge in
`deck-data.json` and rebuild both.

## The three drivers

Every domain carries one or more badges:

- **LEGAL**: an EU legal act requires the content or sets the date (Telematics TSI, MMTIS, the RINF Regulation;
  military mobility once its regulation is adopted).
- **SPD**: an output of the draft SPD, with its page. A 2027 output is due by 31 December 2027 unless the SPD gives a
  month; a 2027–2029 ambition by 31 December 2029.
- **PLAN**: our own target, an assumption, or work the SPD does not name.

The figures (release dates, margins, counts) come from the simulation with the default settings of
[`../onto-timeline/config.js`](../onto-timeline/config.js), and the SPD mapping from
[`../onto-timeline/SPD-CROSSCHECK.md`](../onto-timeline/SPD-CROSSCHECK.md), as of 10 December 2026. When the plan
changes, update `deck-data.json` from the app and rebuild. `public/assets/roadmap-2027.png`, `roadmap-2028.png` and `roadmap-2029.png` are
screenshots of the app's roadmap card for each year (light theme, resized to 1600 px wide).

Dates marked † come from secondary sources and are still to be checked against the legal text.
