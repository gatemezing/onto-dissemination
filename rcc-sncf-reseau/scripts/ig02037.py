#!/usr/bin/env python3
"""SNCF Réseau's IG02037 (v02, 1 February 2022) applied to one vehicle on one track.

IG02037 is the procedure for checking a vehicle against the train-detection equipment of SNCF Réseau's lines
(TSI OPE Appendix D1, item "Train detection systems"). RINF names it under 1.1.1.3.7.1.3 and 1.1.1.1.6.4. Its five
checks are data in rules/ig02037/; this module only applies them, citing the section behind each result. It does
not replace the check, which the railway undertaking makes.

    python3 rcc-sncf-reseau/scripts/ig02037.py examples        the document's worked examples, with the results
    python3 rcc-sncf-reseau/scripts/ig02037.py check '{"vehicle": {...}, "track": {...}}'

vehicle (every key optional; a missing one makes the check that needs it "manual"):
  series_family          "ATER", "AGC" or "Régiolis" (§5.1), or type_name, matched against rules/ig02037/series.csv
  powered_train_line     true if the vehicle has a train line (UIC 552) powered in service (§6.1)
  impedance_50hz_ohm     the impedance at 50 Hz, pantograph to rail, of each unit of the train: a number, a list,
                         or ERATV's text ("0,98 for 50Hz", "000000.980000 Ohm per 000050.000000 Hz") (§6.2)
  first_authorised_year  the year the vehicle was first authorised on the network (§6.2: after 2004 presumes ≥ 0.3 Ω)
  zp30_compatible_by_authorisation, conforms_era_ertms_033281_v2, non_electric_traction,
  wheels_to_era_ertms_033281                                                            (§7.1)
  eddy_current_brake     true if eddy-current brakes are used in service or emergency braking (§7.2; ERATV 4.7.4.1.1)
  eddy_current_brake_design  {"coils": 8, "coil_spacing": 180, "brake_length": 1508, "coil_width": 130,
                              "coil_current": [20, 95]}                                  (§7.2)
track (RINF, for one track in force):
  specific_checks        concept IRIs or codes of 1.1.1.3.7.1.2 ("FR_TC_100" …); [] when RINF says NA
  detection_limitation   1.1.1.3.7.1.4: true for "Y+1", false for NA
  eddy_current_braking   1.1.1.1.6.2: concept IRI or code ("20", "50")
  lgv                    true on a high-speed line

Verdicts, worst first: not_compatible, manual (an input is missing, or IG02037 gives no rule),
compatible_with_conditions, compatible.
"""
import csv, json, pathlib, re, sys

RULES = pathlib.Path(__file__).resolve().parent.parent / "rules" / "ig02037"
SPECIFIC = "http://data.europa.eu/949/concepts/train-detection-specific-checks/"
EDDY = "http://data.europa.eu/949/concepts/eddy-current-braking/"
ORDER = ["compatible", "compatible_with_conditions", "manual", "not_compatible"]


