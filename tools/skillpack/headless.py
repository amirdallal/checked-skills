"""Start one headless Claude Code run, feed its stream to a triggers.Judge, and stop it at the verdict.

Isolation: --setting-sources project keeps the user's own skills, settings and CLAUDE.md out; --strict-mcp-config with
an empty config keeps every MCP server out, including the account's claude.ai connectors; --permission-prompts none
denies any tool call that would need approval. Read-only calls (Glob, Grep, Read) and the Skill tool itself do run,
in a throwaway copy of the workspace project (workspace.py), before the runner stops the run.
"""
import json, os, signal, subprocess, tempfile, threading

from . import triggers

def mcp_config(folder):
    """The empty MCP config sits beside the project, not in it: a real project holds no such file."""
    return folder.parent / f"{folder.name}-empty-mcp.json"


_live = set()
_live_lock = threading.Lock()


def command(cli, model, folder):
    return cli + ["-p", "--output-format", "stream-json", "--verbose", "--model", model,
                  "--setting-sources", "project", "--no-session-persistence", "--permission-prompts", "none",
                  "--strict-mcp-config", "--mcp-config", str(mcp_config(folder))]


def prepare(folder):
    mcp_config(folder).write_text('{"mcpServers": {}}\n', encoding="utf-8")


def stop(proc):
    """Stop the CLI and everything it started."""
    if proc.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    proc.wait()


def stop_all():
    with _live_lock:
        procs = list(_live)
    for p in procs:
        stop(p)


def run(cli, folder, prompt, model, skill_names, timeout):
    """Returns (verdict, tokens, model_id). The prompt goes on stdin, so no shell ever quotes it."""
    judge = triggers.Judge(skill_names)
    err = tempfile.TemporaryFile()
    extra = {"start_new_session": True} if os.name != "nt" else {}
    proc = subprocess.Popen(command(cli, model, folder), cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=err, encoding="utf-8", errors="replace", **extra)
    with _live_lock:
        _live.add(proc)
    timed_out = threading.Event()
    timer = threading.Timer(timeout, lambda: (timed_out.set(), stop(proc)))
    timer.start()
    verdict, model_id = None, None
    try:
        proc.stdin.write(prompt)
        proc.stdin.close()
        for line in proc.stdout:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("subtype") == "init":
                model_id = event.get("model")
            verdict = judge.feed(event)
            if verdict:
                break
    except OSError as e:
        verdict = {"outcome": "error", "error": f"could not talk to the CLI: {e}"}
    finally:
        timer.cancel()
        stop(proc)
        with _live_lock:
            _live.discard(proc)
    if timed_out.is_set():
        verdict = {"outcome": "error", "error": "timed out"}
    if not verdict:
        err.seek(0)
        tail = err.read().decode("utf-8", "replace").strip().splitlines()[-1:] or ["no output"]
        verdict = {"outcome": "error", "error": f"stream ended without a verdict: {tail[0][:200]}"}
    err.close()
    return verdict, judge.tokens(), model_id
