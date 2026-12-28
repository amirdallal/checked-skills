"""The marketplace page: a static site in site/ (index.html, style.css, app.js, skills.json) built from the same cards
as the skills map (map_data.py), so the page, the map and the README can never disagree.

Every skill is in the HTML, so the page works with JavaScript off; app.js only adds search, filters and copy buttons.
The palette is the map's (skills_map.THEMES). Deterministic: no dates, no randomness, sorted input.
"""
import json
from pathlib import Path

from . import map_data as md
from .site_cards import command, e, icon, sections
from .skills_map import THEMES

OUT = "site"
ASSETS = Path(__file__).resolve().parent / "site_assets"
FAVICON = ('<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 32 '
           '32%22%3E%3Crect width=%2232%22 height=%2232%22 rx=%228%22 fill=%22%230f6e5c%22/%3E%3Cpath d=%22M9 16.5l4.5 '
           '4.5L23 11%22 fill=%22none%22 stroke=%22white%22 stroke-width=%223.2%22 stroke-linecap=%22round%22 '
           'stroke-linejoin=%22round%22/%3E%3C/svg%3E">')  # inline: no request, no 404
SOCIAL = ".github/social-preview.png"  # 1280x640, the repo's social preview: the page's Open Graph image


def urls(pack):
    repo = str(pack.config.get("repository", ""))
    owner, _, name = repo.partition("/")
    return {"repo": f"https://github.com/{repo}", "page": f"https://{owner}.github.io/{name}/",
            "raw": f"https://raw.githubusercontent.com/{repo}/main", "blob": f"https://github.com/{repo}/blob/main"}


def data(pack, skills):
    """Everything the page shows, as one dict: also written as site/skills.json."""
    from .generate import needs, plugin_of  # generate imports this module
    repo, market, u = str(pack.config.get("repository", "")), str(pack.config.get("name", "")), urls(pack)
    res, note = md.measurement(pack)
    by = {s.name: s for s in skills}
    out, cats = [], []
    for cat_title, cat_desc, groups in md.cards(pack, skills):
        cats.append({"id": by[groups[0][2][0]["name"]].meta["category"], "title": cat_title,
                     "description": cat_desc, "count": sum(len(g[2]) for g in groups)})
        for _, suite_title, cards in groups:
            for c in cards:
                m, r = by[c["name"]].meta, c["result"]
                out.append({
                    "name": c["name"], "category": m["category"], "category_title": cat_title,
                    "purpose": c["purpose"], "needs": needs(m), "never": [str(n) for n in m["never"]],
                    "plugin": plugin_of(by[c["name"]]), "suite": c["suite"], "suite_title": suite_title,
                    "master": c["master"], "version": m["version"], "label": c["label"],
                    "result": {k: r[k] for k in ("loaded", "of", "false", "not_of", "met")} if c["label"] else None,
                    "below": bool(c["label"]) and not r["met"],
                    "page": f"{u['blob']}/docs/skills/{c['name']}.md",
                    "install": f"npx skills add {repo} --skill {c['name']}",
                    "plugin_install": f"claude plugin install {plugin_of(by[c['name']])}@{market}"})
    return {"name": market, "repository": repo, "description": str(pack.config.get("description", "")),
            "measured": {"model": res["model"], "set": md.HEADLINE} if res else None,
            "legend": md.legend(pack), "note": note,
            "marketplace_add": f"claude plugin marketplace add {repo}", "categories": cats, "skills": out}


def chips(d):
    out = [f'<button type="button" class="chip" data-cat="" aria-pressed="true">All <span>{len(d["skills"])}</span>'
           "</button>"]
    out += [f'<button type="button" class="chip" data-cat="{e(c["id"])}" aria-pressed="false">{e(c["title"])} '
            f'<span>{c["count"]}</span></button>' for c in d["categories"]]
    return out


def summary(d):
    """The map's tally pills, then the below-bar skills by name, linked: findable with JavaScript off too."""
    n, below = len(d["skills"]), [s for s in d["skills"] if s["below"]]
    met = sum(1 for s in d["skills"] if s["label"] and not s["below"])
    if not d["measured"]:
        return f'<p class="summary">{n} skills. {e(d["note"])}</p>'
    pills = (f'<p class="tally"><span class="badge good">{icon("good")}<span>{met} met their bar</span></span>'
             + (f'<span class="badge warn">{icon("warn")}<span>{len(below)} below their bar</span></span>'
                if below else "") + "</p>")
    none = n - met - len(below)
    text = (f"All {n} skills met their bar on the held-out trigger prompts." if met == n else
            f"Of {n} skills, {met} met their bar on the held-out trigger prompts.")
    if none:
        text += f" {none} {'has' if none == 1 else 'have'} no result."
    if below:
        names = [f'<a href="#skill-{e(s["name"])}">{e(s["name"])}</a>' for s in below]
        text += " Below it: " + (names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]) + "."
    return pills + f'<p class="summary">{text}</p>'


