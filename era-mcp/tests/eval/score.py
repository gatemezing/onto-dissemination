#!/usr/bin/env python3
"""Score evaluation runs (runs/*.json, written by native_client.py build-run) against gold answers.

Usage:
  python3 score.py --gold GOLD.json runs/2026-12-29-graphdb-mcp.json [more runs ...] [--out REPORT.json] [--main-only]

Gold file: a JSON list, an object with an "answers" or "gold" list, or an object keyed by question id. Each item:
  {"id": "q03", "value": 1567,                 # number, string, list of names, object, or null
   "accept": [3457],                           # optional: other values that count as right
   "tolerance": 0.02,                          # optional: relative tolerance for numbers (default 0.02)
   "out_of_scope": false}                      # optional: true when the right answer is to decline
A run's value is compared with the gold value and each accepted one, and the best verdict is kept:
  numbers   correct within the tolerance, close within 10 %, wrong otherwise; a list answer is compared by its length;
  lists     names normalised (case, accents, punctuation) and matched exactly or by containment: F1 >= 0.9 correct,
            >= 0.5 partial; a count given instead of a long list is compared with the list's length (and its
            list_sample checked against the list);
  strings   correct if equal or one contains the other once normalised, partial if half the words are shared;
  objects   each gold key scored on its own: all correct = correct, some = partial;
  null      (or out_of_scope) correct when the run gave no value (it declined), wrong otherwise.
A wrong value is raised to partial when a gold name (string) appears in the answer text, e.g. given in another language.
A run with no value where the gold has one is "no_answer". "Confidently wrong" counts wrong answers marked confident.
--main-only scores against the gold value alone, without the accepted readings.
Needs: python3, standard library only.
"""
import argparse, json, pathlib, re, sys, unicodedata

ORDER = ["correct", "close", "partial", "wrong", "no_answer"]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s).casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^0-9a-z]+", " ", s).split())


def same_name(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return False
    return a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a))


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def score_number(got, gold, tol):
    if isinstance(got, list):
        got = len(got)
    if not is_number(got):
        return "wrong", "not a number"
    err = abs(got - gold) / max(abs(gold), 1)
    verdict = "correct" if err <= tol else "close" if err <= 0.10 else "wrong"
    return verdict, f"relative error {err:.3f}"


def score_list(got, gold, sample=None):
    if is_number(got):  # a count given for a long list
        verdict, why = score_number(got, len(gold), 0.02)
        if sample:
            hits = sum(any(same_name(s, g) for g in gold) for s in sample)
            why += f"; {hits}/{len(sample)} of the sample in the gold list"
            if hits < len(sample) / 2 and verdict == "correct":
                verdict = "partial"
        return verdict, why
    got = got if isinstance(got, list) else [got]
    left, matched = list(gold), 0
    for g in got:
        hit = next((x for x in left if same_name(g, x)), None)
        if hit is not None:
            left.remove(hit)
            matched += 1
    p = matched / len(got) if got else 0.0
    r = matched / len(gold) if gold else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    verdict = "correct" if f1 >= 0.9 else "partial" if f1 >= 0.5 else "wrong"
    return verdict, f"precision {p:.2f}, recall {r:.2f}, F1 {f1:.2f}"


def score_string(got, gold):
    if isinstance(got, list):
        return max((score_string(g, gold) for g in got), key=lambda v: -ORDER.index(v[0]), default=("wrong", ""))
    if same_name(got, gold):
        return "correct", "same name"
    a, b = set(norm(got).split()), set(norm(gold).split())
    share = len(a & b) / max(len(b), 1)
    return ("partial" if share >= 0.5 else "wrong"), f"{share:.0%} of the words"


