# ERA Ontology: one shared language for European rail data

The introduction to the ERA Ontology webinar of 3 December 2026, for everyone who shapes, uses or benefits from
railway information. It takes 8 slides to cover:
- the problem;
- what the ontology does;
- why it matters;
- how to engage;
- its identity card;
- governance and identifiers.

It closes with a thank-you slide that gathers the reference links.

There are two versions of the same deck:

| Version | Where |
|---|---|
| Slidev, in the browser | <https://gatemezing.github.io/onto-dissemination/era-ontology-webinar-intro/> |
| PowerPoint, editable | [`public/ERA_Ontology_Webinar_Introduction.pptx`](public/ERA_Ontology_Webinar_Introduction.pptx), also served next to the slides |

Both carry the source notes of the original draft as speaker notes. In Slidev, press `p` for the presenter view.

```sh
cd era-ontology-webinar-intro && npm ci && npx slidev slides.md     # present
npm run build                                                        # → dist/, works at any path on any static server
python3 era-ontology-webinar-intro/tests/check_deck.py              # build, then serve offline at a root and a sub-path
```

## What the slides rely on

- **Look.** The ERA look of the other decks in this repo:
  - ERA blue (`#004493`, the background of the ERA Ontology logo) and EU yellow;
  - one colour each for OWL, SKOS and SHACL;
  - a railway line with stations as the recurring figure: the cover's three themes, the five ways to engage, the
    governance process, and the closing slide's completed line.
- **No external requests.** Source Sans 3 (SIL OFL 1.1) ships with the build, from `@fontsource/source-sans-3`.
  Icons are Phosphor icons compiled into the build.
- **Pictures.** The photographs are the draft's Microsoft Copilot illustrations, cropped for each slide. On the
  cover, two small Swiss flags were retouched to plain stone and sky, leaving the EU flag on the border stone.
  The draft's governance illustration is not used: its corner text was garbled, and it named a "Decision Board"
  where the slide says "CCM Ontology Board".
- **Facts checked against the published ontology and ERA's own pages.**
  - Release: v4.0.0, 23 November 2026.
  - Licence: `cc:license` is Decision 2017/863, which is EUPL v1.2.
  - Legal basis: ERA's terminology pages give Article 4(8) of Directive (EU) 2016/797 as the legal basis of the
    ERA Vocabulary and Ontology.
- **To confirm before reuse: the `dy6` patterns on slide 7.**
  - The extension pattern is `http://data.europa.eu/dy6/def/{prefix}/` and the SKOS concept pattern is
    `http://data.europa.eu/dy6/id/concepts/{concept}`.
  - Both come from the draft's source slides.
  - No IRI starting with `http://data.europa.eu/dy6/` is published today, on the production graph or on UAT.
    ERA's concepts are published as `http://data.europa.eu/949/concepts/…`.
