#!/usr/bin/env python3
"""Runs IG02038 on live data: every ERATV type with a case for France, on every SNCF Réseau track in force.

    python3 rcc-sncf-reseau/scripts/ig02038_screen.py [--day 2026-12-23] [--types types.csv]

It is a screening, not a check. Neither register holds everything IG02038 needs (rules/ig02038/inputs.csv), so:
- the track construction (rail profile, laying, sleepers) is only in RINF_ARMEMENT.xlsx. The engine works from the
  Demaux group RINF gives, without the ratio I/v/L, and without the rail type where Tables 7/8 or 9/10 agree;
- RINF gives no radius per curve, so the speed the cant deficiency allows (§6.2) isn't computed, and the line's cant
  deficiency (RINF 1.1.1.1.4.2) is counted but doesn't change a verdict;
- a line is taken as an LGV when its maximum speed (RINF 1.1.1.1.2.5) is above 220 km/h, IG02038 §3's definition;
- ERATV-KG doesn't publish a locomotive's number of axles, so 4 and 6 are both tried. A verdict holds when both give
  it; otherwise it "depends on the axle count";
- Bqst isn't in ERATV, so a locomotive's class follows from its axle mass (§6.4, §6.5);
- the axle mass is ERATV's MND (4.5.3.2). A locomotive without MND has its axle load in working order (4.5.3.1),
  which is its MND in 72 of the 73 locomotive types and sets that give both. IG02038 asks for MNO; ERATV has only
  design masses;
- §10's limit in exceptional payload (MXD) holds for a vehicle that runs in MXD, which ERATV doesn't say. The
  verdicts read MND; the fast types whose MXD would hold them to 220 km/h are counted apart;
- I_adm is the largest cant deficiency of ERATV 4.6.4, or of 4.6.1 when 4.6.4 is not given;
- a type's values on its parameter sets are merged with its own, keeping the largest (the heaviest axle, the fastest
  speed, the largest cant deficiency).
"""
import argparse, collections, csv, json, pathlib, sys, urllib.parse, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ig02038 as ig  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent.parent
RINF = "https://graph.data.era.europa.eu/repositories/rinf-plus"
ERATV = "https://graph.uat.data.test-era.europa.eu/repositories/ERATV-KG"
ERA = "http://data.europa.eu/949/"
VALUES = {"maximumDesignSpeed": "max_speed_kmh", "staticAxleLoadNormalPayload": "axle_mass_t",
          "staticAxleLoadWorkingOrder": "axle_mass_mvd_t", "staticAxleLoadExceptionalPayload": "axle_mass_mxd_t",
          "vehicleTypeMaximumCantDeficiency": "iadm_mm", "assessedCantDeficiency": "iadm_461_mm"}
PLAUSIBLE = {"max_speed_kmh": (5, 450), "axle_mass_t": (2, 30), "axle_mass_mvd_t": (2, 30), "axle_mass_mxd_t": (2, 30),
             "iadm_mm": (1, 300), "iadm_461_mm": (1, 300)}
VERDICTS = ("compatible", "compatible_with_restrictions", "hauled_only", "not_compatible", "manual", "depends")
GROUP5 = {"rinf_group": "5", "rinf_line_load": "D4", "radius_m": None}


