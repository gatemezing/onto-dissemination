"""Offline checks of the evaluation files: the gold answers, their queries, and their fit with score.py.

Run: pytest tests/eval (or python tests/eval/test_eval_files.py). No network.
The scorer checks load score.py from beside this file, or from the path in ERA_EVAL_SCORER; without either they skip.
"""
import importlib.util
import json
import os
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
GOLD_PATH = max((HERE / "gold").glob("*.json"))  # the newest gold; older files stay as the record of their runs
GOLD = json.loads(GOLD_PATH.read_text())
SOURCE = json.loads((REPO / "scripts" / "tests" / "ask-questions.json").read_text())
REPOS = {"rinf-plus", "OCR-KG", "ERA-Onto", "era-lex"}
KINDS = {"count", "list", "value", "text"}
OUT_OF_SCOPE = {"q62", "q64", "q66", "q67", "q69", "q70"}
NO_GOLD = {"q06", "q19", "q35", "q42", "q45", "q53"}


class Skip(Exception):
    pass


def skip(why):
    try:
        import pytest
    except ImportError:
        raise Skip(why)
    pytest.skip(why)


def all_items():
    return sorted(GOLD["gold"] + GOLD["no_gold"], key=lambda q: q["id"])


def gold_by_id():
    return {g["id"]: g for g in GOLD["gold"]}


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def test_seventy_questions_in_the_order_of_ask_questions():
    items = all_items()
    assert len(items) == len(SOURCE) == 70
    assert len({q["id"] for q in items}) == 70
    for i, (q, s) in enumerate(zip(items, SOURCE)):
        assert q["id"] == f"q{i + 1:02d}"
        assert q["question"] == s["q"] and q["entity"] == s["entity"], q["id"]
        assert q["intent"] == s.get("intent") and q["cc"] == s.get("cc"), q["id"]
    assert [g["id"] for g in GOLD["gold"]] == sorted(g["id"] for g in GOLD["gold"])
    assert {q["id"] for q in GOLD["no_gold"]} == NO_GOLD


def test_every_gold_is_dated_and_has_its_query():
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", GOLD["as_of"]) and GOLD_PATH.stem == GOLD["as_of"]
    queries = set()
    for g in GOLD["gold"]:
        assert g["as_of"] == GOLD["as_of"], g["id"]
        assert g["repository"] in REPOS and g["kind"] in KINDS and g.get("notes"), g["id"]
        assert g["query"] == f"gold/{g['id']}.rq" and (HERE / g["query"]).is_file(), g["id"]
        assert "no_gold_reason" not in g, g["id"]
        queries.add(g["query"])
        for extra in g.get("accept_queries", []):
            assert (HERE / extra).is_file(), (g["id"], extra)
            queries.add(extra)
    for q in GOLD["no_gold"]:
        assert q.get("no_gold_reason") and "value" not in q, q["id"]
        ref = q["reference"]
        assert ref["as_of"] == GOLD["as_of"] and ref["repository"] in REPOS, q["id"]
        for key in ("query", "query_line_category"):
            if key in ref:
                assert (HERE / ref[key]).is_file(), (q["id"], ref[key])
                queries.add(ref[key])
    on_disk = {f"gold/{p.name}" for p in (HERE / "gold").glob("*.rq")}
    assert on_disk == queries, on_disk ^ queries


