#!/usr/bin/env python3
"""A minimal client for the MCP server GraphDB runs on ERA's endpoints, for the baseline evaluation.

It opens a session (Streamable HTTP, protocol 2025-06-18, session id header), lists the tools, and calls a tool
with arguments. Every tool call is logged as one JSON line: question id, tool, arguments, ok, result size in
characters, elapsed seconds. The handshake (initialize, notifications/initialized) is not logged as a tool call.

Usage:
  python3 native_client.py tools                                   # list the tools and their input schemas
  python3 native_client.py call TOOL '{"arg": "value"}' --qid q01  # call a tool, print its result
  python3 native_client.py build-run --answers A.jsonl --log CALLS.jsonl --meta META.json --out RUN.json
      # assemble the run file: the questions (scripts/tests/ask-questions.json, ids q01... in file order), the
      # model's answers (one JSON line each: id, answer, value, confident[, list_sample]) and the logged calls
Options:
  --endpoint URL     MCP endpoint (default: PROD, https://graph.data.era.europa.eu/mcp)
  --log FILE         append one JSON line per tool call (default: no log)
  --session FILE     keep the session id in FILE and reuse it across calls (re-initialised if refused)
  --show N           print at most N characters of a result: its head and tail, with the full size (default 30000)
  --deadline S       give up on a call whose answer is not complete after S seconds (default 100)
Results are printed with every mailto: and tel: value redacted; the log holds sizes, never result text.
Needs: python3 (standard library only), network access; anonymous reads only.
"""
import argparse, json, pathlib, re, sys, time, urllib.error, urllib.request

ENDPOINT = "https://graph.data.era.europa.eu/mcp"
PROTOCOL = "2025-06-18"
UA = "era-mcp-eval/1.0"
CONTACT = re.compile(r"\b(mailto):[^\s>\"'<]*|\b(tel):[^>\"'<\n\t]*", re.I)  # contact values in OCR-KG


def redact(text):
    """Contact addresses never leave this client: not printed, not logged."""
    return CONTACT.sub(lambda m: f"{(m.group(1) or m.group(2)).lower()}:(redacted)", text)