def _rows(name):
    with open(RULES / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Rules:
    def __init__(self):
        self.source = json.loads((RULES / "source.json").read_text(encoding="utf-8"))
        self.checks = {r["check"]: r for r in _rows("checks.csv")}
        self.route_values = _rows("route_values.csv")
        self.series = _rows("series.csv")
        self.design = {r["parameter"]: r for r in _rows("eddy_current_brake_design.csv")}
        self.params = {r["name"]: r for r in _rows("parameters.csv")}
        self.impedance_limit = float(self.params["impedance_limit_50hz"]["value"])
        self.presumed_after = int(self.params["impedance_presumed_after_year"]["value"])
        # the specific-check concept each check looks for, and what each eddy-current value means
        self.check_concept = {r["check"]: r["value"] for r in self.route_values
                              if r["check"] in ("6.1", "6.2", "7.1")}
        self.eddy_meaning = {r["value"]: r for r in self.route_values if r["check"] == "7.2"}


_RULES = None


def rules():
    global _RULES
    if _RULES is None:
        _RULES = Rules()
    return _RULES


def _concept(value, base):
    """A concept IRI from an IRI or a bare code ("FR_TC_100", "50")."""
    if value is None:
        return None
    value = str(value).strip()
    return value if value.startswith("http") else base + value


def parse_impedance(text):
    """(ohm, hz) from a number or ERATV's text; hz is None when the text gives none. None when nothing usable,
    including 0, which ERATV uses where no value is given."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return (float(text), None) if text > 0 else None
    s = str(text).strip().replace(",", ".")
    m = re.match(r"^0*(\d*\.?\d+)\s*(?:ohms?)?\s*(?:(?:per|for|at|@)\s*0*(\d*\.?\d+)\s*hz)?\s*$", s, re.I)
    if not m:
        return None
    ohm = float(m.group(1))
    hz = float(m.group(2)) if m.group(2) else None
    if ohm == 0:
        return None
    return ohm, hz


def train_impedance(units_ohm):
    """The equivalent impedance of units in parallel, 1 / Σ(1/Zᵢ) (§6.2 p.9)."""
    units = [float(z) for z in units_ohm]
    if not units or any(z <= 0 for z in units):
        raise ValueError("every unit needs a positive impedance")
    return 1 / sum(1 / z for z in units)


def series_family(vehicle):
    """(family, how): the §5.1 family from series_family, else from type_name by series.csv's patterns."""
    fam = vehicle.get("series_family")
    if fam is not None:
        return fam, "given"
    name = vehicle.get("type_name")
    if name is None:
        return None, None
    for r in rules().series:
        if re.search(r["name_pattern"], name, re.I):
            return r["family"], f"type name matched for {r['family']} ({r['pattern_note']}): confirm it"
    return "", "type name matched no family of §5.1"


def _result(check, verdict, reason, missing=(), remedy=None):
    c = rules().checks.get(check)
    return {"check": check, "title": c["title"] if c else "other specific check", "source": c["source"] if c else
            "RINF 1.1.1.3.7.1.2", "verdict": verdict, "reason": reason, "missing": list(missing),
            **({"remedy": remedy} if remedy else {})}


def _combine(check, applies, route, why_applies, why_route, missing):
    """The common shape of checks 5.1 to 7.1: not compatible only if the vehicle is concerned and the route has
    the equipment; compatible as soon as either is known not to hold."""
    remedy = rules().checks[check]["remedy"]
    if route is False:
        return _result(check, "compatible", why_route)
    if applies is False:
        return _result(check, "compatible", why_applies)
    if applies and route:
        return _result(check, "not_compatible", f"{why_applies}; {why_route}", remedy=remedy)
    return _result(check, "manual", "; ".join(w for w in (why_applies, why_route) if w), missing)


def _check_5_1(vehicle, track):
    fam, how = series_family(vehicle)
    families = {r["family"] for r in rules().series}
    applies = None if fam is None else fam in families
    why_v = (f"{fam} is a family of §5.1" if applies else "not ATER, AGC or Régiolis") if fam is not None else ""
    if how and how != "given":
        why_v = f"{why_v} ({how})" if why_v else how
    lim = track.get("detection_limitation")
    why_r = ("1.1.1.3.7.1.4 is Y+1: the section has a detection limitation" if lim else
             "1.1.1.3.7.1.4 is NA") if lim is not None else ""
    missing = (["series_family or type_name"] if fam is None else []) + (["detection_limitation"] if lim is None else [])
    return _combine("5.1", applies, lim, why_v, why_r, missing)


def _has(track, check):
    checks = track.get("specific_checks")
    if checks is None:
        return None
    return rules().check_concept[check] in {_concept(c, SPECIFIC) for c in checks}


def _check_6_1(vehicle, track):
    line = vehicle.get("powered_train_line")
    dc = _has(track, "6.1")
    why_v = ("the vehicle has a powered train line" if line else "no powered train line") if line is not None else ""
    why_r = ("1.1.1.3.7.1.2 has DC track circuits" if dc else "no DC track circuits in 1.1.1.3.7.1.2") \
        if dc is not None else ""
    if line and dc:
        return _result("6.1", "compatible_with_conditions", f"{why_v}; {why_r}: only with the train line unpowered",
                       remedy=rules().checks["6.1"]["remedy"])
    missing = (["powered_train_line"] if line is None else []) + (["specific_checks"] if dc is None else [])
    return _combine("6.1", None if line is None else bool(line), dc, why_v, why_r, missing)


def _check_6_2(vehicle, track):
    limit = rules().impedance_limit
    raw = vehicle.get("impedance_50hz_ohm")
    units = raw if isinstance(raw, list) else ([] if raw is None else [raw])
    parsed = [parse_impedance(u) for u in units]
    usable = [p for p in parsed if p and (p[1] is None or abs(p[1] - 50) < 0.01)]
    applies, why_v = None, ""
    if units and len(usable) == len(units):
        z = train_impedance([p[0] for p in usable])
        applies = z < limit
        n = len(units)
        why_v = (f"impedance at 50 Hz {z:.3g} Ω" + (f" for {n} units, 1/Σ(1/Zᵢ)" if n > 1 else "") +
                 (f" < {limit} Ω" if applies else f" ≥ {limit} Ω"))
    elif vehicle.get("first_authorised_year") is not None and len(units) <= 1 and vehicle.get("units", 1) == 1:
        year = int(vehicle["first_authorised_year"])
        if year > rules().presumed_after:
            applies, why_v = False, f"first authorised in {year}, after {rules().presumed_after}: presumed ≥ {limit} Ω (§6.2)"
    elif units:
        why_v = "an impedance could not be read as ohms at 50 Hz: " + ", ".join(
            str(u) for u, p in zip(units, parsed) if not (p and (p[1] is None or abs(p[1] - 50) < 0.01)))
    has50 = _has(track, "6.2")
    why_r = ("1.1.1.3.7.1.2 has 50 Hz track circuits" if has50 else "no 50 Hz track circuits in 1.1.1.3.7.1.2") \
        if has50 is not None else ""
    missing = (["impedance_50hz_ohm of every unit, or first_authorised_year for a single unit"] if applies is None
               else []) + (["specific_checks"] if has50 is None else [])
    return _combine("6.2", applies, has50, why_v, why_r, missing)


def _check_7_1(vehicle, track):
    keys = ("zp30_compatible_by_authorisation", "conforms_era_ertms_033281_v2")
    shown = [vehicle.get(k) for k in keys]
    diesel = vehicle.get("non_electric_traction")
    wheels = vehicle.get("wheels_to_era_ertms_033281")
    by_diesel = None if diesel is None else (bool(diesel) and wheels) if wheels is not None else (False if not diesel else None)
    evidence = shown + [by_diesel]
    if any(e is True for e in evidence):
        applies = False
        why_v = "compatibility with Zp30H/Zp30K shown by " + ", ".join(
            n for n, e in zip(("its authorisation or ERATV", "ERA/ERTMS/033281 v2.0+", "non-electric traction with conforming wheels"),
                              evidence) if e is True)
    elif all(e is False for e in evidence):
        applies, why_v = True, "compatibility with Zp30H/Zp30K not shown (§7.1)"
    else:
        applies, why_v = None, ""
    zp = _has(track, "7.1")
    why_r = ("1.1.1.3.7.1.2 has Zp30H/Zp30K detectors" if zp else "no Zp30H/Zp30K in 1.1.1.3.7.1.2") \
        if zp is not None else ""
    missing = ([k for k, e in zip(keys + ("non_electric_traction / wheels_to_era_ertms_033281",), evidence) if e is None]
               if applies is None else []) + (["specific_checks"] if zp is None else [])
    return _combine("7.1", applies, zp, why_v, why_r, missing)


def _design_ok(design):
    """True if the brake matches §7.2's design, False if not, None if a value is missing."""
    if not design:
        return None
    for name, r in rules().design.items():
        v = design.get(name)
        if v is None:
            return None
        lo, hi = float(r["min"]), float(r["max"])
        values = v if isinstance(v, (list, tuple)) else [v]
        if not all(lo <= float(x) <= hi for x in values):
            return False
    return True


def _check_7_2(vehicle, track):
    remedy = rules().checks["7.2"]["remedy"]
    ecb = vehicle.get("eddy_current_brake")
    if ecb is False:
        return _result("7.2", "compatible", "no eddy-current brakes")
    value = _concept(track.get("eddy_current_braking"), EDDY)
    meaning = rules().eddy_meaning.get(value)
    if ecb is None:
        if meaning and meaning["meaning"] == "check_passes":
            return _result("7.2", "compatible", meaning["label"])
        return _result("7.2", "manual", "", ["eddy_current_brake"])
    if meaning is None:
        if track.get("lgv") is False:
            return _result("7.2", "not_compatible", "eddy-current brakes on a classic line (§7.2): 1.1.1.1.6.2 not given",
                           remedy=remedy)
        return _result("7.2", "manual", "1.1.1.1.6.2 not given", ["eddy_current_braking"])
    label = f'1.1.1.1.6.2 is "{meaning["label"]}"'
    if meaning["meaning"] == "not_compatible":
        return _result("7.2", "not_compatible", f"eddy-current brakes; {label}", remedy=remedy)
    if meaning["meaning"] == "compatible_if_design":
        ok = _design_ok(vehicle.get("eddy_current_brake_design"))
        if ok:
            return _result("7.2", "compatible_with_conditions",
                           f"eddy-current brakes of the design of §7.2; {label}: the conditions of 1.1.1.1.6.4 apply",
                           remedy=remedy)
        if ok is False:
            return _result("7.2", "manual", f"eddy-current brakes of another design than §7.2's; {label}: a study by "
                                            "SNCF Réseau is needed (§7.2.1, note 2)", remedy=remedy)
        return _result("7.2", "manual", f"eddy-current brakes; {label}", ["eddy_current_brake_design"], remedy=remedy)
    return _result("7.2", "manual", f"{label}: {meaning['source']}")


def _others(track):
    """Specific checks of 1.1.1.3.7.1.2 for which IG02037 has no rule."""
    known = set(rules().check_concept.values())
    out = []
    for c in track.get("specific_checks") or []:
        iri = _concept(c, SPECIFIC)
        if iri not in known:
            out.append(_result("other", "manual", f"1.1.1.3.7.1.2 names {iri.rsplit('/', 1)[-1]}, for which IG02037 "
                                                  "gives no rule: read the document of 1.1.1.3.7.1.3"))
    return out


def evaluate(vehicle, track):
    results = [_check_5_1(vehicle, track), _check_6_1(vehicle, track), _check_6_2(vehicle, track),
               _check_7_1(vehicle, track), _check_7_2(vehicle, track)] + _others(track)
    worst = max((r["verdict"] for r in results), key=ORDER.index)
    return {"verdict": worst, "checks": results}


def _examples():
    ex = json.loads((RULES / "examples.json").read_text(encoding="utf-8"))
    out = evaluate(ex["rfn_express"]["vehicle"], ex["study_line"]["track"])
    by = {r["check"]: r for r in out["checks"]}
    lines = []
    for e in ex["expected"]:
        r = by[e["check"]]
        lines.append(f"§{e['check']:<4} {r['title'][:52]:<52} {r['verdict']:<16} (expected: {e['verdict']}; {e['source']})")
    imp = ex["impedance"]
    z = train_impedance(imp["units_ohm"])
    r = evaluate({"impedance_50hz_ohm": imp["units_ohm"]}, {"specific_checks": ["FR_TC_100"]})
    v = {c["check"]: c for c in r["checks"]}["6.2"]["verdict"]
    lines.append(f"§6.2 impedance of {imp['units_ohm']}: {z:.2f} Ω, on 50 Hz track circuits {v} "
                 f"(expected: {imp['train_ohm']} Ω, {imp['verdict_on_50hz_track_circuits']}; {imp['source']})")
    return lines


def main(argv):
    if len(argv) >= 2 and argv[1] == "examples":
        print("\n".join(_examples()))
    elif len(argv) == 3 and argv[1] == "check":
        q = json.loads(argv[2])
        print(json.dumps(evaluate(q.get("vehicle", {}), q.get("track", {})), ensure_ascii=False, indent=2))
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv)
