#!/usr/bin/env python3
"""Railway undertakings whose single safety certificate covers the Scandinavian-Mediterranean corridor's countries.

The ERA Knowledge Graph cannot answer "which RUs run on the corridor": RINF names infrastructure managers, not
railway undertakings, and the graph holds no safety certificates. The best evidence of where an RU may operate is
its single safety certificate in force, which lists the types of operation per country (Directive (EU) 2016/798).
This script reads the ERADIS scrape that scripts/eradis_scert.py writes (.cache/scert-2.json) and counts the
holders whose certificate covers the corridor's countries.

A certificate covering a country does not prove that the RU runs on the corridor there: it names no route.

Two definitions of the corridor's countries:
  RFC   Rail Freight Corridor 3, "ScanMed RFC", by member infrastructure manager: NO, SE, DK, DE, AT, IT
  TEN-T the European Transport Corridor "Scandinavian-Mediterranean" (European Commission page): RFC + FI
        (Malta is reached by sea and has no railway)

Holders are counted by name, as ERADIS spells them: a company under two spellings counts twice.

Usage:  python3 queries/scanmed_from_certificates.py .cache [queries/results/scanmed-certificate-holders.csv]
"""
import collections, csv, json, pathlib, re, sys

RFC = {"NO", "SE", "DK", "DE", "AT", "IT"}
TENT = RFC | {"FI"}


def operations(transport):
    """'DE: Passenger / Freight, IT: Freight' -> {'DE': {'Passenger', 'Freight'}, 'IT': {'Freight'}}"""
    out = {}
    for part in re.split(r",\s*(?=[A-Z]{2}:)", transport or ""):
        m = re.match(r"([A-Z]{2}):\s*(.*)", part.strip())
        if m:
            out[m.group(1)] = {o.strip() for o in m.group(2).split("/") if o.strip()}
    return out


def main():
    cache = pathlib.Path(sys.argv[1])
    out_csv = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
    certs = json.loads((cache / "scert-2.json").read_text())
    holders = collections.defaultdict(lambda: collections.defaultdict(set))   # name -> country -> operations
    for c in certs:
        for country, ops in operations(c["transport"]).items():
            holders[c["ru"].strip()][country] |= ops
    print(f"certificates {len(certs)}, holders (distinct names) {len(holders)}")

    for label, countries in (("RFC 3 countries", RFC), ("TEN-T countries (RFC + FI)", TENT)):
        cover = {n: h for n, h in holders.items() if countries & set(h)}
        freight = [n for n, h in cover.items() if any("Freight" in o for c in countries & set(h) for o in h[c])]
        shunting = [n for n, h in cover.items() if all(o == "Shunting Only" for c in countries & set(h) for o in h[c])]
        every = [n for n, h in cover.items() if countries <= set(h)]
        print(f"{label} {sorted(countries)}: cover at least one {len(cover)}; freight there {len(freight)}; "
              f"shunting only there {len(shunting)}; cover all {len(every)}")

    per_country = {c: sum(1 for h in holders.values() if c in h) for c in sorted(TENT)}
    print("holders per corridor country:", per_country)
    spread = collections.Counter(len(TENT & set(h)) for h in holders.values() if TENT & set(h))
    print("holders by number of corridor countries covered:", dict(sorted(spread.items())))
    for countries in ({"DE", "AT", "IT"}, {"DK", "DE"}, {"SE", "DK", "DE"}):
        print(f"cover all of {sorted(countries)}: {sum(1 for h in holders.values() if countries <= set(h))}")

    if out_csv:
        with out_csv.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["holder", "corridor_countries_covered", "operations"])
            for name in sorted(n for n, h in holders.items() if TENT & set(h)):
                h = holders[name]
                covered = sorted(TENT & set(h))
                w.writerow([name, " ".join(covered), "; ".join(f"{c}:{'/'.join(sorted(h[c]))}" for c in covered)])
        print(f"wrote {out_csv}")


if __name__ == "__main__":
    main()
