#!/usr/bin/env python3
"""SNCF Réseau's IG02040 (v02, 15 November 2021) applied to one vehicle on one track, item by item.

IG02040 is the procedure for checking a vehicle against the four gauging items of SNCF Réseau's lines: high
obstacles (§6), low obstacles (§7), track centres (§8) and platforms (§9). RINF names it under 1.1.1.1.3.1.3 and
1.2.1.0.3.6. Its decision steps (Figures 2 to 5, the same for every item), the nesting of the gauges (§6, §7) and
Annex A are data in rules/ig02040/; this module only applies them, citing the section behind each step. It does not
replace the check, which the railway undertaking makes, nor the EN 15273 studies the procedure asks for.

    python3 rcc-sncf-reseau/scripts/ig02040.py check '{"vehicle": {...}, "track": {...}}'
    python3 rcc-sncf-reseau/scripts/ig02040.py annex-a      the ERATV types (UAT) whose names match Annex A

vehicle (every key optional; a missing one makes the step that needs it "manual"):
  gauging_profiles  ERATV 4.2.1: concept IRIs, codes ("40") or labels ("G1", "GI2")
  exceeds_gmc       true if the vehicle's GEC exceeds its GMC when moving, moving parts folded; not in ERATV.
                    Annex A lists vehicles that do, so a vehicle in it is taken to exceed its GMC
  annex_a           true or false. Without it, type_name is matched against annex_a.csv's patterns; a match is
                    reported, to be confirmed, but decides nothing
track (RINF, one track in force):
  gauging_profiles  1.1.1.1.3.1.1 (sections of line) or 1.2.1.0.3.4 (operational points), as for the vehicle
  check_locations   1.1.1.1.3.1.2 or 1.2.1.0.3.5: the positions of the points requiring specific checks; [] if none
  study             {item: "clearance" or "interference"}: the result of the specific study, where one was made

Readings the document leaves open, and the engine's choice:
- the reference profile is compared in the family of gauges the item concerns: the low gauges of §7 for low
  obstacles; the others, with §6's nesting, for high obstacles, track centres and platforms (§6 puts high obstacles
  above 400 mm from the running surface, where platforms are);
- RINF's check locations don't say which item they concern, so any location on the track sends every item of a
  vehicle that exceeds its GMC to the study;
- §7: "Classique" covers GI1 and GI2, rolling motorways are GI3. A route in GI1 or GI2 has the classic low gauge and
  accepts a vehicle in GI1 or GI2. Between Classique and GI3 the document gives no order;
- two gauges §6 doesn't relate (FR3.3 and GA, or any gauge outside §6) give "manual", not "not compatible".

Verdicts, worst first: not_compatible, manual, compatible.
"""
import collections, csv, json, pathlib, re, sys, urllib.parse, urllib.request

HERE = pathlib.Path(__file__).resolve().parent.parent
RULES = HERE / "rules" / "ig02040"
GAUGINGS = "http://data.europa.eu/949/concepts/gaugings/"
ERATV = "https://graph.uat.data.test-era.europa.eu/repositories/ERATV-KG"
ORDER = ["compatible", "manual", "not_compatible"]


