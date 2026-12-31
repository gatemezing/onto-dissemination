#!/usr/bin/env python3
"""Run the 70 questions, each in a fresh and isolated Claude Code conversation, and assemble the run file.

Usage (from era-mcp/):
  python3 -I tests/eval/run_fresh.py --arm both|era-mcp|graphdb --work DIR [--ids q01,q02] [--workers 3]
  python3 -I tests/eval/run_fresh.py --arm both --work DIR --build-run tests/eval/runs/RUN.json [--notes TEXT]
      [--date YYYY-MM-DD]

Each question runs as `claude -p` (Claude Code 2.1.280 or later; CLAUDE_BIN names the binary) in its own empty
folder under DIR, with:
- only the arm's MCP servers (--strict-mcp-config): era-mcp from .venv/bin/era-mcp, GraphDB's at ERA's /mcp;
- no user or project settings, so no CLAUDE.md, memory, skills, hooks or plugins, and no built-in tool;
- a minimal environment (home, path, locale): nothing from the calling session, and no ERA_* credentials;
- the servers connected before the model's first turn; a run that started without them is not an answer;
- 100 s per tool call (the baseline's deadline) and 20 minutes per question, then the run is ended.
The protocol below is appended to Claude Code's default system prompt, so each server's own instructions still
reach the model, as in a real client. A failed run is tried once more. Every line written to disk has its
mailto: and tel: values redacted first. DIR keeps each question's stream; the run file keeps answers, the tool
calls (arguments, sizes, times) and the usage the CLI reports, never a tool's result text.
Needs: python3 (standard library), Claude Code signed in, network access.
"""
import argparse, concurrent.futures as cf, http.server, json, os, pathlib, re, shutil, subprocess, sys, threading, time
import urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ERA_MCP_DIR = HERE.parent.parent  # era-mcp/
QUESTIONS = ERA_MCP_DIR.parent / "scripts" / "tests" / "ask-questions.json"
ERA_MCP = os.environ.get("ERA_MCP_COMMAND") or str(ERA_MCP_DIR / ".venv" / "bin" / "era-mcp")
CLAUDE = os.environ.get("CLAUDE_BIN") or "claude"
GRAPHDB_MCP = "https://graph.data.era.europa.eu/mcp"


def servers(era_command: str, graphdb_url: str = GRAPHDB_MCP) -> dict:
    return {"era": {"type": "stdio", "command": era_command, "args": [], "env": {"ERA_ENV": "prod"}},
            "graphdb": {"type": "http", "url": graphdb_url}}


class DeadlineProxy:
    """A local proxy in front of GraphDB's MCP server that ends a call with no complete answer within the deadline.

    Claude Code's MCP_TOOL_TIMEOUT did not end such calls (one answered after 17 minutes), so a run stalled until
    its 20-minute limit. The 29 December baseline's client gave up after 100 s and told the model; this does the
    same: a JSON-RPC request without a complete answer in time gets a JSON-RPC error, and the model goes on.
    GET (a server-initiated stream) is answered 405, which the transport allows.
    """
    HEADERS = ("Content-Type", "Accept", "Mcp-Session-Id", "MCP-Protocol-Version", "Last-Event-ID")

    def __init__(self, upstream: str = GRAPHDB_MCP, deadline: float = 100):
        proxy = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _forward(self, method, body, deadline):
                headers = {h: self.headers[h] for h in proxy.HEADERS if self.headers.get(h)}
                headers["User-Agent"] = "era-mcp-eval/1.0"
                req = urllib.request.Request(upstream, data=body, headers=headers, method=method)
                end = time.time() + deadline
                try:
                    with urllib.request.urlopen(req, timeout=min(deadline, 30)) as r:
                        chunks = []
                        while True:
                            if time.time() > end:
                                return None
                            chunk = r.read1(65536)
                            if not chunk:
                                break
                            chunks.append(chunk)
                        return r.status, dict(r.headers), b"".join(chunks)
                except urllib.error.HTTPError as e:
                    return e.code, dict(e.headers), e.read()
                except (TimeoutError, OSError):
                    return None

            def _send(self, status, headers, body):
                self.send_response(status)
                for h in ("Content-Type", "Mcp-Session-Id"):
                    if headers.get(h):
                        self.send_header(h, headers[h])
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                got = self._forward("POST", body, proxy.deadline)
                if got:
                    return self._send(*got)
                try:
                    rid = json.loads(body).get("id")
                except (ValueError, AttributeError):
                    rid = None
                proxy.cut += 1
                if rid is None:  # a notification or a batch: nothing to answer
                    return self._send(202, {}, b"")
                err = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32001, "message":
                       f"no complete answer from GraphDB's MCP server within {proxy.deadline:.0f} s"}}
                self._send(200, {"Content-Type": "application/json"}, json.dumps(err).encode())

            def do_DELETE(self):
                got = self._forward("DELETE", None, 10)
                self._send(*(got or (200, {}, b"")))

            def do_GET(self):
                self._send(405, {}, b"")

        self.deadline, self.cut = deadline, 0
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/mcp"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