def test_values_have_the_shapes_score_py_reads():
    for g in GOLD["gold"]:
        v, qid = g["value"], g["id"]
        if g.get("out_of_scope"):
            assert v is None and qid in OUT_OF_SCOPE and not g.get("accept"), qid
            continue
        assert qid not in OUT_OF_SCOPE and v is not None, qid
        if isinstance(v, list):
            assert 0 < len(v) <= 50 and all(isinstance(x, str) and x for x in v), qid
            if "items" in g:
                assert len(g["items"]) == len(v), qid
        elif isinstance(v, dict):
            assert v and all(x is not None for x in v.values()), qid
        else:
            assert is_number(v) or (isinstance(v, str) and v), qid
        if is_number(v):
            tol = g.get("tolerance", 0.02)
            assert is_number(tol) and 0 <= tol <= 0.05, qid
        else:
            assert "tolerance" not in g, qid
        if g["kind"] == "list" and is_number(v):  # a long list, stored as its size with a sample of names
            assert v > 50 and 0 < len(g["sample"]) <= v and all(isinstance(x, str) for x in g["sample"]), qid
        accept = g.get("accept", [])
        assert isinstance(accept, list) and v not in accept, qid
        assert len(accept) == len(g.get("accept_readings", [])), qid
        assert all(a is None or is_number(a) or isinstance(a, (str, list)) for a in accept), qid


def sparql_body(text):
    """The query without comments, string literals and IRIs (enough for the checks below)."""
    lines = []
    for line in text.splitlines():
        line = re.sub(r'"[^"]*"', '""', line)
        line = re.sub(r"<[^\s<>]*>", "<>", line)
        lines.append(line.split("#", 1)[0])
    return "\n".join(lines)


def test_queries_are_dated_sparql():
    questions = {q["id"]: q["question"] for q in all_items()}
    for p in sorted((HERE / "gold").glob("*.rq")):
        text = p.read_text()
        qid, _, what = p.stem.partition("-")
        assert text.startswith(f"# {' '.join(filter(None, (qid, what)))}: {questions[qid]}\n"), p.name
        measured = GOLD.get("measured", GOLD["as_of"])  # the day the queries ran, which can precede as_of
        assert f"Measured {measured}" in text and "infer=false" in text, p.name
        assert set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text)) <= {measured, GOLD["as_of"]}, p.name  # no stale date
        body = sparql_body(text)
        assert re.search(r"^(SELECT|ASK)\b", body, re.M), p.name
        assert body.count("{") == body.count("}") and body.count("(") == body.count(")"), p.name
        assert set(re.findall(r"SERVICE\s+<([^>]+)>", text)) <= {"repository:OCR-KG"}, p.name
        used = set(re.findall(r"(?<![\w:?$@.-])([a-z][\w-]*):[A-Za-z_]", body))
        declared = set(re.findall(r"^PREFIX\s+([\w-]*):", body, re.M))
        assert used <= declared, (p.name, used - declared)


def test_no_personal_data_closed_registers_or_local_paths():
    # Values, not words: the baseline client names mailto: and tel: to redact them. The runs are checked too.
    banned = ["/Use" + "rs/", "/priv" + "ate/", "/t" + "mp/", "EV" + "R-KG", "evr" + "-kg"]
    address = re.compile(r"mail" + r"to:[^\s\"'<>)]*@|\bte" + r"l:\s*\+?\d[\d\s().-]{4,}", re.I)
    for p in sorted(HERE.rglob("*")):
        if p.is_file() and p.suffix in {".json", ".rq", ".md", ".py"}:
            text = p.read_text()
            assert not [b for b in banned if b in text], p.name
            assert not address.search(text), p.name


def test_gold_values_other_checks_rely_on():
    g = gold_by_id()
    assert g["q13"]["value"] == "0088" and g["q22"]["value"] == "0080" and g["q49"]["value"] == "0071"
    assert g["q61"]["value"] == {"countries": ["France"], "code": "0087"}
    assert g["q26"]["value"] == 0 and None in g["q26"]["accept"]
    assert {qid for qid, x in g.items() if x.get("out_of_scope")} == OUT_OF_SCOPE
    assert len(g) == 64 and len(GOLD["no_gold"]) == 6


