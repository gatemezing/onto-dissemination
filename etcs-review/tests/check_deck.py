#!/usr/bin/env python3
"""Offline checks of the ETCS review: the two data files agree with each other and with the ontology's rule,
and every figure the slides print (<Num …/>) resolves to a value.

Usage: python3 etcs-review/tests/check_deck.py [--build]   (--build also builds the slides: needs npm ci in etcs-review)
"""
import json, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
q = json.loads((ROOT / "data" / "rinf-etcs-quality.json").read_text())
onto = json.loads((ROOT / "data" / "ontology-etcs.json").read_text())
failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


# --- the measurement agrees with itself
lv, s, rd = q["totals"]["etcsByLevel"], q["summary"], q["readings"]
check(s["etcsInForce"] == sum(lv.values()), f"ETCS objects in force: the summary ({s['etcsInForce']:,}) is the sum of the levels")
check(rd["installed"] == lv.get("20", 0) + lv.get("30", 0) + lv.get("80", 0),
      f"installed ({rd['installed']:,}) = level 1 + level 2 + level 3, counted apart")
check(rd["asWritten"] <= rd["conditional"] <= rd["conditionalNotApplicableAccepted"] <= rd["installed"],
      "each reading of the rule is at least as lenient as the one before")
check(all(v["installed"] == rd["installed"] for v in q["totals"]["required"].values()),
      "every required parameter is counted over the same installed objects")
check(all(v["present"] + v["notYetAvailable"] <= v["installed"] for v in q["totals"]["required"].values()),
      "no parameter has more answers than objects")
check(all(d["passingV4"] == d["readings"].get("asWritten", d["passingV4"]) for d in q["datasets"])
      and sum(d["passingV4"] for d in q["datasets"]) >= rd["asWritten"],
      "the rule as written, counted two ways per dataset, agrees; datasets add up to at least the distinct total")
check(set(q["required"]) == set(onto["requiredByRule"]) and len(q["required"]) == 27,
      "the 27 parameters measured are the 27 the v4.0.0 rule names")
check(set(onto["checks"]["requiredOutsideEtcsDomain"]) == {"etcsNationalPacket44Function", "etcsRestrictionsConditionsDoc"},
      "the model check still finds the two rule parameters outside the ETCS domain")
de = s["de"]
check(de and de["installed"] == de["level1"] + de["level2"] and de["etcs"] >= de["installed"] + de["levelNotApplicable"],
      f"DB InfraGO: {de.get('installed')} installed = {de.get('level1')} L1 + {de.get('level2')} L2")
check(all(k in q["queries"] for k in ("levels", "levels_total", "required", "required_total", "readings", "readings_total")),
      "every query behind a figure is saved with the data")


# --- every <Num> the slides use resolves
def resolve(path, of=None, ds=None):
    root = onto if of == "onto" else (next((d for d in q["datasets"] if d["dataset"] == ds), None) if ds else q)
    for k in path.split("."):
        if isinstance(root, list) and k == "length":
            return len(root)
        if not isinstance(root, dict) or k not in root:
            return None
        root = root[k]
    return root


slides = (ROOT / "slides.md").read_text()
nums = re.findall(r"<Num\s+([^/>]*)/>", slides)
bad = []
for attrs in nums:
    a = dict(re.findall(r'(\w+)="([^"]*)"', attrs))
    if resolve(a.get("p", ""), a.get("of"), a.get("ds")) is None:
        bad.append(attrs.strip())
check(nums and not bad, f"{len(nums)} figures in the slides, all resolved" + (f"; unresolved: {bad}" if bad else ""))
for c in ("EtcsModel", "LevelBars", "ImTable", "Completeness", "RuleReadings", "CrossTab", "ParamTable"):
    check((ROOT / "components" / f"{c}.vue").exists() and f"<{c}" in slides, f"<{c}> is used and exists")
check((ROOT / "public" / "assets" / "etcs-synthetic-demo.webm").stat().st_size > 1_000_000, "the demo video is there")

if "--build" in sys.argv:
    r = subprocess.run(["npm", "run", "build"], cwd=ROOT, capture_output=True, text=True)   # the relative build a server gets
    check(r.returncode == 0 and (ROOT / "dist" / "index.html").exists(), "the slides build (tests/check_server_build.py serves them)")

print(f"{len(failures)} FAILED" if failures else "all checks pass")
sys.exit(1 if failures else 0)