def sparql(endpoint, query):
    data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={
        "Accept": "application/sparql-results+json", "User-Agent": "rcc-ig02038-screen/0.1"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return [{k: v["value"] for k, v in b.items()} for b in json.load(r)["results"]["bindings"]]


def normalise(key, text):
    """A value in km/h, tonnes or mm, or None when it is not plausible (0 means not given)."""
    v = float(text)
    if key.startswith("axle_mass") and v >= 100:    # kg
        v /= 1000
    lo, hi = PLAUSIBLE[key]
    return v if lo <= v <= hi else None


def read_types(rows):
    """{type IRI: vehicle input of ig02038.evaluate}, the values dropped as not plausible, and the types that map
    to several IG02038 vehicle types."""
    kinds = {r["eratv_subcategory"]: r["ig02038_type"] or None for r in ig._rows("vehicle_types.csv")}
    raw = collections.defaultdict(lambda: collections.defaultdict(set))
    dropped = collections.Counter()
    for r in rows:
        name, where = r["p"].replace(ERA, ""), raw[r["type"]]
        if name == "vehicleSubCategory":
            where["type"].add(kinds.get(r["o"], "unmapped"))
        else:
            key = VALUES[name]
            v = normalise(key, r["o"])
            if v is None:
                dropped[key] += 1
            else:
                where[key].add(v)
    types, conflicts = {}, []
    for t, c in raw.items():
        kind = sorted(c["type"], key=str)
        if len(kind) > 1:
            conflicts.append(t)
        v = {"type": kind[0] if len(kind) == 1 else None}
        for key in VALUES.values():
            if c.get(key):
                v[key] = max(c[key])
        if "axle_mass_t" not in v and v["type"] == "locomotive" and "axle_mass_mvd_t" in v:
            v["axle_mass_t"], v["axle_mass_from"] = v["axle_mass_mvd_t"], "working order"
        if "iadm_mm" not in v and "iadm_461_mm" in v:
            v["iadm_mm"], v["iadm_from"] = v["iadm_461_mm"], "4.6.1"
        types[t] = v
    return types, dropped, conflicts


def read_tracks(rows, labels):
    """The track inputs of ig02038.evaluate, one per track; the Demaux value as RINF gives it is kept apart."""
    tracks = []
    for r in rows:
        cats = r.get("lineCategory", "").split()
        speed = float(r["maxSpeed"]) if r.get("maxSpeed") else None
        demaux = r.get("demaux", "")
        tracks.append({
            "rinf_demaux": demaux or None,
            "rinf_group": demaux if demaux and "|" not in demaux and ig.group_for_rinf(demaux) else None,
            "rinf_line_load": labels.get(cats[0]) if len(cats) == 1 else None,
            "lgv": bool(speed and speed > ig.rules().params["lgv_speed_threshold"]),
            "max_speed_kmh": speed,
            "rinf_cant_deficiency_mm": float(r["cantDeficiency"]) if r.get("cantDeficiency") else None,
            "radius_m": None})
    return tracks


def track_key(t):
    """What ig02038.evaluate reads of a track when the radius is unknown."""
    return t["rinf_group"], t["rinf_line_load"], t["lgv"]


def track_label(key):
    return "LGV" if key[2] else f"group {key[0]}" if key[0] else "no group"


def variants(vehicle):
    if vehicle.get("type") == "locomotive":
        return [{**vehicle, "axles": 4}, {**vehicle, "axles": 6}]
    return [vehicle]


def reason(r):
    """Why a verdict is manual, in a few words."""
    if r["missing"]:
        return "missing: " + ", ".join(r["missing"])
    if r["notes"]:
        return r["notes"][0].split(":")[0]
    return r["steps"][-1]["detail"] if r["steps"] else "?"


def verdict(vehicle, track):
    """(verdict, results of the variants): one verdict when every variant gives it, otherwise "depends"."""
    rs = [ig.evaluate(v, track) for v in variants(vehicle)]
    vs = {r["verdict"] for r in rs}
    return (vs.pop() if len(vs) == 1 else "depends"), rs


def describe(rs):
    """A verdict with its speed, for each variant when they differ."""
    def one(r):
        s = f" {r['speed_kmh']} km/h" if r["verdict"] == "compatible_with_restrictions" and r["speed_kmh"] else ""
        return r["verdict"] + s + (f" ({reason(r)})" if r["verdict"] == "manual" else "")
    texts = [one(r) for r in rs]
    if len(set(texts)) == 1:
        return texts[0]
    return "; ".join(f"{n} axles: {t}" for n, t in zip((4, 6), texts))


def tally(tracks):
    keys = collections.Counter(track_key(t) for t in tracks)
    sample = {}
    for t in tracks:
        sample.setdefault(track_key(t), t)
    return keys, sample


def screen(types, tracks):
    """Per type: the verdict counts over the tracks, and why the verdict is manual or depends."""
    keys, sample = tally(tracks)
    out = {}
    for t, v in types.items():
        counts, why = collections.Counter(), collections.Counter()
        if v["type"] not in (None, "unmapped"):
            for k, n in keys.items():
                res, rs = verdict(v, sample[k])
                counts[res] += n
                if res == "manual":
                    why[reason(rs[0])] += n
                elif res == "depends":
                    why["axle count: " + " / ".join(r["verdict"] for r in rs)] += n
        out[t] = (counts, why)
    return out


def classification(v):
    """The vehicle's running category, and its load or locomotive class, as the engine gives them."""
    rs = [ig.evaluate(x, GROUP5) for x in variants(v)]
    c = {"category": rs[0]["category"]}
    if v.get("type") == "locomotive":
        for n, r in zip((4, 6), rs):
            c[f"class_{n}_axles"] = f"{r.get('loco_class')} {r.get('aggressivity') or ''}".strip()
    elif v.get("type") in ("wagon", "track maintenance vehicle"):
        c["load"] = rs[0].get("load_category")
    return c


def pct(n, total):
    p = 100 * n / total
    return f"{p:.1f}%" if p >= 0.1 else "<0.1%"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--day", default="2026-12-23", help="the tracks must be in force on this day")
    ap.add_argument("--types", help="write one row per vehicle type to this CSV file")
    args = ap.parse_args(argv)

    types, dropped, conflicts = read_types(
        sparql(ERATV, (HERE / "queries" / "ig02038-vehicle-facts.rq").read_text(encoding="utf-8")))
    print(f"{len(types)} types; values dropped as not plausible: {dict(dropped)}; several IG02038 types: {len(conflicts)}")
    by_type = collections.defaultdict(list)
    for t, v in types.items():
        by_type[v["type"]].append(t)
    for kind, ts in sorted(by_type.items(), key=lambda x: str(x[0])):
        vs = [types[t] for t in ts]
        have = {k: sum(k in v for v in vs) for k in ("axle_mass_t", "iadm_mm", "max_speed_kmh")}
        print(f"  {str(kind):26} {len(ts):4}  with {have}")
        if kind not in (None, "unmapped"):
            cls = collections.Counter(f"{k} {x}" for v in vs for k, x in classification(v).items())
            print(f"  {'':32}{dict(sorted(cls.items()))}")
    print(f"  axle mass from working order: {sum(v.get('axle_mass_from') == 'working order' for v in types.values())},"
          f" I_adm from ERATV 4.6.1: {sum(v.get('iadm_from') == '4.6.1' for v in types.values())}")
    fast = [v for v in types.values() if v.get("max_speed_kmh", 0) > 220]
    held = [v for v in fast if "axle_mass_mxd_t" in v and (ig.lgv_mass_speed(v["axle_mass_mxd_t"]) or 220) < v["max_speed_kmh"]]
    print(f"  above 220 km/h: {len(fast)} types, {sum('axle_mass_t' in v for v in fast)} with MND; in MXD, §10 would "
          f"hold {len(held)} below their design speed, {sum(not ig.lgv_mass_speed(v['axle_mass_mxd_t']) for v in held)} "
          "of them to 220 km/h")

    query = (HERE / "queries" / "ig02038-route-facts.rq").read_text(encoding="utf-8").replace("2026-12-23", args.day)
    labels = {r["rinf_concept"]: r["label"] for r in ig._rows("line_load_aptitude.csv")}
    tracks = read_tracks(sparql(RINF, query), labels)
    print(f"{len(tracks)} tracks in force on {args.day}")
    print("  Demaux group (RINF)   ", dict(collections.Counter(t["rinf_demaux"] for t in tracks).most_common()))
    print("  line load             ", dict(collections.Counter(t["rinf_line_load"] for t in tracks).most_common()))
    print(f"  LGV (above 220 km/h)   {sum(t['lgv'] for t in tracks)}, of which without a Demaux group "
          f"{sum(t['lgv'] and not t['rinf_group'] for t in tracks)}")
    print(f"  classic, no usable Demaux group {sum(not t['lgv'] and not t['rinf_group'] for t in tracks)}; "
          f"with a cant deficiency above 0: {sum((t['rinf_cant_deficiency_mm'] or 0) > 0 for t in tracks)}")

    results = screen(types, tracks)
    print("verdicts, as type x track pairs:")
    for kind, ts in sorted(by_type.items(), key=lambda x: str(x[0])):
        if kind in (None, "unmapped"):
            continue
        n = sum((results[t][0] for t in ts), collections.Counter())
        why = sum((results[t][1] for t in ts), collections.Counter())
        total = sum(n.values())
        print(f"  {kind:26} " + ", ".join(f"{v} {pct(n[v], total)}" for v in VERDICTS if n[v]))
        for w, c in why.most_common(4):
            print(f"  {'':28}{pct(c, total):>6}  {w}")

    print("cases (the first type of each, in IRI order):")
    keys, sample = tally(tracks)
    cases = [("low-aggressivity locomotive", lambda v: v["type"] == "locomotive" and 17 <= v.get("axle_mass_t", 0) <= 20),
             ("high-aggressivity locomotive", lambda v: v["type"] == "locomotive" and 20 < v.get("axle_mass_t", 0) <= 21),
             ("heavy locomotive", lambda v: v["type"] == "locomotive" and 22 <= v.get("axle_mass_t", 0) <= 22.5),
             ("wagon in load C", lambda v: v["type"] == "wagon" and v.get("axle_mass_t", 99) <= 20),
             ("wagon in load D", lambda v: v["type"] == "wagon" and 20 < v.get("axle_mass_t", 0) <= 22.5),
             ("multiple unit above 220 km/h", lambda v: v["type"] == "multiple unit" and v.get("max_speed_kmh", 0) > 220
              and "axle_mass_t" in v)]
    for name, test in cases:
        t = next((t for t in sorted(types) if types[t]["type"] and test(types[t])), None)
        if t is None:
            print(f"  {name}: none")
            continue
        v = types[t]
        per = collections.defaultdict(collections.Counter)
        for k, c in keys.items():
            per[describe(verdict(v, sample[k])[1])][track_label(k)] += c
        facts = ", ".join(f"{k} {v[k]:g}" for k in ("axle_mass_t", "max_speed_kmh", "iadm_mm") if k in v)
        print(f"  {name} ({t.rsplit('/', 1)[-1]}; {facts}; {classification(v)}):")
        for res, c in sorted(per.items()):
            print(f"      {sum(c.values()):6}  {res}  {dict(sorted(c.items()))}")

    if args.types:
        with open(args.types, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["type", "ig02038_type", "axle_mass_t", "iadm_mm", "max_speed_kmh", "classification", *VERDICTS,
                        "main_reason"])
            for t, v in sorted(types.items()):
                n, why = results[t]
                c = classification(v) if v["type"] not in (None, "unmapped") else {}
                w.writerow([t, v["type"] or "",
                            *(f"{v[k]:g}" if k in v else "" for k in ("axle_mass_t", "iadm_mm", "max_speed_kmh")),
                            "; ".join(f"{k} {x}" for k, x in c.items()), *(n[x] for x in VERDICTS),
                            why.most_common(1)[0][0] if why else ""])
    return 0


if __name__ == "__main__":
    sys.exit(main())