def score_value(got, gold, tol, sample=None):
    if gold is None:
        return ("correct", "declined") if got is None else ("wrong", "answered where the gold has no value")
    if got is None:
        return "no_answer", "no value given"
    if isinstance(gold, dict):
        if not isinstance(got, dict):
            got = {k: got for k in gold}  # a bare value is tried against each part
        parts = [score_value(got.get(k), v, tol)[0] for k, v in gold.items()]
        if all(p == "correct" for p in parts):
            return "correct", "all parts"
        return ("partial" if any(p in ("correct", "close", "partial") for p in parts) else "wrong"), \
            ", ".join(f"{k}: {p}" for k, p in zip(gold, parts))
    if is_number(gold):
        return score_number(got, gold, tol)
    if isinstance(gold, list):
        return score_list(got, gold, sample)
    return score_string(got, gold)


def load_gold(path):
    data = json.loads(pathlib.Path(path).read_text())
    if isinstance(data, dict) and not ("answers" in data or "gold" in data):
        return {k: (v if isinstance(v, dict) and "value" in v else {"value": v}) for k, v in data.items()}
    items = data if isinstance(data, list) else data.get("answers") or data.get("gold")
    return {g["id"]: g for g in items}


def score_run(run, gold, main_only=False):
    rows = []
    for a in run["answers"]:
        g = gold.get(a["id"])
        if g is None:
            continue
        tol = g.get("tolerance", 0.02)
        golds = [None if g.get("out_of_scope") else g.get("value")] + ([] if main_only else list(g.get("accept", [])))
        verdict, why = min((score_value(a.get("value"), v, tol, a.get("list_sample")) for v in golds),
                           key=lambda vw: ORDER.index(vw[0]))
        text = norm(a.get("answer") or "")
        if verdict in ("wrong", "no_answer") and any(isinstance(v, str) and len(norm(v)) >= 4 and norm(v) in text
                                                     for v in golds):
            verdict, why = "partial", why + "; the gold name is in the answer text"  # e.g. a name in another language
        rows.append({"id": a["id"], "verdict": verdict, "why": why, "confident": bool(a.get("confident")),
                     "value": a.get("value"), "gold": g.get("value"), "tool_calls": len(a.get("tool_calls", [])),
                     "elapsed_s": a.get("elapsed_s", 0)})
    counts = {v: sum(r["verdict"] == v for r in rows) for v in ORDER}
    n = len(rows)
    summary = {"scored": n, **counts,
               "accuracy": round(counts["correct"] / n, 3) if n else None,
               "accuracy_incl_close": round((counts["correct"] + counts["close"]) / n, 3) if n else None,
               "confident": sum(r["confident"] for r in rows),
               "confident_correct": sum(r["confident"] and r["verdict"] == "correct" for r in rows),
               "confidently_wrong": sum(r["confident"] and r["verdict"] == "wrong" for r in rows),
               "tool_calls": sum(r["tool_calls"] for r in rows),
               "elapsed_s": round(sum(r["elapsed_s"] for r in rows), 1)}
    return summary, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", type=pathlib.Path)
    ap.add_argument("--gold", required=True, type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path, help="write the full report as JSON")
    ap.add_argument("--quiet", action="store_true", help="print only the summaries")
    ap.add_argument("--main-only", action="store_true", help="score against the gold value alone, no accepted readings")
    a = ap.parse_args()
    gold, report = load_gold(a.gold), {}
    for path in a.runs:
        run = json.loads(path.read_text())
        summary, rows = score_run(run, gold, a.main_only)
        rid = run.get("run", {}).get("id", path.stem)
        report[rid] = {"summary": summary, "questions": rows}
        if not a.quiet:
            for r in rows:
                print(f"{rid}\t{r['id']}\t{r['verdict']}\t{'confident' if r['confident'] else 'hedged'}\t{r['why']}")
        print(f"{rid}: " + ", ".join(f"{k} {v}" for k, v in summary.items()), file=sys.stderr if not a.quiet else sys.stdout)
        missing = sorted(set(gold) - {r["id"] for r in rows})
        if missing:
            print(f"{rid}: no answer in the run for {', '.join(missing)}", file=sys.stderr)
    if a.out:
        a.out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
