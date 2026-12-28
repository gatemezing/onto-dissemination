#!/usr/bin/env python3
"""Runs IG02042 on live data: every ERATV type with a case for France, on every SNCF Réseau track in force.

    python3 rcc-sncf-reseau/scripts/ig02042_screen.py [--day 2026-12-23] [--types types.csv]

It is a screening, not a check. ERATV-KG lacks what IG02042 needs, so two assumptions stand in:
- the type of bogie isn't published, so every type of bogie is tried, and a vehicle type gets a set of possible classes.
  Single axles (SA) are tried only when ERATV gives no usable a, since a is a distance within a bogie;
- ERATV gives one value each for a, b and c, so they are taken to hold all along the vehicle (IG02042 note 19 says to
  read the technical file). For multiple units Dc then follows by Table 19: c + 2a + 2b (BB) or a + c (AB). Units with
  single-axle bogies can't be computed this way.
Db, between the bogies of adjacent vehicles, can't be computed: it needs the b of both, and ERATV's b may be the power
car's (every TGV would fail on a + 2b). So a multiple unit's class holds only if its Db is in §9.3's range; the
stand-in used here, 7.5 m, is within the range of every level.
Each parameter set of a type is read on its own, with the type's values.
"""
import argparse, collections, csv, json, pathlib, sys, urllib.parse, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ig02042 as ig  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent.parent
RINF = "https://graph.data.era.europa.eu/repositories/rinf-plus"
ERATV = "https://graph.uat.data.test-era.europa.eu/repositories/ERATV-KG"
ERA = "http://data.europa.eu/949/"
LOADS = {"staticAxleLoadWorkingOrder": "pmax_mvd_t", "staticAxleLoadNormalPayload": "pmax_mnd_t",
         "staticAxleLoadExceptionalPayload": "pmax_mxd_t"}
AXLES = {"axleSpacingDistanceA": "a", "axleSpacingDistanceB": "b", "axleSpacingDistanceC": "c"}
DB_STAND_IN = 7.5
PLAUSIBLE = {"pmax_mvd_t": (2, 30), "pmax_mnd_t": (2, 30), "pmax_mxd_t": (2, 30), "a": (0.5, 5), "b": (0.5, 10), "c": (1, 30)}


def sparql(endpoint, query):
    data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={
        "Accept": "application/sparql-results+json", "User-Agent": "rcc-ig02042-screen/0.1"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return [{k: v["value"] for k, v in b.items()} for b in json.load(r)["results"]["bindings"]]


def normalise(key, text):
    """A value in tonnes or metres, or None when it is not plausible."""
    v = float(text)
    if v >= 100:                    # kg, or mm
        v /= 1000
    lo, hi = PLAUSIBLE[key]
    return v if lo <= v <= hi else None


def read_types():
    kinds = {r["eratv_subcategory"]: r["vehicle_kind"] for r in ig._rows("eratv_kinds.csv")}
    raw = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(set)))
    dropped = collections.Counter()
    for r in sparql(ERATV, (HERE / "queries" / "ig02042-vehicle-facts.rq").read_text(encoding="utf-8")):
        name, where = r["p"].replace(ERA, ""), raw[r["type"]][r.get("set", "")]
        if name == "vehicleSubCategory":
            where["kind"].add(kinds.get(r["o"]))
        elif name == "maximumDesignSpeed":
            where["max_speed_kmh"].add(float(r["o"]))
        else:
            key = LOADS.get(name) or AXLES[name]
            v = normalise(key, r["o"])
            if v is None:
                dropped[key] += 1
            else:
                where[key].add(v)
    types = {}
    for t, sets in raw.items():
        base = sets.get("", {})
        configs = []
        for values in ([v for s, v in sets.items() if s] or [{}]):
            c = {k: set(base.get(k, ())) | set(values.get(k, ())) for k in {*base, *values}}
            v = {k: sorted(x) for k, x in c.items() if k not in ("kind", "max_speed_kmh") and x}
            v["kind"] = min((k for k in c.get("kind", ()) if k), default=None)     # the same on every run
            if c.get("max_speed_kmh"):
                v["max_speed_kmh"] = max(c["max_speed_kmh"])
            if v not in configs:
                configs.append(v)
        types[t] = configs
    return types, dropped


