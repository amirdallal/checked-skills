"""skill-scout: turn a shell command into command templates, used by extract.py. Standard library only."""
import re

CLI2 = {"git", "gh", "npm", "pnpm", "yarn", "npx", "docker", "kubectl", "terraform", "cargo", "go", "make", "uv",
        "pip", "poetry", "aws", "gcloud", "az", "vercel", "supabase", "fly", "heroku"}
DEEP = {"gh", "supabase", "kubectl", "aws", "gcloud", "az"}
COMMON_LIBS = {"os", "sys", "re", "json", "fs", "path", "pathlib", "datetime", "child_process", "subprocess",
               "readline", "glob", "shutil", "collections", "itertools", "typing"}
INLINE = re.compile(r"\b(python3?|py|node)\b[^\n|;&]*?(?:\s-\s*<<|\s<<|\s-e\b|\s-c\b|\s--eval\b)")
IMPORTS = re.compile(r"(?:^|[;'\"])\s*(?:import|from)\s+([A-Za-z_]\w*)|require\(\s*['\"]([\w:@/-]+)['\"]|"
                     r"\bfrom\s+['\"]([\w:@/-]+)['\"]", re.M)
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\b", re.S)
SCRIPT_EXT = re.compile(r"\.(?:py|mjs|js|sh|ps1|ts|rb)$")
RUNNERS = re.compile(r"^(?:python3?|py|node|bash|sh|tsx|pwsh|powershell|ruby|deno|bun)$")


def command_heads(cmd):
    """Turn a shell command into templates: 'gh pr merge', 'script:release.sh', 'inline:python:openpyxl'."""
    heads = []
    m = INLINE.search(cmd)
    if m:
        libs = []
        for g in IMPORTS.finditer(cmd):
            lib = re.split(r"[./]", (g.group(1) or g.group(2) or g.group(3)).replace("node:", ""))[0]
            if lib not in COMMON_LIBS and lib not in libs:
                libs.append(lib)
        runner = "python" if m.group(1).startswith("py") else "node"
        heads.append(f"inline:{runner}" + (":" + "+".join(libs[:2]) if libs else ""))
    body_free = HEREDOC.sub("<<HEREDOC", cmd)  # commit messages and script bodies are not commands
    for seg in re.split(r"&&|\|\||;|\||\n", body_free):
        seg = re.sub(r"^(?:\s*(?:cd\s+\S+|export\s+\S+|[A-Z_]+=\S+)\s*)+", "", seg.strip())
        words = seg.split()
        if not words:
            continue
        exe = re.sub(r"\.exe$", "", re.sub(r"^.*[\\/]", "", words[0]))
        script = next((w for w in words[1:] if SCRIPT_EXT.search(w) and not w.startswith("-")), None)
        if RUNNERS.match(exe) and script:
            heads.append("script:" + re.sub(r"^.*[\\/]", "", script))
        elif exe in CLI2:
            rest, k = [], 1
            while k < len(words):
                if re.match(r"^-[Cc]$", words[k]):
                    k += 2
                    continue
                if not re.match(r"^[a-z][a-z-]*$", words[k]):
                    break
                rest.append(words[k])
                k += 1
            depth = 2 if exe in DEEP or (rest and rest[0] in ("worktree", "remote", "stash", "run", "exec")) else 1
            heads.append(" ".join([exe] + rest[:depth]))
    return heads