ARMS = {"both": ["era", "graphdb"], "era-mcp": ["era"], "graphdb": ["graphdb"]}
BUILTINS = ("Bash Read Write Edit MultiEdit Glob Grep LS WebFetch WebSearch Task Agent NotebookEdit NotebookRead "
            "TodoWrite BashOutput KillShell KillBash SlashCommand ExitPlanMode Skill")
KEEP_ENV = ("HOME", "PATH", "USER", "LOGNAME", "SHELL", "LANG", "TMPDIR", "TERM")
MAX_CALLS = 12
RUN_TIMEOUT_S = 1200

PROTOCOL = f"""You are answering one question from a user about European railway data published by the European \
Union Agency for Railways (ERA). Look the data up only with the tools you have. General knowledge may help you \
read the question, but every figure or name in your answer must come from the tools. Make at most {MAX_CALLS} tool \
calls. Then answer as you would to the user, in the language of the question, with any caveat the user needs. If \
the data cannot answer the question, say so rather than guess.

End your answer with one last line that holds only a JSON object: {{"value": V, "confident": C}}
Recording rules:
- V is the answer itself: a number, a name, a list of names, or an object when the question asks for several \
figures. Declines and answers that give no figure have V null and C false.
- C is false whenever the answer states a limitation, an estimate or an alternative reading; otherwise true.
- A list longer than 50 items has its count as V, and add "list_sample" with the first 20 names in result order.
- Give organisation and legal-act names as registered, or as their short citation."""

CONTACT = re.compile(r"\b(mailto):[^\s>\"'<\\]*|\b(tel):[^>\"'<\n\t\\]*", re.I)


def redact(text: str) -> str:
    return CONTACT.sub(lambda m: f"{(m.group(1) or m.group(2)).lower()}:(redacted)", text)


def questions() -> dict:
    qs = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    return {f"q{i + 1:02d}": q["q"] for i, q in enumerate(qs)}


def final_json(text: str):
    """The last line that is a JSON object with a value: the recorded answer, and the text above it."""
    lines = [l.strip() for l in text.strip().splitlines()]
    for i in range(len(lines) - 1, -1, -1):
        l = lines[i].strip("`").strip()
        if l.startswith("{") and l.endswith("}"):
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if isinstance(d, dict) and "value" in d:
                return d, "\n".join(lines[:i]).strip()
    return None, text.strip()