def screen(vehicle):
    """{bogies: (vehicle, classification)} for every type of bogie the values allow."""
    out = {}
    for b in ig.BOGIES:
        if b == "SA" and vehicle.get("a"):
            continue
        v = {**vehicle, "bogies": b}
        if v["kind"] == "multiple unit" and all(v.get(k) for k in "abc"):
            a, bb, c = v["a"], v["b"], v["c"]
            v["db"] = DB_STAND_IN
            v["dc"] = [x + z for x in a for z in c] if b == "AB" else [z + 2 * x + 2 * y for x in a for y in bb for z in c]
            if b == "SA":
                continue
        out[b] = (v, ig.classify(v))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--day", default="2026-12-23", help="the tracks must be in force on this day")
    ap.add_argument("--types", help="write one row per vehicle type to this CSV file")
    args = ap.parse_args(argv)

    types, dropped = read_types()
    print(f"{len(types)} types; values dropped as not plausible: {dict(dropped)}")
    table, rows, seen, reasons = collections.defaultdict(collections.Counter), [], [], collections.Counter()
    for t, configs in sorted(types.items()):
        kind = configs[0]["kind"]
        labels, missing, fails = set(), set(), set()
        for v in configs:
            for tried, r in (screen(v) if v["kind"] else {}).values():
                if r["status"] == "classified":
                    labels.add(r["label"])
                    seen.append((t, tried, r))
                elif r["status"] == "manual":
                    missing |= set(r["missing"]) - {"db", "dc"}     # they follow from a, b and c
                elif r.get("rejected"):
                    last = r["rejected"][max(r["rejected"])]        # why the widest level fails
                    fails |= {f"{r['class']}: {' '.join(sorted({x.split()[0] for x in why.split('; ')}))}" for why in last}
        result = ("no kind" if not kind else "one class" if len(labels) == 1 else "several classes" if labels
                  else "input missing" if missing else "no class")
        table[kind][result] += 1
        if result == "no class":
            reasons.update(fails)
        rows.append([t, kind, result, " ".join(sorted(labels)), " ".join(sorted(missing)) if not labels else ""])
    for kind, c in sorted(table.items(), key=lambda x: str(x[0])):
        print(f"  {str(kind):16} {sum(c.values()):4}  {dict(c)}")
    print("  all             ", dict(sum(table.values(), collections.Counter())))
    print("  missing inputs  ", dict(collections.Counter(m for r in rows if r[2] == "input missing" for m in r[4].split())))
    print("  classes         ", dict(sorted(collections.Counter(r[3] for r in rows if r[3]).items())))
    print("  why no class    ", dict(reasons.most_common(12)))
    if args.types:
        with open(args.types, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["type", "kind", "result", "possible_classes", "missing"])
            w.writerows(rows)

    query = (HERE / "queries" / "ig02042-route-facts.rq").read_text(encoding="utf-8").replace("2026-12-23", args.day)
    tracks = []
    for r in sparql(RINF, query):
        cats = r.get("lineCategory", "").split()
        tracks.append({"line_category": cats[0] if len(cats) == 1 else None,
                       "max_speed_kmh": float(r["maxSpeed"]) if r.get("maxSpeed") else None,
                       "exception_km": [float(k) for k in r.get("exceptionKm", "").split()]})
    label = ig.rules().line_labels
    print(f"{len(tracks)} tracks with an input in force on {args.day}: " + str(dict(collections.Counter(
        label.get(t["line_category"], t["line_category"]) for t in tracks))))
    fast = [t for t in tracks if (t["max_speed_kmh"] or 0) > 220]
    print(f"  above 220 km/h: {len(fast)}, of which with bridges in exception {sum(bool(t['exception_km']) for t in fast)}")
    print(f"  with bridges in exception: {sum(bool(t['exception_km']) for t in tracks)}")
    done = set()
    for cls in ("VOIT_1", "VOIT_2", "VOIT_3", "LOC_1", "LOC_2", "LOC_3", "AUTOM_1", "AUTOM_2", "AUTOM_3"):
        for t, v, r in seen:
            if r["label"] == cls and cls not in done and v.get("max_speed_kmh"):
                done.add(cls)
                n = collections.Counter(ig.evaluate(v, tr)["verdict"] for tr in tracks)
                print(f"  {cls} {v['bogies']} at {v['max_speed_kmh']:g} km/h ({t.rsplit('/', 1)[-1]}): {dict(n)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
