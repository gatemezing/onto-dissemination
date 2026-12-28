#!/usr/bin/env python3
"""SNCF Réseau's IG02038 (v03, 11 January 2022) applied to one vehicle on one stretch of track.

IG02038 is the procedure for checking a vehicle against the track construction ("armement de voie"), named by
RINF 1.1.1.1.2.4.4. Its tables are data in rules/ig02038/; this module only applies them, citing the table or
section behind each step. It does not replace the check, which the railway undertaking makes (TSI OPE
Appendix D1), and it does not know the RT (Renseignements Techniques): where the procedure reads a speed for the
vehicle's category or composition code from the RT, the result says so.

    python3 rcc-sncf-reseau/scripts/ig02038.py examples        the document's worked examples, with the results
    python3 rcc-sncf-reseau/scripts/ig02038.py check '{"vehicle": {...}, "track": {...}}'

vehicle: type ("locomotive", "multiple unit", "coach", "wagon", "track maintenance vehicle"), axle_mass_t (MNO for a
         locomotive, MND otherwise), max_speed_kmh, iadm_mm, and for a locomotive axles (4 or 6) and optionally
         bqst_kN with bqst_at_mm (130 or 150); optionally axle_mass_mxd_t with runs_in_mxd (LGV above 220 km/h).
track:   lgv (bool); rinf_group (RINF 1.1.1.1.2.4.1: 1, 2, 3-, 3+, 4-, 4+, 5) and/or profile, laying (LRS, BN-JC,
         BN-JA), sleepers_per_km, bar_length_m (BN only); rinf_line_load (C4, D4); rinf_cant_deficiency_mm
         (RINF 1.1.1.1.4.2); radius_m (0 = straight), prescribed_cant_mm; monthly_freight_tonnage_t.

Two choices the document leaves open, both checked against its examples:
- the ratio I/v/L is rounded to the nearest mm² before the Demaux tables (example 1: 134.4 -> 134);
- the speed allowed by the cant deficiency is rounded down to 5 km/h. The document reads that speed from the RT;
  the four examples that give it (80, 205, 210, 205 km/h) equal the formula of §6.2 rounded down to 5 km/h.
Without the rail profile, a locomotive's cell of Tables 7 to 10 is used only where the Vignole and the DC table give
the same one; on an LGV, a vehicle without a design speed gets the 220 km/h that §10 admits any vehicle at.
"""
import csv, json, math, pathlib, sys

RULES = pathlib.Path(__file__).resolve().parent.parent / "rules" / "ig02038"
SPEED_STEP_KMH = 5


