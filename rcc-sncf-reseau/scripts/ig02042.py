#!/usr/bin/env python3
"""SNCF Réseau's IG02042 (v02, 11 October 2021) applied to one vehicle, or one train, on one track.

IG02042 is the procedure for checking a vehicle against the railway bridges ("ponts rails"), named by RINF
1.1.1.1.2.4.4. Its tables are data in rules/ig02042/; this module only applies them, citing the table or section
behind each result. It does not replace the check, which the railway undertaking makes (TSI OPE Appendix D1).

    python3 rcc-sncf-reseau/scripts/ig02042.py examples        the document's worked examples, with the results
    python3 rcc-sncf-reseau/scripts/ig02042.py check '{"vehicle": {...}, "track": {...}}'

vehicle (a missing key that the rules need makes the result "manual" and is named):
  kind                 "coach" (or light freight in a passenger train), "locomotive", "multiple unit", "wagon",
                       "special vehicle"
  bogies               "SA", "AB", "BB", "Mixte", "CC" or "QA" (Table 11); if absent, every type is tried
  pmax_mvd_t, pmax_mnd_t, pmax_mxd_t   static load of the heaviest axle in tonnes: working order, normal and
                       exceptional payload (ERATV 4.5.3.1 to 4.5.3.3, there in kg)
  a, b, c              axle distances in metres (Table 10): a number, or a list of every value along the vehicle
  db, dc               multiple units only (§9.3); autom_dimensions() computes them from the elements
  load_category        wagons only: "empty", "A", "B", "C" or "D"
  max_speed_kmh        ERATV 4.1.2.1
  en15528_category     used only if IG02042 can't classify the vehicle (§7.4)
track (RINF, for one track in force):
  line_category        1.1.1.1.2.4: "C4", "D4" or the concept IRI
  max_speed_kmh        1.1.1.1.2.5: above 220 km/h the line is an LGV
  exception_km         1.1.1.1.2.4.3: the positions of the bridges in exception; [] for none

Verdicts, worst first: not_compatible, manual, compatible_with_conditions, compatible. The speed given is the lower
of the design speed and Table 12's ceiling. The train's own composition index can lower it further (§7.3.1).
"""
import csv, json, pathlib, sys

RULES = pathlib.Path(__file__).resolve().parent.parent / "rules" / "ig02042"
ORDER = ["compatible", "compatible_with_conditions", "manual", "not_compatible"]
BOGIES = ["SA", "AB", "BB", "Mixte", "CC", "QA"]
EPS = 1e-9
SIGNALLING = ("the speed at each bridge in exception is the one signalled there for that composition index: read the "
              "signalling diagrams (§7.3.2)")