class Session:
    def __init__(self, url=ENDPOINT, sid=None, deadline=100):
        self.url, self.sid, self.n, self.deadline = url, sid, 0, deadline

    def _post(self, body):
        """POST one JSON-RPC message. The whole answer must arrive within the deadline (seconds): an SSE stream
        that keeps the connection alive without answering is cut, so no call runs on unnoticed."""
        headers = {"User-Agent": UA, "Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": PROTOCOL}
        if self.sid:
            headers["Mcp-Session-Id"] = self.sid
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers=headers)
        end = time.time() + self.deadline
        with urllib.request.urlopen(req, timeout=min(self.deadline, 30)) as r:  # each read waits 30 s at most
            self.sid = self.sid or r.headers.get("Mcp-Session-Id")
            chunks = []
            while True:
                left = end - time.time()
                if left <= 0:
                    raise TimeoutError(f"no complete answer within {self.deadline} s")
                chunk = r.read1(65536)
                if not chunk:
                    break
                chunks.append(chunk)
            return b"".join(chunks).decode("utf-8")

    def rpc(self, method, params=None, notify=False):
        body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            self.n += 1
            body["id"] = self.n
        raw = self._post(body)
        if notify:
            return None
        data = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]  # SSE or plain JSON
        msg = json.loads(data[-1] if data else raw)
        if "error" in msg:
            raise RuntimeError(f"JSON-RPC error: {msg['error']}")
        return msg.get("result")

    def open(self):
        self.sid = None
        self.rpc("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                "clientInfo": {"name": UA, "version": "1.0"}})
        self.rpc("notifications/initialized", notify=True)
        return self

    def tools(self):
        return self.rpc("tools/list")["tools"]

    def call(self, name, arguments):
        """Call a tool; return (ok, text, elapsed seconds). ok is False on isError, HTTP or transport errors."""
        t = time.time()
        try:
            res = self.rpc("tools/call", {"name": name, "arguments": arguments})
            text = "".join(c.get("text", "") for c in res.get("content", []) if isinstance(c, dict))
            ok = not res.get("isError")
        except (urllib.error.URLError, TimeoutError, RuntimeError, ValueError, OSError) as e:
            text, ok = f"{type(e).__name__}: {e}", False
        try:  # most tools return a JSON-encoded string (TSV or Turtle inside)
            if text.startswith('"'):
                text = json.loads(text)
        except ValueError:
            pass
        return ok, text, round(time.time() - t, 2)


def connect(url, session_file, deadline=100):
    """Reuse a stored session id when it still works; open a new session otherwise."""
    if session_file and session_file.exists():
        s = Session(url, session_file.read_text().strip(), deadline=15)  # a session still busy is not reused
        try:
            s.rpc("tools/list")
            s.deadline = deadline
            return s
        except (urllib.error.URLError, RuntimeError, ValueError, OSError):
            pass
    s = Session(url, deadline=deadline).open()
    if session_file:
        session_file.write_text(s.sid or "")
    return s


def show(text, limit):
    if len(text) <= limit:
        return text
    half = limit // 2
    return (f"{text[:half]}\n... [{len(text)} characters, {text.count(chr(10))} lines in all; middle not shown] ...\n"
            f"{text[-half:]}")


QUESTIONS = pathlib.Path(__file__).resolve().parents[3] / "scripts" / "tests" / "ask-questions.json"


def build_run(answers_file, log_file, meta_file, out_file, questions_file=QUESTIONS):
    """Join questions, answers and logged tool calls into the run file. Calls logged under a question id that is
    not a question (e.g. "diagnostic") go to run.diagnostic_calls. elapsed_s of a question = the sum of its calls."""
    questions = json.loads(pathlib.Path(questions_file).read_text())
    ids = [f"q{i:02d}" for i in range(1, len(questions) + 1)]
    answers = {a["id"]: a for a in map(json.loads, pathlib.Path(answers_file).read_text().splitlines())}
    calls = [json.loads(l) for l in pathlib.Path(log_file).read_text().splitlines() if l.strip()]
    run = json.loads(pathlib.Path(meta_file).read_text())
    run["diagnostic_calls"] = [{k: c[k] for k in ("tool", "arguments", "ok", "result_chars", "elapsed_s")}
                               for c in calls if c.get("qid") not in ids]
    out = []
    for qid, q in zip(ids, questions):
        a = answers.get(qid, {})
        mine = [{k: c[k] for k in ("tool", "arguments", "ok", "result_chars", "elapsed_s")}
                for c in calls if c.get("qid") == qid]
        entry = {"id": qid, "question": q["q"], "answer": a.get("answer"), "value": a.get("value"),
                 "confident": a.get("confident"), "tool_calls": mine,
                 "elapsed_s": round(sum(c["elapsed_s"] for c in mine), 2)}
        if "list_sample" in a:
            entry["list_sample"] = a["list_sample"]
        out.append(entry)
    text = redact(json.dumps({"run": run, "answers": out}, ensure_ascii=False, indent=1)) + "\n"
    pathlib.Path(out_file).write_text(text)
    return run, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["tools", "call", "build-run"])
    ap.add_argument("--answers", type=pathlib.Path)
    ap.add_argument("--meta", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path)
    ap.add_argument("tool", nargs="?")
    ap.add_argument("arguments", nargs="?", default="{}")
    ap.add_argument("--qid", default=None)
    ap.add_argument("--endpoint", default=ENDPOINT)
    ap.add_argument("--log", type=pathlib.Path)
    ap.add_argument("--session", type=pathlib.Path)
    ap.add_argument("--show", type=int, default=30000)
    ap.add_argument("--deadline", type=int, default=100)
    a = ap.parse_args()
    if a.command == "build-run":
        run, out = build_run(a.answers, a.log, a.meta, a.out)
        calls = sum(len(e["tool_calls"]) for e in out)
        print(f"{len(out)} questions, {sum(e['value'] is not None for e in out)} with a value, "
              f"{sum(bool(e['confident']) for e in out)} confident, {calls} tool calls, "
              f"{round(sum(e['elapsed_s'] for e in out), 1)} s in tool calls -> {a.out}")
        return
    s = connect(a.endpoint, a.session, a.deadline)
    if a.command == "tools":
        print(redact(json.dumps(s.tools(), ensure_ascii=False, indent=1)))
        return
    args = json.loads(a.arguments)
    ok, text, secs = s.call(a.tool, args)
    if a.log:
        with a.log.open("a") as f:
            f.write(json.dumps({"qid": a.qid, "tool": a.tool, "arguments": args, "ok": ok,
                                "result_chars": len(text), "elapsed_s": secs}, ensure_ascii=False) + "\n")
    print(f"# ok={ok} chars={len(text)} lines={text.count(chr(10))} elapsed_s={secs}")
    print(show(redact(text), a.show))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