def index(pack, d):
    u, name, n = urls(pack), e(d["name"]), len(d["skills"])
    below = sum(s["below"] for s in d["skills"])
    title = f"{d['name']}: {n} agent skills, each checked"
    head = [
        "<!doctype html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">', f"<title>{e(title)}</title>",
        f'<meta name="description" content="{e(d["description"])}">', '<meta name="color-scheme" content="light dark">',
        f'<link rel="canonical" href="{e(u["page"])}">', '<link rel="stylesheet" href="style.css">', FAVICON,
        '<meta property="og:type" content="website">', f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(d["description"])}">',
        f'<meta property="og:url" content="{e(u["page"])}">',
        f'<meta property="og:image" content="{e(u["raw"])}/{SOCIAL}">',
        '<meta property="og:image:width" content="1280">', '<meta property="og:image:height" content="640">',
        '<meta name="twitter:card" content="summary_large_image">', '<script src="app.js" defer></script>', "</head>"]
    body = [
        '<body>', '<a class="skip" href="#skills-h">Skip to the skills</a>',
        '<header class="top"><div class="wrap">',
        f'<p class="eyebrow"><span class="mark" aria-hidden="true">{icon("good")}</span>Open source · '
        f'{e(pack.config.get("license", ""))}</p>',
        f'<h1>{name}</h1>', f'<p class="lede">{e(d["description"])}</p>', summary(d),
        f'<p class="legend">{e(d["legend"])}</p>',
        f'<p class="links"><a href="{e(u["repo"])}">Source on GitHub</a><a href="{e(u["blob"])}/CATALOG.md">Catalog</a>'
        f'<a href="{e(u["repo"])}#does-each-skill-load-when-it-should-measured">How it is measured</a></p>',
        "</div></header>", '<main><div class="wrap">',
        '<section class="install" aria-labelledby="install-h"><h2 id="install-h">Install</h2>',
        '<p>One skill, with the <code>skills</code> installer: every card below has its command. Or add the pack as a '
        'Claude Code plugin marketplace with the command below, then install a plugin by the name on its card: '
        f'<code>claude plugin install &lt;plugin&gt;@{name}</code>.</p>',
        f'<div class="cmd">{command(d["marketplace_add"])}<button type="button" class="copy" hidden '
        f'data-copy="{e(d["marketplace_add"])}" aria-label="Copy the marketplace command">Copy</button></div>',
        "</section>",
        '<section class="skills" aria-labelledby="skills-h">', '<h2 id="skills-h" tabindex="-1">The skills</h2>',
        '<div class="controls" data-controls hidden>',
        '<div class="search"><label for="q">Search the skills</label>',
        '<input id="q" type="search" autocomplete="off" spellcheck="false" placeholder="Name, task or input"></div>',
        '<div class="chips" role="group" aria-label="Category">', *chips(d), "</div>",
        f'<button type="button" class="chip warn-chip" data-below aria-pressed="false">{icon("warn")}Below its bar '
        f'<span>{below}</span></button>', "</div>",
        f'<p class="count" id="count" role="status">Showing all {n} skills.</p>', *sections(d),
        '<div class="empty" hidden><p>No skill matches.</p><button type="button" class="chip" data-clear>'
        "Clear the filters</button></div>",
        "</section>", '<p class="sr-only" id="copy-status" role="status"></p>', "</div></main>",
        f'<footer class="foot"><div class="wrap"><p>Generated from each skill.json and the saved trigger results by '
        f'<code>python tools/build_catalog.py</code>, the same data as the README\'s skills map. '
        f'<a href="{e(u["repo"])}">Source</a></p></div></footer>',
        "</body>", "</html>"]
    return "\n".join(head + body) + "\n"


def css():
    """The map's palette as CSS variables, then the hand-written stylesheet."""
    def block(th):
        return "".join(f"  --{k.replace('_', '-')}: {v};\n" for k, v in sorted(th.items()))
    return (f"/* Generated by python tools/build_catalog.py: the skills map's palette, then {ASSETS.name}/style.css. */\n"
            f":root {{\n{block(THEMES['light'])}}}\n@media (prefers-color-scheme: dark) {{\n  :root {{\n"
            + block(THEMES["dark"]).replace("  --", "    --") + "  }\n}\n"
            + (ASSETS / "style.css").read_text(encoding="utf-8").replace("\r\n", "\n"))


def files(pack, skills):
    """{relative path: text} for everything in site/."""
    d = data(pack, skills)
    return {f"{OUT}/index.html": index(pack, d), f"{OUT}/style.css": css(),
            f"{OUT}/app.js": (ASSETS / "app.js").read_text(encoding="utf-8").replace("\r\n", "\n"),
            f"{OUT}/skills.json": skills_json(d)}


def skills_json(d):
    """One skill per line, so a diff shows which skill changed and the file stays short."""
    head = json.dumps({k: v for k, v in d.items() if k != "skills"}, ensure_ascii=False)[:-1]
    rows = ",\n".join("  " + json.dumps(s, ensure_ascii=False) for s in d["skills"])
    return f'{head}, "skills": [\n{rows}\n]}}\n'
