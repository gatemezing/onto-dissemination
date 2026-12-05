# Don’t miss the ontology train!

Five-minute Slidev opening for the European Union Agency for Railways webinar on 3 December 2026. Each slide has a timed script in its presenter notes.

## Slide plan

| Time | Stop | What the audience takes away |
| --- | --- | --- |
| 0:00–0:45 | Departure | Rail systems need a shared meaning for the data they exchange. The ERA Ontology provides it. |
| 0:45–1:55 | Three carriages | OWL defines railway concepts and relationships, SKOS supplies code lists, and SHACL checks data against rules. Track gauge illustrates all three. |
| 1:55–3:00 | At the border | The same gauge parameter can be compared across infrastructure and vehicle records to flag a route mismatch. |
| 3:00–4:20 | Where ERA uses it | RINF is live in the Knowledge Graph, more registers are migrating, and the Telematics TSI takes the model into passenger and freight data exchange. |
| 4:20–5:00 | Next stops | Hand over to the webinar’s discussion of governance, the roadmap and practical applications. |

## Present the deck

From this directory, run:

```bash
npm ci
npm run dev
```

Open the address printed by Slidev. Press `p` for presenter view and use the arrow keys to advance. The time windows in the notes include brief pauses. Screen-share the audience view.

## Host on a server

Extract `era-ontology-webinar-server.zip` into the directory where you want to serve the slides. Keep `index.html`, `assets/`, `fonts/` and the PDF together. The bundle uses relative asset paths, so it works at the server root or under a directory such as `/webinar/`. The server only needs to serve static files. [Vite build documentation](https://vite.dev/guide/build.html#relative-base)

| View | Example server path |
| --- | --- |
| Audience | `/webinar/` |
| Presenter with timed notes | `/webinar/#/presenter/1` |
| PDF backup | `/webinar/era-ontology-webinar.pdf` |

Anyone with access to the hosted deck can open its presenter view.

To rebuild the static files and PDF locally after editing the slides, run the commands below in this order. The build recreates `dist/` before the export writes the PDF there. [Slidev hosting guide](https://sli.dev/guide/hosting)

```bash
npm run build
npm run export
```

## References

- Webinar scope and event date. [ERA webinar](https://www.era.europa.eu/content/era-webinar-dont-miss-ontology-train)
- Knowledge Graph architecture, register status and governance. [ERA Knowledge Graph](https://www.era.europa.eu/domains/registers/era-knowledge-graph)
- Track gauge terms, coded values and validation requirements. [ERA Ontology v4.0.0](https://rinf.data.era.europa.eu/era-vocabulary/) and [RINF Application Guide](https://rinf.data.era.europa.eu/era-vocabulary/rinf-appGuide/)
- Application of register data to route checks. [ERA Route Compatibility Check](https://www.era.europa.eu/cs/node/553)
- Telematics adoption and message models. [ERA Telematics TSI Q&A](https://www.era.europa.eu/understanding-new-telematics-tsi) and [Telematics Application Guide](https://rinf.data.era.europa.eu/era-vocabulary/telematics-appGuide/)
- Palette, typography, logos and railway artwork adapted from the [KGSWC 2026 Slidev deck](../kgswc-2026-slides/). [Source Sans 3 license](public/fonts/OFL.txt)
