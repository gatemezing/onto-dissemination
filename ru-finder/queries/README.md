# Railway undertakings in Europe and on the Scandinavian–Mediterranean corridor

Two questions, answered on 6 December 2026: how many railway undertakings (RUs) operate in Europe, and which
operate on the Scandinavian–Mediterranean corridor.

## How many RUs?

| Answer | Number | Source |
|---|---|---|
| Declared in ERA's organisation code register: an RU role and a code that is not revoked | 2,306 | `ocr-ru-totals.rq` |
| Holders of a single safety certificate in force (1,167 certificates) | 1,124 | `scanmed_from_certificates.py` on the ERADIS scrape |

The certificate is the better answer to "operating". It is the legal permission to operate, per country and
type of operation (Directive (EU) 2016/798), although it means "authorised", not "running trains". The register's
role is self-declared and may be out of date. Its country is the registered address, and it covers about 70
countries, some outside Europe (`ocr-ru-by-country.rq`). The register uses four RU roles (`ocr-role-concepts.rq`):
RU (generic), RU-1 passenger, RU-3 freight and RU-7 shunting. For each organisation of the register,
`../organisation-roles.csv` gives freight, passenger and shunting from its certificate, licence or declared role.

## Which RUs operate on the corridor?

The knowledge graph cannot say.

- **The ontology models corridors** (`onto-corridor-concepts.rq`): `era:europeanTransportCorridor`, where concept
  `european-transport-corridors/01` is "Scandinavian - Mediterranean", and `era:freightCorridor`, where
  `freight-corridor/30` is "Scandinavian – Mediterranean RFC".
- **RINF tags 8,795 tracks with RFC 3** (`rinf-scanmed-rfc-tracks.rq`), in six publisher graphs: RFI 3,909,
  DB InfraGO 3,711, Trafikverket 841, ÖBB-Infrastruktur 327, Øresundsbro Konsortiet 6 and the Finnish Transport
  Infrastructure Agency 1. Banedanmark and Bane NOR tag none.
- **No track carries European Transport Corridor 01** (`rinf-corridor-values.rq`, `rinf-tent-corridors.rq`).
- **Nothing links a track to an RU:** RINF names infrastructure managers only.

The best approximation is the RUs whose safety certificate covers the corridor's countries
(`scanmed_from_certificates.py`; the holders are listed in `results/scanmed-certificate-holders.csv`):

| | RFC 3 countries: NO, SE, DK, DE, AT, IT | TEN-T countries: RFC 3 + FI |
|---|---|---|
| Certificate covers at least one country | 525 | 551 |
| … with freight operation there | 389 | 393 |
| … shunting only there | 20 | 28 |
| Certificate covers every country | 0 | 0 |

No holder covers more than 4 of the 7 countries; 38 cover DE, AT and IT together (the Brenner axis).

A weaker proxy is the RUs registered in a corridor country: 1,011 (`ocr-ru-registered-in-scanmed-countries.rq`,
`results/ocr-ru-registered-in-scanmed-countries.csv`). An address says nothing about where an RU operates.

## Corridor definitions

- **RFC 3 "ScanMed RFC"**, by member infrastructure manager: Bane NOR, Trafikverket, Øresundsbro Konsortiet,
  Banedanmark, DB InfraGO, ÖBB-Infrastruktur, RFI. Sources:
  [RFI](https://www.rfi.it/en/Network/in-europe/Freight-Corridors/Scandinavian---Mediterranean-Freight-Corridor.html),
  [Bundesnetzagentur](https://www.bundesnetzagentur.de/EN/Areas/Rail/Companies/International/Corridors/CorridorScanMedit/ScanMeditCorridor-node.html).
- **TEN-T Scandinavian–Mediterranean corridor**: Finland, Sweden, Norway, Denmark, Germany, Austria, Italy, and
  Malta by sea. Source: [European Commission](https://transport.ec.europa.eu/transport-themes/infrastructure-and-investment/trans-european-transport-network-ten-t/scandinavian-mediterranean-corridor_en).
  The text of Regulation (EU) 2024/1679 was not checked.

## Caveats

- A certificate that covers a country names no route, so it does not prove that the RU runs on the corridor.
- Holders are counted by the name ERADIS gives; a company spelt two ways counts twice.
- The script reads the types of operation from the certificate list ("DE: Passenger / Freight, IT: Freight"), not
  from each certificate's detail page.
- DB InfraGO republishes its network a year ahead, so a track may be counted twice in its graph.
- The register counts include organisations whose code was revoked only where the query says so
  (`ocr-role-concepts.rq` does; the others exclude them).

## Rerun

```sh
# from ru-finder/; the ERADIS scrape .cache/scert-2.json comes from scripts/eradis_scert.py (see ../README.md)
python3 queries/scanmed_from_certificates.py .cache queries/results/scanmed-certificate-holders.csv
curl -s -H 'Accept: text/csv' --data-urlencode query@queries/ocr-ru-totals.rq \
  https://graph.data.era.europa.eu/repositories/OCR-KG
```

Queries starting with `ocr-` run on `OCR-KG`, `rinf-` on `rinf-plus` and `onto-` on `ERA-Onto`, all at
`https://graph.data.era.europa.eu/repositories/`, anonymously.
