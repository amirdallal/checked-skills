# Report template

```markdown
# Sign-off check: <artifact, short name>

**Decision:** <one line: what signing off will do>
**Verdict:** Ready to sign | Sign after fixes | Not ready
**What would change it:** <the smallest evidence or fix that moves the verdict one step>

## Claims

| # | Claim | Load-bearing | Status | Evidence |
|---|---|---|---|---|
| C1 | ... | yes | holds | run 4411, deploy job, read 2026-12-14 |

## Findings

### Stops
- **F1** <what is wrong>. *Consequence:* <what it does to the decision>. *Evidence:* <pointer>.

### Shapes
- ...

### Asides
- ...

(Write "none found" under each heading with nothing in it. When all three are empty, list what was checked.)

## What holds up
<one or two lines>

## How this was reviewed
<round 1 or 2 of at most 2; independent subagent or the same session; what evidence was reachable and what was not>
```

The JSON form that `scripts/verdict.py` reads:

```json
{
  "artifact": "short name",
  "decision": "one line",
  "stakes": "normal",
  "independent": true,
  "round": 1,
  "reviewed_how": "who reviewed, with what access, and what was not reachable",
  "claims": [
    {"id": "C1", "text": "...", "original": "the artifact's words, if rewritten", "load_bearing": true,
     "status": "holds", "evidence": "pointer"}
  ],
  "findings": [
    {"id": "F1", "grade": "stops", "what": "...", "consequence": "...", "evidence": "pointer", "claim": "C2", "fixed": false}
  ],
  "none_found": false,
  "checked": ["what was looked at, when findings is empty"],
  "holds_up": "one or two lines",
  "verdict": "not-ready",
  "would_change": "..."
}
```

`verdict` is `ready`, `fix-first` or `not-ready` (Ready to sign, Sign after fixes, Not ready).
