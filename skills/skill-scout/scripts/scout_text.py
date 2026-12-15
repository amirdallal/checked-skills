"""skill-scout: text helpers and installed-skill lookup, used by digest.py. Standard library only."""
import os
import re
from pathlib import Path

STOP = set(("the a an and or of to in on for with from by is are be it this that as at your you our we i me my will "
            "can should must not no do does done all any each one two its into than then them they their there here "
            "when what which who how why if else only also just so but per via use using run new session sessions "
            "claude code task file files work working make sure need want please now get see still keep start "
            "started model below above line first last next whole let lets have has had been would could like look "
            "looks some more most other same these those skill skills when user users").split())


def norm(s):
    s = (s or "").lower()
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"\b[a-z]?-?\d+[a-z]?\b", " ", s)
    s = re.sub(r"[^a-z\s/_-]", " ", s)
    return re.sub(r"[/_-]+", " ", s)


def words_of(s):
    return {w for w in norm(s).split() if len(w) > 2 and w not in STOP}


def load_notes(dirs):
    notes = []
    for d in dirs:
        for f in sorted(Path(d).glob("*.md")) if Path(d).is_dir() else []:
            head = f.read_text(encoding="utf-8", errors="replace")[:600]
            notes.append((f.name, f" {norm(f.stem + ' ' + head)} "))
    return notes


def notes_for(notes, words, need=2):
    return [name for name, text in notes if sum(1 for w in words if f" {w} " in text) >= need]


def skill_dirs(given):
    if given:
        return [Path(d) for d in given]
    base = Path(os.environ["CLAUDE_CONFIG_DIR"]) if os.environ.get("CLAUDE_CONFIG_DIR") else Path.home() / ".claude"
    return [base / "skills", Path(".claude") / "skills", base / "plugins"]


def installed_skills(dirs):
    """name -> description words, from every SKILL.md found (plugins are searched recursively)."""
    found = {}
    for d in dirs:
        pattern = "**/SKILL.md" if d.name == "plugins" else "*/SKILL.md"
        for p in d.glob(pattern) if d.is_dir() else []:
            text = p.read_text(encoding="utf-8", errors="replace")[:3000]
            m = re.search(r"^description:\s*(.+)$", text, re.M)
            found.setdefault(p.parent.name, words_of(m.group(1) if m else ""))
    return found


def best_skill(words, skills):
    words = set(words)
    best, score = None, 0.0
    for name, desc in skills.items():
        union = words | desc
        j = len(words & desc) / len(union) if union else 0
        if j > score:
            best, score = name, j
    return f"{best} ({score:.2f})" if best and score >= 0.08 else "-"