def _rows(name):
    with open(RULES / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _num(v):
    return None if v in ("", None) else float(v)


class Rules:
    def __init__(self):
        self.source = json.loads((RULES / "source.json").read_text(encoding="utf-8"))
        self.levels = _rows("levels.csv")
        self.kinds = {r["vehicle_kind"]: r for r in _rows("vehicle_classes.csv")}
        self.ceilings = {(r["class"], int(r["level"]), r["load_category"], r["line_category"]): r
                         for r in _rows("speed_ceilings.csv")}
        self.exceptions = {(r["class"], int(r["level"]), r["bogies"], r["line_category"]): r["composition_index"]
                           for r in _rows("exception_bridges.csv")}
        self.index_rank = {r["index"]: int(r["rank"]) for r in _rows("composition_indices.csv")}
        self.en = {r["en15528_category"]: r for r in _rows("en15528_conditions.csv")}
        self.special_loads = [(r["load_category"], float(r["pmax_mxd_t"])) for r in _rows("special_vehicle_loads.csv")]
        self.params = {r["name"]: float(r["value"]) for r in _rows("parameters.csv")}
        self.line_labels = {r["value"]: r["label"] for r in _rows("route_values.csv")}


_RULES = None


def rules():
    global _RULES
    if _RULES is None:
        _RULES = Rules()
    return _RULES


def _values(v):
    return [] if v is None else [float(x) for x in (v if isinstance(v, (list, tuple)) else [v])]


def autom_dimensions(bogies, elements):
    """(Db values, Dc values) of a multiple unit, by Table 19 (p.29). elements: [{"a":, "b":, "c":}, ...] from one
    end to the other; the end elements' own Dc is left out (§9.3 b). For SA and AB, the document's figures give Db
    only between the end element and the next one."""
    e = elements
    if len(e) < 3:
        raise ValueError("Table 19 needs two end elements and at least one between them")
    inner = range(1, len(e) - 1)
    if bogies == "SA":
        return ([e[0]["a"] / 2 + e[0]["b"] + e[1]["b"]],
                [(e[1]["b"] if i == 1 else 0) + e[i]["c"] for i in inner])
    if bogies == "AB":
        return ([e[0]["a"] / 2 + e[0]["b"] + e[1]["b"] + e[1]["a"] / 2],
                [(e[1]["b"] + e[1]["a"] if i == 1 else e[i]["a"] / 2) + e[i]["c"] + e[i + 1]["a"] / 2 for i in inner])
    if bogies == "BB":
        return ([x["a"] / 2 + x["b"] + y["b"] + y["a"] / 2 for x, y in zip(e, e[1:])],
                [2 * e[i]["b"] + 2 * e[i]["a"] + e[i]["c"] for i in inner])
    raise ValueError("Table 19 covers SA, AB and BB")


def _level(row, vehicle):
    """(failed criteria, missing inputs) of one row of levels.csv."""
    failed, missing = [], []
    tol = 1 + rules().params["axle_load_tolerance"]
    for key in ("pmax_mvd_t", "pmax_mnd_t", "pmax_mxd_t"):
        limit = _num(row[key])
        if limit is None:
            continue
        got = _values(vehicle.get(key))
        if not got:
            missing.append(key)
        elif max(got) > limit * tol + EPS:
            failed.append(f"{key} {max(got):g} > {limit:g} + 3%")
    for key in ("a", "b", "c", "db", "dc"):
        lo, hi = _num(row[key + "_min"]), _num(row[key + "_max"])
        if lo is None and hi is None:
            continue
        got = _values(vehicle.get(key))
        if not got:
            missing.append(key)
            continue
        if lo is not None and min(got) < lo - EPS:
            failed.append(f"{key} {min(got):g} < {lo:g}")
        if hi is not None and max(got) > hi + EPS:
            failed.append(f"{key} {max(got):g} > {hi:g}")
    return failed, missing


def special_load_category(pmax_mxd_t):
    """Load category of a special vehicle (Table 20), or None above §9.5's limit."""
    p = max(_values(pmax_mxd_t))
    if p > rules().params["special_vehicle_max_mxd"] + EPS:
        return None
    tol = 1 + rules().params["axle_load_tolerance"]
    return next((c for c, limit in rules().special_loads if p <= limit * tol + EPS), None)


def classify(vehicle):
    """{"status": "classified" | "not_classable" | "manual", "class", "level", "label", ...}: the lowest level whose
    criteria all hold (§7.2 p.10)."""
    kind, bogies = vehicle.get("kind"), vehicle.get("bogies")
    if kind not in rules().kinds:
        return {"status": "manual", "missing": ["kind"], "why": "the vehicle kind decides the class (Table 2)"}
    if bogies is not None and bogies not in BOGIES:
        raise ValueError(f"bogies must be one of {BOGIES}")
    cls = rules().kinds[kind]["class"]
    if bogies is None:
        tried = {b: classify({**vehicle, "bogies": b}) for b in BOGIES}
        possible = {b: r.get("label", "not known") for b, r in tried.items() if r["status"] != "not_classable"}
        if not possible:
            return {"status": "not_classable", "class": cls, "why": "no type of bogie gives a level", "missing": []}
        missing = sorted({"bogies"} | {m for b in possible for m in tried[b]["missing"]})
        return {"status": "manual", "class": cls, "missing": missing, "possible": possible,
                "why": "the type of bogie is needed (Table 11)"}
    out = {"class": cls, "bogies": bogies, "missing": []}
    if kind == "special vehicle":
        if not _values(vehicle.get("pmax_mxd_t")):
            return {**out, "status": "manual", "missing": ["pmax_mxd_t"], "why": "Table 20 needs the axle load in MXD"}
        load = special_load_category(vehicle["pmax_mxd_t"])
        if load is None:
            return {**out, "status": "not_classable", "why": "heaviest axle above 22.6 t in MXD (§9.5)"}
        out["load_category"] = load
    rows = [r for r in rules().levels if r["vehicle_kind"] == kind and bogies in r["bogies"].split("|")]
    if not rows:
        return {**out, "status": "not_classable", "why": f"IG02042 has no table for {kind} with {bogies} bogies"}
    fails, missing = {}, set()
    for row in sorted(rows, key=lambda r: (int(r["level"]), int(r["variant"]))):
        failed, lacks = _level(row, vehicle)
        label = f"{cls}_{row['level']}"
        if not failed and not lacks:
            return {**out, "status": "classified", "level": int(row["level"]), "label": label,
                    "source": row["source"], "why": f"meets every criterion of {label}", "rejected": fails}
        if failed:
            fails.setdefault(label, []).append("; ".join(failed))
        else:
            missing |= set(lacks)
    if missing:
        return {**out, "status": "manual", "missing": sorted(missing), "rejected": fails, "why": "a criterion can't be read"}
    return {**out, "status": "not_classable", "rejected": fails, "why": "no level fits"}


def _verdict(verdict, why, source, **more):
    return {"verdict": verdict, "why": why, "source": source, "missing": more.pop("missing", []), **more}


def _by_en15528(vehicle, line, cl):
    """§7.4: a vehicle IG02042 can't classify runs by its EN 15528 category."""
    cat = vehicle.get("en15528_category")
    base = f"not classable by IG02042 ({cl['why']})"
    if cat is None:
        return _verdict("manual", f"{base}: its EN 15528 category decides", "§7.4 p.19", missing=["en15528_category"],
                        classification=cl)
    row = rules().en.get(cat)
    if row is None:
        return _verdict("manual", f"{base}; Table 16 has no row for EN 15528 category {cat}", "Table 16 p.20",
                        classification=cl)
    if row[line] == "forbidden":
        return _verdict("not_compatible", f"{base}; EN 15528 category {cat} is not allowed on {line} lines",
                        "Table 16 p.20", classification=cl,
                        remedy="less load, or running as an exceptional transport (§7.4.1)")
    ceiling = rules().params["en15528_ceiling"]
    return _verdict("compatible_with_conditions", f"{base}; EN 15528 category {cat} runs as {row[line]}",
                    "Table 16 p.20", classification=cl, ceiling_kmh=ceiling, composition_index=row[line],
                    speed_kmh=min(x for x in (ceiling, vehicle.get("max_speed_kmh")) if x is not None),
                    remedy="a specific study can raise the speed (§8)")


def evaluate(vehicle, track):
    cl = classify(vehicle)
    given = track.get("line_category")
    line = rules().line_labels.get(given, given)
    if cl["status"] == "manual":
        return _verdict("manual", cl["why"], "§9 p.24", missing=cl["missing"], classification=cl)
    if line not in ("C4", "D4"):
        return _verdict("manual", "IG02042 gives conditions for C4 and D4 lines only; 1.1.1.1.2.4 is " +
                        ("not given" if line is None else str(line)), "§7.3 p.16",
                        missing=["line_category"] if line is None else [], classification=cl)
    if cl["status"] == "not_classable":
        return _by_en15528(vehicle, line, cl)
    load = ""
    if cl["class"] == "WAG":
        load = cl.get("load_category") or vehicle.get("load_category")
        if load is None:
            return _verdict("manual", "a wagon's ceiling depends on its load category", "Table 12 p.17",
                            missing=["load_category"], classification=cl)
    row = rules().ceilings.get((cl["class"], cl["level"], load, line))
    if row is None:
        raise ValueError(f"unknown load category {load!r}")
    name = cl["label"] + (f" ({load})" if load else "")
    if row["ceiling_kmh"] == "forbidden":
        return _verdict("not_compatible", f"{name} is not allowed on {line} lines", row["source"], classification=cl,
                        remedy="a specific study by SNCF Réseau (§8)" +
                               ("; or less load" if cl["class"] == "WAG" else ""))
    ceiling, line_speed = float(row["ceiling_kmh"]), track.get("max_speed_kmh")
    if row["ceiling_above_220_kmh"] == "line_speed":
        if line_speed is None:
            return _verdict("manual", f"{name}: the ceiling depends on whether the line is an LGV", row["source"],
                            missing=["max_speed_kmh of the track"], classification=cl)
        if line_speed > rules().params["high_speed_above"]:
            ceiling = float(line_speed)
    design, why, verdict = vehicle.get("max_speed_kmh"), [f"{name} on a {line} line: at most {ceiling:g} km/h"], "compatible"
    out = {"classification": cl, "ceiling_kmh": ceiling, "speed_kmh": min(x for x in (ceiling, design) if x is not None)}
    if design is None:
        verdict = "compatible_with_conditions"
        why.append("design speed not given")
    elif design > ceiling:
        verdict = "compatible_with_conditions"
        why.append(f"below its design speed of {design:g} km/h")
    if cl["class"] == "WAG":        # note 25 p.18: Table 13 doesn't concern this class
        return _verdict(verdict, "; ".join(why), row["source"], **out)
    index = next(v for k, v in rules().exceptions.items() if k[:2] == (cl["class"], cl["level"]) and k[3] == line and
                 k[2] in ("any", "CC" if cl["bogies"] == "CC" else "other"))
    bridges = track.get("exception_km")
    if bridges is None:
        return _verdict("manual", "; ".join(why + ["bridges in exception not given"]), "Table 13 p.18",
                        missing=["exception_km"], exception_index=index, **out)
    if bridges:
        why.append(f"at {len(bridges)} bridge position(s) in exception, as a train of index {index}")
        return _verdict("compatible_with_conditions", "; ".join(why), f"{row['source']}; Table 13 p.18",
                        exception_index=index, exception_km=sorted(bridges), remedy=SIGNALLING, **out)
    return _verdict(verdict, "; ".join(why), row["source"], **out)


def evaluate_train(vehicles, track):
    """§7.3 f): the strictest ceiling and index of the train's vehicles."""
    each = [evaluate(v, track) for v in vehicles]
    if not each:
        raise ValueError("a train needs at least one vehicle")
    out = {"verdict": max((r["verdict"] for r in each), key=ORDER.index), "vehicles": each}
    if out["verdict"] in ("compatible", "compatible_with_conditions"):
        out["speed_kmh"] = min(r["speed_kmh"] for r in each)
        idx = [r["exception_index"] for r in each if "exception_index" in r]
        if idx:
            out["exception_index"] = max(idx, key=rules().index_rank.get)
    return out


def _examples():
    out = []
    for e in json.loads((RULES / "examples.json").read_text(encoding="utf-8"))["cases"]:
        out.append(f"{e['source']}: {classify(e['vehicle']).get('label')} (expected {e['expected']['label']})")
        for line in ("C4", "D4"):
            r = evaluate(e["vehicle"], {"line_category": line, "max_speed_kmh": 160, "exception_km": [1.0]})
            out.append(f"   {line}: {r['verdict']}: {r['why']}")
    return out


def main(argv):
    if len(argv) == 2 and argv[1] == "examples":
        print("\n".join(_examples()))
    elif len(argv) == 3 and argv[1] == "check":
        q = json.loads(argv[2])
        run = evaluate_train(q["train"], q.get("track", {})) if "train" in q else evaluate(q.get("vehicle", {}), q.get("track", {}))
        print(json.dumps(run, ensure_ascii=False, indent=2))
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv)
