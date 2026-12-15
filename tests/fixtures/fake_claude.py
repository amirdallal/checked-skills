"""A stand-in for the Claude Code CLI, for the trigger-eval tests. No model is called.

It prints a stream-json run: the init event listing the skills found in ./.claude/skills/, then one tool call chosen
from the prompt, which it reads on stdin. A prompt containing 'load:<name>' calls Skill(<name>); 'tool:<name>' calls
that tool; 'plan:' calls TodoWrite first; 'look:' calls Glob first; 'fail:' ends in an error; 'hang:' prints nothing
more; 'mcp:' lists an MCP tool in the init event; 'hide:' leaves a skill out of it; 'cost:<n>' makes each call report
n input tokens. Anything else answers in text.
"""
import json, re, sys, time
from pathlib import Path

args = sys.argv[1:]
if args == ["--version"]:
    print("9.9.9 (fake)")
    sys.exit(0)
prompt = sys.stdin.read()  # the runner sends the prompt on stdin
skills = sorted(p.name for p in (Path.cwd() / ".claude" / "skills").iterdir())
if "hide:" in prompt:
    skills = skills[1:]


def emit(event):
    print(json.dumps(event), flush=True)


cost = re.search(r"cost:(\d+)", prompt)  # 'cost:<n>' makes each call report n input tokens


def call(name, **inp):
    usage = {"input_tokens": int(cost.group(1)) if cost else 1, "output_tokens": 2}
    emit({"type": "assistant", "message": {"id": f"m-{name}", "usage": usage,
                                           "content": [{"type": "tool_use", "name": name, "input": inp}]}})


tools = ["Bash", "Glob", "Skill"] + (["mcp__acme__lookup"] if "mcp:" in prompt else [])
emit({"type": "system", "subtype": "init", "model": "fake-model-1", "skills": skills, "tools": tools,
      "claude_code_version": "9.9.9"})
if "hang:" in prompt:
    time.sleep(60)
if "plan:" in prompt:
    call("TodoWrite", todos=[])
if "look:" in prompt:
    call("Glob", pattern="*")
m = re.search(r"load:([\w-]+)", prompt)
t = re.search(r"tool:(\w+)", prompt)
if m:
    call("Skill", skill=m.group(1))
elif t:
    call(t.group(1))
elif "fail:" in prompt:
    emit({"type": "result", "subtype": "error_during_execution", "is_error": True})
else:
    emit({"type": "assistant", "message": {"id": "m-text", "content": [{"type": "text", "text": "Sure."}]}})
    emit({"type": "result", "subtype": "success", "is_error": False})