def _rows(name):
    with open(RULES / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _key(label):
    return re.sub(r"[\s\-]", "", label).upper()


class Rules:
    def __init__(self):
        self.source = json.loads((RULES / "source.json").read_text(encoding="utf-8"))
        self.items = {r["item"]: r for r in _rows("items.csv")}
        self.flow = {r["step"]: r for r in _rows("flow.csv")}
        self.nesting = _rows("profile_nesting.csv")
        self.low = _rows("low_gauges.csv")
        self.annex = _rows("annex_a.csv")
        self.names, self.labels = {}, {}
        for r in self.nesting:
            for side in ("outer", "inner"):
                self.names[_key(r[side])], self.labels[r[f"{side}_concept"]] = r[f"{side}_concept"], r[side]
        for r in self.low:
            self.names[_key(r["european_denomination"])] = r["concept"]
            self.labels[r["concept"]] = r["european_denomination"]
        self.names[_key("FR-3.3")] = GAUGINGS + "120"          # RINF's label for §6's FR3.3
        # §6: which gauge contains which, closed under transitivity
        inside = collections.defaultdict(set)
        for r in self.nesting:
            inside[r["outer_concept"]].add(r["inner_concept"])
        changed = True
        while changed:
            changed = False
            for outer in list(inside):
                more = set().union(*(inside.get(i, set()) for i in inside[outer])) - inside[outer]
                if more:
                    inside[outer] |= more
                    changed = True
        self.inside = dict(inside)
        self.high = set(self.inside) | set().union(*self.inside.values())
        self.low_gauge = {r["concept"]: r["sncf_low_gauge"] for r in self.low}


R = None


def rules():
    global R
    R = R or Rules()
    return R


def concept(value):
    """The gauging concept IRI of an IRI, a code or a label; None if unknown."""
    v = str(value).strip()
    if v.startswith("http"):
        return v
    if v.isdigit():
        return GAUGINGS + v
    return rules().names.get(_key(v))


def label(c):
    return rules().labels.get(c, c.rsplit("/", 1)[-1] if c else c)


def family(c):
    return "low" if c in rules().low_gauge else "high"


def accepts(route, vehicle):
    """True if a route in this gauge accepts a vehicle in that one, False if it doesn't, None if IG02040 doesn't say."""
    r = rules()
    if route == vehicle:
        return True
    if family(route) == "low" or family(vehicle) == "low":
        if family(route) != family(vehicle):
            return None
        return True if r.low_gauge[route] == r.low_gauge[vehicle] == "Classique" else None
    if vehicle in r.inside.get(route, ()):
        return True
    if route in r.inside.get(vehicle, ()):
        return False                       # the vehicle's gauge contains the route's
    return None


def annex_a(vehicle):
    """(True, False or None, how)."""
    if vehicle.get("annex_a") is not None:
        return bool(vehicle["annex_a"]), "given"
    name = vehicle.get("type_name")
    if name:
        hits = [a["family"] for a in rules().annex if re.search(a["name_pattern"], name, re.I)]
        if hits:
            return None, f"the name matches Annex A's {' and '.join(hits)}: to confirm"
        return None, "the name matches no entry of Annex A, but names are free text"
    return None, "not given"


def evaluate_item(item, vehicle, track):
    it, r = rules().items[item], rules()
    steps, missing, notes = [], [], []

    def step(rule, source, detail):
        steps.append({"rule": rule, "source": source, "detail": detail})

    def finish(verdict):
        return {"item": item, "verdict": verdict, "steps": steps, "missing": missing, "notes": notes}

    # 1. The reference profiles, in the item's family (first box of Figures 2 to 5).
    fam = it["profile_family"]
    route = [c for c in map(concept, track.get("gauging_profiles") or []) if c and family(c) == fam]
    veh = [c for c in map(concept, vehicle.get("gauging_profiles") or []) if c and family(c) == fam]
    src = r.flow["profile"]["source"] + (", §7 (p. 6)" if fam == "low" else ", §6 (p. 6)")
    if not route or not veh:
        missing += ([f"the route's {fam}-obstacle profile"] if not route else []) + \
                   ([f"the vehicle's {fam}-obstacle profile"] if not veh else [])
        return finish("manual")
    pairs = {(a, b): accepts(a, b) for a in route for b in veh}
    ok = [p for p, v in pairs.items() if v]
    if ok:
        step("reference profile", src, f"route {label(ok[0][0])} accepts vehicle {label(ok[0][1])}")
    elif None in pairs.values():
        unsaid = [p for p, v in pairs.items() if v is None]
        notes.append("IG02040 gives no order between " + "; ".join(f"route {label(a)} and vehicle {label(b)}"
                                                                for a, b in unsaid))
        return finish("manual")
    else:
        step("reference profile", src, "the vehicle's profile is larger than the route's: refused ("
             + ", ".join(f"{label(b)} contains {label(a)}" for a, b in pairs) + ")")
        return finish("not_compatible")

    # 2. Whether the vehicle exceeds its GMC when moving: case 1 or case 2.
    in_annex, how = annex_a(vehicle)
    exceeds = vehicle.get("exceeds_gmc")
    if exceeds is None and in_annex:
        exceeds = True
        notes.append("Annex A lists vehicles that exceed their GMC: taken as case 2")
    if exceeds is None:
        missing.append("exceeds_gmc (whether the vehicle exceeds its GMC when moving)")
        if how.startswith("the name matches Annex A"):
            notes.append(how)
        return finish("manual")
    if not exceeds:
        step("case 1", it["section"] + ", Cas n°1", "the GEC stays within the GMC: the profile comparison is the only check")
        return finish("compatible")
    step("case 2", it["section"] + ", Cas n°2", "the GEC exceeds the GMC when moving")

    # 3. The critical points, and the study at them.
    locs = track.get("check_locations")
    if locs is None:
        missing.append("check_locations (RINF 1.1.1.1.3.1.2 or 1.2.1.0.3.5)")
        return finish("manual")
    if locs:
        result = (track.get("study") or {}).get(item)
        what = (f"{len(locs)} point(s) to check: a study ({it['study_in_case_2']}), margin {it['margin_mm']} mm "
                f"({it['margin_meaning']}); inputs {it['critical_description']}")
        if result is None:
            missing.append(f"the specific study at the critical points ({item})")
            notes.append(what)
            return finish("manual")
        if result == "interference":
            step("specific study", it["figure"], "« engagement »: refused")
            return finish("not_compatible")
        step("specific study", it["figure"], f"« dégagement » at {len(locs)} point(s), margin {it['margin_mm']} mm")
    else:
        step("critical points", it["figure"], "none on the track")

    # 4. Annex A.
    if in_annex is None:
        missing.append("annex_a (" + how + ")")
        return finish("manual")
    if in_annex:
        step("Annex A", it["figure"] + ", Annex A (p. 14)", "the vehicle is in Annex A: accepted")
        return finish("compatible")
    step("point 2", it["section"] + ", Cas n°2 point 2", r.flow["point_2"]["question"])
    notes.append("a study against the line's GVL, on data SNCF Réseau sends on request")
    return finish("manual")


def evaluate(vehicle, track, items=None):
    res = {i: evaluate_item(i, vehicle, track) for i in (items or rules().items)}
    worst = max((r["verdict"] for r in res.values()), key=ORDER.index)
    return {"verdict": worst, "items": res}


def annex_a_types(rows):
    """{Annex A family: {type IRI: [names]}} for SPARQL rows with ?type and ?name."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for row in rows:
        for a in rules().annex:
            if re.search(a["name_pattern"], row["name"], re.I):
                out[a["family"]][row["type"]].append(row["name"])
    return out


def main(argv):
    if len(argv) == 3 and argv[1] == "check":
        q = json.loads(argv[2])
        print(json.dumps(evaluate(q["vehicle"], q["track"]), ensure_ascii=False, indent=2))
    elif len(argv) == 2 and argv[1] == "annex-a":
        query = (HERE / "queries" / "ig02040-vehicle-names.rq").read_text(encoding="utf-8")
        data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
        req = urllib.request.Request(ERATV, data=data, headers={
            "Accept": "application/sparql-results+json", "User-Agent": "rcc-ig02040/0.1"})
        with urllib.request.urlopen(req, timeout=180) as f:
            rows = [{k: v["value"] for k, v in b.items()} for b in json.load(f)["results"]["bindings"]]
        hits = annex_a_types(rows)
        types = {t for h in hits.values() for t in h}
        print(f"{len({r['type'] for r in rows})} types; {len(types)} match {len(hits)} of the "
              f"{len(rules().annex)} entries of Annex A (to confirm: names are free text)")
        for a in rules().annex:
            h = hits.get(a["family"], {})
            print(f"  {a['family']:18} {len(h):3}  " + "; ".join(sorted({n for ns in h.values() for n in ns})[:4]))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