def run_one(root: pathlib.Path, arm: str, qid: str, question: str, model: str, cfg: pathlib.Path) -> dict:
    d = root / arm / qid
    work = d / "cwd"
    if (d / "answer.json").exists():
        return json.loads((d / "answer.json").read_text(encoding="utf-8"))
    work.mkdir(parents=True, exist_ok=True)
    assert not any(work.iterdir()), f"{work} is not empty"
    cmd = [CLAUDE, "-p", question, "--model", model, "--setting-sources", "project", "--strict-mcp-config",
           "--mcp-config", str(cfg), "--append-system-prompt", PROTOCOL, "--tools", "",
           "--allowedTools", " ".join(f"mcp__{s}" for s in ARMS[arm]),
           "--disallowedTools", BUILTINS, "--no-session-persistence", "--output-format", "stream-json", "--verbose"]
    env = {k: v for k, v in os.environ.items() if k in KEEP_ENV or k.startswith("LC_")}
    env.update(MCP_TOOL_TIMEOUT="100000", MCP_CONNECTION_NONBLOCKING="false", MCP_TIMEOUT="60000")
    t0 = time.time()
    calls, pending, result, log, connected_at_start = [], {}, None, [], None
    p = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding="utf-8")
    watchdog = threading.Timer(RUN_TIMEOUT_S, p.kill)  # ends a silent run too: a stalled stream sends no line
    watchdog.start()
    try:
        for line in p.stdout:
            now = time.time()
            line = redact(line)
            log.append(line)
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("type") == "system" and m.get("subtype") == "init" and connected_at_start is None:
                connected_at_start = {x.get("name"): x.get("status") for x in m.get("mcp_servers", [])}
            if m.get("type") == "assistant":
                for c in m.get("message", {}).get("content", []):
                    if c.get("type") == "tool_use":
                        rec = {"tool": c["name"].removeprefix("mcp__"), "arguments": c.get("input", {}),
                               "ok": None, "result_chars": None, "elapsed_s": None}
                        pending[c["id"]] = (rec, now)
                        calls.append(rec)
            elif m.get("type") == "user":
                content = m.get("message", {}).get("content", [])
                for c in content if isinstance(content, list) else []:
                    if c.get("type") == "tool_result" and c.get("tool_use_id") in pending:
                        rec, started = pending.pop(c["tool_use_id"])
                        body = c.get("content")
                        text = body if isinstance(body, str) else "".join(
                            b.get("text", "") for b in (body or []) if isinstance(b, dict))
                        rec.update(ok=not c.get("is_error", False), result_chars=len(text),
                                   elapsed_s=round(now - started, 2))
            elif m.get("type") == "result":
                result = m
        p.wait(timeout=30)
    finally:
        watchdog.cancel()
        if p.poll() is None:
            p.kill()
    err = redact(p.stderr.read() if p.stderr else "")
    (d / "stream.jsonl").write_text("".join(log), encoding="utf-8")
    if err:
        (d / "stderr.txt").write_text(err, encoding="utf-8")
    rec, answer = final_json(redact((result or {}).get("result") or ""))
    out = {"id": qid, "question": question, "answer": answer,
           "value": rec.get("value") if rec else None, "confident": bool(rec.get("confident")) if rec else False,
           "tool_calls": [{**c, "arguments": json.loads(redact(json.dumps(c["arguments"], ensure_ascii=False)))}
                          for c in calls]}
    if rec and rec.get("list_sample"):
        out["list_sample"] = rec["list_sample"]
    out["elapsed_s"] = round(sum(c["elapsed_s"] or 0 for c in calls), 2)  # tool time, as in the baseline
    out["recorded"] = rec is not None
    out["over_call_limit"] = len(calls) > MAX_CALLS
    out["servers_at_start"] = connected_at_start
    if result:
        out["usage"] = {k: result.get(k) for k in ("num_turns", "duration_ms", "duration_api_ms", "total_cost_usd",
                                                   "is_error", "subtype")}
        out["usage"]["tokens"] = result.get("usage")
        out["usage"]["models"] = result.get("modelUsage")
    else:
        out["usage"] = {"error": "no result message", "elapsed_s": round(time.time() - t0, 1)}
    ready = bool(connected_at_start) and set(connected_at_start) == set(ARMS[arm]) and all(
        v == "connected" for v in connected_at_start.values())
    name = "answer.json" if result and not result.get("is_error") and ready else "failed.json"
    (d / name).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def build_run(root: pathlib.Path, arm: str, model: str, out: pathlib.Path, notes: str, date: str):
    answers, failed = [], 0
    for qid in questions():
        f = root / arm / qid / "answer.json"
        if f.exists():
            a = json.loads(f.read_text(encoding="utf-8"))
            a.setdefault("elapsed_s", round(sum(c.get("elapsed_s") or 0 for c in a["tool_calls"]), 2))
            answers.append(a)
        failed += len(list((root / arm).glob(f"{qid}.failed-*")))
    usage = [a.get("usage") or {} for a in answers]
    tokens = {k: sum((u.get("tokens") or {}).get(k, 0) for u in usage)
              for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")}
    version = subprocess.run([CLAUDE, "--version"], capture_output=True, text=True).stdout.strip()
    rel = {s: {**v, "command": "era-mcp/.venv/bin/era-mcp"} if s == "era" else v
           for s, v in servers(ERA_MCP).items() if s in ARMS[arm]}  # never a local path in the run file
    unanswered = [q for q in questions() if not (root / arm / q / "answer.json").exists()]
    run = {"id": f"{date}-{arm}-fresh", "date": date, "model": model,
           "client": version, "arm": arm, "servers": rel, "max_tool_calls_per_question": MAX_CALLS,
           "protocol": PROTOCOL, "answered": len(answers), "unanswered": unanswered, "failed_attempts_rerun": failed,
           "total_cost_usd": round(sum(u.get("total_cost_usd") or 0 for u in usage), 2),
           "model_time_s": round(sum(u.get("duration_ms") or 0 for u in usage) / 1000, 1), "tokens": tokens,
           "notes": notes}
    out.write_text(json.dumps({"run": run, "answers": answers}, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(f"{out}: {len(answers)} answers, {failed} failed attempts rerun, ${run['total_cost_usd']:.2f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arm", required=True, choices=ARMS)
    ap.add_argument("--work", required=True, type=pathlib.Path, help="folder for the per-question runs")
    ap.add_argument("--ids", help="comma-separated question ids (default: all 70)")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--build-run", type=pathlib.Path, help="assemble the run file from the finished answers")
    ap.add_argument("--notes", default="")
    ap.add_argument("--call-deadline", type=float, help="end a GraphDB call after this many seconds (local proxy)")
    ap.add_argument("--date", default=time.strftime("%Y-%m-%d"), help="the day the run was made (default: today)")
    a = ap.parse_args()
    root = a.work.resolve()
    if a.build_run:
        return build_run(root, a.arm, a.model, a.build_run, a.notes, a.date)
    qs = questions()
    ids = a.ids.split(",") if a.ids else list(qs)
    cfg = root / a.arm / "mcp.json"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    proxy = DeadlineProxy(deadline=a.call_deadline) if a.call_deadline and "graphdb" in ARMS[a.arm] else None
    url = proxy.url if proxy else GRAPHDB_MCP
    cfg.write_text(json.dumps({"mcpServers": {s: v for s, v in servers(ERA_MCP, url).items() if s in ARMS[a.arm]}}))

    def once_more(q):
        r = run_one(root, a.arm, q, qs[q], a.model, cfg)
        if not (root / a.arm / q / "answer.json").exists():
            shutil.move(str(root / a.arm / q), str(root / a.arm / f"{q}.failed-{int(time.time())}"))
            r = run_one(root, a.arm, q, qs[q], a.model, cfg)
        return r

    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(once_more, q): q for q in ids}
        for f in cf.as_completed(futs):
            q = futs[f]
            try:
                r = f.result()
                u = r.get("usage") or {}
                print(f"{a.arm} {q}: value={json.dumps(r['value'], ensure_ascii=False)[:80]} "
                      f"confident={r['confident']} calls={len(r['tool_calls'])} "
                      f"${u.get('total_cost_usd') or 0:.2f} {((u.get('duration_ms') or 0) / 1000):.0f}s", flush=True)
            except Exception as e:  # one question's failure never stops the others
                print(f"{a.arm} {q}: FAILED {type(e).__name__}: {e}", flush=True)
    if proxy:
        print(f"calls ended by the {a.call_deadline:.0f} s deadline: {proxy.cut}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