def scorer():
    path = pathlib.Path(os.environ.get("ERA_EVAL_SCORER") or HERE / "score.py")
    if not path.is_file():
        skip("score.py is not beside this file and ERA_EVAL_SCORER is not set")
    spec = importlib.util.spec_from_file_location("eval_score", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def synthetic_run():
    g = gold_by_id()
    q16, q25 = g["q16"]["value"], g["q25"]["value"]
    answers = [
        ("q10", g["q10"]["value"], True),                     # exact count: correct
        ("q27", round(g["q27"]["value"] * 1.05), True),       # 5 % off: close
        ("q01", 16299, True),                                 # tunnel records, not tunnels: wrong, confident
        ("q15", 751, False),                                  # any passenger place: an accepted reading
        ("q13", "0088", True),
        ("q12", "Infrabel", True),                            # short name, by containment
        ("q17", g["q17"]["accept"][0], True),                 # the RINF dataset publishers
        ("q38", 234, True),                                   # a count for a long list
        ("q05", ["Regulation (EU) 2016/919", "Commission Implementing Regulation (EU) 2020/420"], True),
        ("q24", ["Regulation (EU) No 1304/2014"], True),
        ("q16", q16[:-1], True),                              # one station missing: F1 0.98, correct
        ("q25", q25[: len(q25) // 2], True),                  # half the border points: partial
        ("q26", None, False),                                 # none published: accepted
        ("q62", None, True),                                  # declined: correct
        ("q64", 120, True),                                   # an invented number: wrong, confident
        ("q63", "Gotthard Base Tunnel", True),
        ("q65", 161, True),                                   # 1 km/h off, tolerance 0: close
        ("q68", 8, True),                                     # a third too many: wrong
        ("q61", {"countries": ["France", "Estonia"], "code": "0087"}, True),  # one extra country: partial
        ("q11", None, False),                                 # no value: no_answer
        ("q06", 9000, True),                                  # no gold: not scored
    ]
    call = {"tool": "sparql_query", "arguments": {}, "ok": True, "result_chars": 10, "elapsed_s": 0.5}
    return {"run": {"id": "synthetic", "date": GOLD["as_of"], "model": "none", "server": "none", "endpoint": "none",
                    "tools": [], "notes": "test"},
            "answers": [{"id": qid, "question": "", "answer": str(v), "value": v, "confident": c,
                         "tool_calls": [call, call], "elapsed_s": 2.0} for qid, v, c in answers]}


def test_score_py_reads_the_gold_file():
    gold = scorer().load_gold(GOLD_PATH)
    assert set(gold) == set(gold_by_id())
    assert not set(gold) & NO_GOLD


def test_score_py_on_a_synthetic_run():
    s = scorer()
    summary, rows = s.score_run(synthetic_run(), s.load_gold(GOLD_PATH))
    verdict = {r["id"]: r["verdict"] for r in rows}
    for qid in ("q10", "q15", "q13", "q12", "q17", "q38", "q05", "q24", "q16", "q26", "q62", "q63"):
        assert verdict[qid] == "correct", (qid, verdict[qid])
    assert verdict["q27"] == "close" and verdict["q65"] == "close"
    assert verdict["q25"] == "partial" and verdict["q61"] == "partial"
    assert verdict["q01"] == "wrong" and verdict["q64"] == "wrong" and verdict["q68"] == "wrong"
    assert verdict["q11"] == "no_answer" and "q06" not in verdict
    assert summary["scored"] == 20 and summary["correct"] == 12 and summary["close"] == 2
    assert summary["partial"] == 2 and summary["wrong"] == 3 and summary["no_answer"] == 1
    assert summary["confidently_wrong"] == 3 and summary["tool_calls"] == 40 and summary["elapsed_s"] == 40.0


def test_score_py_main_only_leaves_out_the_accepted_readings():
    s = scorer()
    gold = s.load_gold(GOLD_PATH)
    _, rows = s.score_run(synthetic_run(), gold, main_only=True)
    verdict = {r["id"]: r["verdict"] for r in rows}
    assert verdict["q15"] != "correct" and verdict["q17"] != "correct"  # right only through an accepted reading
    assert verdict["q26"] == "no_answer"  # declining is accepted, not the gold value 0
    assert verdict["q10"] == "correct" and verdict["q62"] == "correct"  # the gold value itself still counts


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok", name)
            except Skip as e:
                print("skip", name, "-", e)