def _rows(name):
    with open(RULES / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(v):
    return None if v in ("", None) else float(v)


class Rules:
    """The tables of rules/ig02038/, loaded once."""

    def __init__(self):
        self.params = {r["key"]: float(r["value"]) for r in _rows("parameters.csv")}
        self.groups = _rows("demaux_groups.csv")
        self.spacing = {r["laying"]: float(r["k"]) for r in _rows("sleeper_spacing.csv")}
        self.categories = _rows("running_categories.csv")
        self.loads = _rows("load_categories.csv")
        self.line_loads = {r["label"]: r["accepts_load_categories"].split() for r in _rows("line_load_aptitude.csv")}
        self.classes = _rows("loco_classes.csv")
        self.cells = {(r["aggressivity"], r["rail_type"], r["demaux_group"], r["loco_class"]): r
                      for r in _rows("loco_conditions.csv")}
        self.complementary = _rows("complementary_conditions.csv")
        self.lgv_mass = sorted(((float(r["speed_rate_kmh"]), float(r["max_axle_mass_mnd_t"]))
                                for r in _rows("lgv_axle_mass.csv")))
        self.profiles = {}
        for r in _rows("rail_profiles.csv"):
            for alias in r["aliases"].split("|"):
                self.profiles[alias.strip().lower()] = r


R = None


def rules():
    global R
    R = R or Rules()
    return R


# --- track -------------------------------------------------------------------------------------------------

def sleeper_spacing(laying, sleepers_per_km, bar_length_m=None):
    """L in metres, Table 1."""
    k = rules().spacing[laying]
    if k and not bar_length_m:
        raise ValueError(f"{laying} needs the bar length")
    return 1000.0 / (sleepers_per_km - (k / bar_length_m if k else 0))


def profile(name):
    return rules().profiles.get(name.strip().lower()) if name else None


def group_for_ratio(ratio):
    """Demaux group of a rounded ratio, Table 2; None below 100 mm²."""
    for g in rules().groups:
        lo, hi = _num(g["ratio_min_mm2"]), _num(g["ratio_max_mm2"])
        if ratio >= lo and (hi is None or ratio <= hi):
            return g["group"]
    return None


def group_for_rinf(value):
    for g in rules().groups:
        if str(value).strip() == g["rinf_value"]:
            return g["group"]
    return None


# --- vehicle -----------------------------------------------------------------------------------------------

def running_category(iadm_mm):
    """§6.3: I from 130 mm, II from 150 mm, III at 165 mm."""
    if iadm_mm is None:
        return None
    best = None
    for c in rules().categories:
        lo, below = _num(c["iadm_min_mm"]), _num(c["iadm_below_mm"])
        if iadm_mm >= lo and (below is None or iadm_mm < below):
            best = c["category"]
    return best


def load_category(axle_mass_t):
    """Table 5: C up to 20 t, D above 20 t up to 22.5 t; None above."""
    for c in rules().loads:
        above, hi = _num(c["axle_mass_above_t"]), _num(c["axle_mass_max_t"])
        if (above is None or axle_mass_t > above) and axle_mass_t <= hi:
            return c["load_category"]
    return None


def loco_class(axles, axle_mass_t=None, bqst_kN=None, bqst_at_mm=None):
    """(class, aggressivity, how) by §6.4, §6.5 and Table 35; class None if outside the classes."""
    p = rules().params
    classes = [c for c in rules().classes if int(c["axles"]) == axles]
    if not classes:
        return None, None, f"no class for {axles} axles"
    limit = p["loc4_axle_mass_max"] if axles == 4 else p["loc6_axle_mass_max"]
    if axle_mass_t is not None and axle_mass_t > limit:
        return None, None, f"axle mass {axle_mass_t} t above {limit} t (§6.7)"
    if bqst_kN is not None and bqst_at_mm in (130, 150):
        col = f"bqst_ref_{bqst_at_mm}_kN"
        for c in sorted(classes, key=lambda c: float(c[col])):
            if bqst_kN <= float(c[col]):
                aggr = "low" if bqst_kN <= p[f"bqst_low_max_{bqst_at_mm}"] else "high"
                return c["class"], aggr, f"Bqst {bqst_kN} kN at {bqst_at_mm} mm <= {c[col]} kN (Table 35)"
        return None, None, f"Bqst {bqst_kN} kN above every class at {bqst_at_mm} mm (Table 35)"
    if axle_mass_t is None:
        return None, None, "neither Bqst nor the axle mass in MNO"
    for c in sorted(classes, key=lambda c: float(c["axle_mass_mno_t"])):
        if axle_mass_t <= float(c["axle_mass_mno_t"]):
            aggr = "low" if axle_mass_t <= p["low_aggressivity_axle_mass_max"] else "high"
            return c["class"], aggr, f"Bqst unknown: axle mass {axle_mass_t} t rounded up to {c['class']} (§6.4, §6.5)"
    return None, None, f"axle mass {axle_mass_t} t above every class"


CELL_FIELDS = ("outcome", "max_speed_kmh", "max_cant_deficiency_mm", "radius_below_m", "speed_below_radius_kmh")


def same_cell(a, b):
    """True if two cells of Tables 7 to 10 give the same outcome and limits. A cell that sends to Table 36 or 37
    never counts as the same: those tables read the rail mass, which only the profile gives."""
    return (not a["outcome"].startswith("see_table_") and not b["outcome"].startswith("see_table_")
            and all(a[k] == b[k] for k in CELL_FIELDS))


# --- speeds ------------------------------------------------------------------------------------------------

def cant_speed(radius_m, imax_mm, prescribed_cant_mm):
    """V_Imax = sqrt(R / 11.8 x (Imax + dp)), §6.2, rounded down to 5 km/h; None on straight track."""
    if not radius_m:
        return None
    v = math.sqrt(radius_m / rules().params["cant_coefficient"] * (imax_mm + prescribed_cant_mm))
    return int(v // SPEED_STEP_KMH * SPEED_STEP_KMH)


def lgv_mass_speed(axle_mass_t):
    """Highest speed rate of Table 11 whose mass the axle does not exceed; None if it exceeds them all."""
    ok = [rate for rate, m in rules().lgv_mass if axle_mass_t <= m]
    return int(max(ok)) if ok else None


# --- the check ---------------------------------------------------------------------------------------------

def evaluate(vehicle, track):
    p = rules().params
    steps, missing, notes = [], [], []
    res = {"verdict": None, "speed_kmh": None, "max_cant_deficiency_mm": None}
    speeds, imaxes = [], []
    restricted = False

    def step(rule, source, detail):
        steps.append({"rule": rule, "source": source, "detail": detail})

    vtype = vehicle.get("type")
    vmax = vehicle.get("max_speed_kmh")
    mass = vehicle.get("axle_mass_t")
    if vmax:
        speeds.append(vmax)
    iadm = vehicle.get("iadm_mm")
    if iadm is not None:
        imaxes.append(iadm)
    cat = running_category(iadm)
    res["category"] = cat
    step("running category", "§6.3", f"I_adm {iadm} mm -> category {cat}" if iadm is not None else "I_adm unknown")
    if iadm is None:
        missing.append("iadm_mm")

    # The track: Demaux group from RINF, and the ratio when the construction is known.
    group = group_for_rinf(track["rinf_group"]) if track.get("rinf_group") else None
    prof = profile(track.get("profile"))
    rail = prof["rail_type"] if prof else track.get("rail_type")
    ratio = spacing = None
    if prof and track.get("laying") and track.get("sleepers_per_km"):
        try:
            spacing = sleeper_spacing(track["laying"], track["sleepers_per_km"], track.get("bar_length_m"))
            ratio = int(math.floor(float(prof["i_over_v_cm3"]) / spacing + 0.5))
            step("ratio I/v/L", "§6.1, Table 1, Annex 1",
                 f"{prof['profile']}: I/v {prof['i_over_v_cm3']} cm3, L {spacing:.3f} m -> {ratio} mm2")
            g2 = group_for_ratio(ratio)
            if group and g2 and g2 != group:
                notes.append(f"RINF gives Demaux group {group}, the ratio {ratio} mm2 gives {g2}: RINF is used")
            group = group or g2
        except ValueError as e:
            notes.append(str(e))
    res.update(demaux_group=group, ratio_mm2=ratio)
    lgv = bool(track.get("lgv"))
    step("line", "§7", "LGV" if lgv else f"classic line, Demaux group {group}, rail {rail}")

    def finish(verdict):
        res["verdict"] = verdict
        res["steps"], res["missing"], res["notes"] = steps, missing, notes
        return res

    if vtype == "locomotive":
        if not vehicle.get("axles"):
            missing.append("axles")
            return finish("manual")
        cls, aggr, how = loco_class(vehicle["axles"], mass, vehicle.get("bqst_kN"), vehicle.get("bqst_at_mm"))
        res.update(loco_class=cls, aggressivity=aggr)
        step("locomotive class", "§6.4, §6.5, Table 35", how)
        if cls is None:
            return finish("manual")

    # Load D (wagons and track maintenance vehicles): the line must be apt to load D, everywhere (Table 6).
    if vtype in ("wagon", "track maintenance vehicle"):
        if mass is None:
            missing.append("axle_mass_t")
            return finish("manual")
        load = load_category(mass)
        res["load_category"] = load
        step("load category", "Table 5", f"axle mass {mass} t in MND -> load {load}")
        if load is None:
            notes.append(f"axle mass {mass} t is above 22.5 t: outside the procedure")
            return finish("manual")
        accepts = rules().line_loads.get(track.get("rinf_line_load") or "", None)
        if load == "D":
            if accepts is None:
                missing.append("rinf_line_load")
                return finish("manual")
            if "D" not in accepts:
                step("load aptitude", "§6.6, §8.5, §9.4", f"line {track.get('rinf_line_load')} is apt to load C only")
                return finish("not_compatible")
            step("load aptitude", "§6.6, §8.5, §9.4",
                 f"line {track.get('rinf_line_load')} is apt to load D: under the RT conditions for trains in load D")

    if lgv:
        # §10: up to 220 km/h nothing more; above, the axle mass of Table 11 caps the speed.
        if not vmax:
            # Without the design speed, only the 220 km/h of §10 is certain.
            speeds.append(p["lgv_speed_threshold"])
            restricted = True
            missing.append("max_speed_kmh")
            notes.append("design speed unknown: up to 220 km/h on an LGV; above, Table 11 needs it (§10)")
        elif vmax > p["lgv_speed_threshold"]:
            if mass is None:
                missing.append("axle_mass_t")
                return finish("manual")
            cap = lgv_mass_speed(mass)
            if cap is None:
                notes.append("axle mass in MND above every mass of Table 11: for more than 220 km/h, SNCF Réseau "
                             "may set specific conditions (§10)")
            if vehicle.get("runs_in_mxd") and vehicle.get("axle_mass_mxd_t") is not None:
                cap_mxd = lgv_mass_speed(vehicle["axle_mass_mxd_t"])
                cap = min(c for c in (cap, cap_mxd) if c) if (cap and cap_mxd) else None
            cap = cap or int(p["lgv_mxd_speed_cap"])
            step("LGV axle mass", "§10, Table 11", f"axle mass {mass} t in MND -> at most {cap} km/h")
            if cap < vmax:
                speeds.append(cap)
                restricted = True
    elif group in ("4h", "5"):
        step("Demaux group 4 haut or 5", "§9", "no restriction from the track construction")
    elif group is None:
        missing.append("rinf_group or the track construction")
        return finish("manual")
    elif vtype == "locomotive":
        if rail in ("vignole", "dc"):
            cell = rules().cells.get((aggr, rail, group, cls))
        else:
            # Without the profile, the rail type is unknown. Where the Vignole table and the DC table give the same
            # cell, the rail type doesn't change the outcome and isn't needed.
            both = [rules().cells.get((aggr, r, group, cls)) for r in ("vignole", "dc")]
            if None in both or not same_cell(*both):
                missing.append("rail type (from the profile)")
                return finish("manual")
            cell = {**both[0], "source": f"{both[0]['source']} and {both[1]['source']}"}
            notes.append(f"rail type unknown: {both[0]['table']} (Vignole) and {both[1]['table']} (DC) give the same")
        if cell is None:
            notes.append(f"no cell for {cls} ({aggr} aggressivity), group {group}, rail {rail}")
            return finish("manual")
        if ratio is not None and not float(cell["ratio_min_mm2"]) <= ratio <= float(cell["ratio_max_mm2"]):
            notes.append(f"ratio {ratio} mm2 is outside the {cell['ratio_min_mm2']}-{cell['ratio_max_mm2']} mm2 of "
                         f"group {group} in {cell['table']}: not covered, ask SNCF Réseau")
            return finish("manual")
        step("Demaux table", cell["source"], f"{cls}, group {group}, rail {rail}: {cell['outcome']}"
             + (f", {cell['max_speed_kmh']} km/h" if cell["max_speed_kmh"] else "")
             + (f", I max {cell['max_cant_deficiency_mm']} mm" if cell["max_cant_deficiency_mm"] else ""))
        outcome = cell["outcome"]
        if outcome == "forbidden":
            return finish("not_compatible")
        if outcome == "hauled_30":
            res["speed_kmh"] = int(p["hauled_only_speed"])
            notes.append("only as a vehicle not taking part in traction (en véhicule), at 30 km/h")
            return finish("hauled_only")
        if outcome.startswith("see_table_"):
            table = "Table " + outcome.rsplit("_", 1)[1]
            need = {"ratio": ratio, "rail mass": prof and float(prof["linear_mass_kg_m"]), "sleeper spacing": spacing}
            if any(v is None for v in need.values()):
                missing.extend(k for k, v in need.items() if v is None)
                return finish("manual")
            tm = track.get("monthly_freight_tonnage_t")
            row = None
            for r in sorted((r for r in rules().complementary if r["table"] == table), key=lambda r: int(r["rank"])):
                ok = (ratio >= float(r["ratio_min_mm2"])
                      and (not r["ratio_max_mm2"] or ratio <= float(r["ratio_max_mm2"]))
                      and need["rail mass"] >= float(r["rail_mass_min_kg_m"])
                      and spacing <= float(r["sleeper_spacing_max_m"]) + 1e-9)
                if ok and r["monthly_freight_tonnage_max_t"]:
                    if tm is None:
                        notes.append(f"{table} row {r['rank']} needs the monthly freight tonnage: skipped")
                        ok = False
                    else:
                        ok = tm <= float(r["monthly_freight_tonnage_max_t"])
                if ok:
                    row = r
                    break
            if row is None:
                notes.append(f"no row of {table} is met: not covered by the procedure, ask SNCF Réseau")
                return finish("manual")
            step("complementary conditions", f"{table}, row {row['rank']}",
                 f"{row['max_speed_kmh']} km/h, I max {row['max_cant_deficiency_mm']} mm")
            speeds.append(float(row["max_speed_kmh"]))
            imaxes.append(float(row["max_cant_deficiency_mm"]))
            restricted = True
        elif outcome == "limits":
            restricted = True
            if cell["max_speed_kmh"]:
                speeds.append(float(cell["max_speed_kmh"]))
            if cell["max_cant_deficiency_mm"]:
                imaxes.append(float(cell["max_cant_deficiency_mm"]))
            if cell["radius_below_m"]:
                r = track.get("radius_m")
                if r is None:
                    notes.append(f"{cell['speed_below_radius_kmh']} km/h if R < {cell['radius_below_m']} m: radius unknown")
                elif 0 < r < float(cell["radius_below_m"]):
                    speeds.append(float(cell["speed_below_radius_kmh"]))
    else:
        step("Demaux groups 1 to 4 bas", "§8.3 to §8.6", f"{vtype}: no restriction from the track construction")

    # I max of the vehicle on this track: the least of I_adm and the Demaux limits (§6.2). In a curve the line's
    # operating limit (RINF 1.1.1.1.4.2) also applies, and gives the speed the cant deficiency allows.
    imax = min(imaxes) if imaxes else None
    res["max_cant_deficiency_mm"] = int(imax) if imax is not None else None
    radius = track.get("radius_m")
    if radius:
        curve = imaxes + ([track["rinf_cant_deficiency_mm"]] if track.get("rinf_cant_deficiency_mm") is not None else [])
        if not curve or track.get("prescribed_cant_mm") is None:
            missing.append("I max or the prescribed cant")
        else:
            imax = min(curve)
            v = cant_speed(radius, imax, track["prescribed_cant_mm"])
            step("speed from the cant deficiency", "§6.2",
                 f"R {radius} m, I max {imax:g} mm, dp {track['prescribed_cant_mm']} mm -> {v} km/h")
            speeds.append(v)
    elif radius is None:
        notes.append("radius unknown: the speed allowed by the cant deficiency is not computed")
    res["speed_kmh"] = int(min(speeds)) if speeds else None
    notes.append("and not above the RT speed for trains of the vehicle's category or composition code")
    return finish("compatible_with_restrictions" if restricted else "compatible")


def main(argv):
    if len(argv) > 1 and argv[1] == "check":
        q = json.loads(argv[2])
        print(json.dumps(evaluate(q["vehicle"], q["track"]), ensure_ascii=False, indent=2))
        return
    ex = json.loads((RULES / "examples.json").read_text(encoding="utf-8"))
    for c in ex["cases"]:
        r = evaluate(c["vehicle"], c["track"])
        speed = f"{r['speed_kmh']} km/h" if r["speed_kmh"] else "-"
        rt = f"; RT {c['rt_speed_kmh']} km/h" if "rt_speed_kmh" in c else ""
        print(f"{c['source'][:58]:58} {r['verdict']:30} {speed:>8}  (expected: {c['expected']['verdict']}"
              + (f", {c['expected']['speed_kmh']} km/h" if "speed_kmh" in c["expected"] else "") + rt + ")")


if __name__ == "__main__":
    main(sys.argv)
