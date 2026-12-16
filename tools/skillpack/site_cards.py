"""The skills page's cards and sections (site.py builds the rest of the page).

A suite reads as one group, as on the skills map: its master and members sit in one labelled, tinted frame inside
their category, master first and full width. The frame comes from each skill's `suite` field, never from a name.
"""
import re
from xml.sax.saxutils import escape

from . import map_data as md
from .triggers import RECALL_MIN


def e(text):
    return escape(str(text), {'"': "&quot;"})


def inline(text):
    """Escaped text with `code` spans, the one bit of Markdown the skills' sentences use."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", e(text))


def command(text):
    """A shell command whose lines break only between words (never inside --skill); selecting it copies it as is."""
    return "<code>" + " ".join(f"<span>{e(w)}</span>" for w in text.split(" ")) + "</code>"


def icon(kind):
    """The map's badge icons, as inline SVG: a check (met), an exclamation mark (below), a dash (no result)."""
    mark = {"good": '<path d="M5 8.2 7.1 10.3 11 5.8" fill="none" stroke="currentColor" stroke-width="1.9" '
                    'stroke-linecap="round" stroke-linejoin="round"/>',
            "warn": '<path d="M8 4.6v4.2" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>'
                    '<circle cx="8" cy="11.2" r="1" fill="currentColor"/>',
            "none": '<path d="M5.2 8h5.6" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>'}[kind]
    return (f'<svg class="ic" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">'
            f'<circle cx="8" cy="8" r="6.6" fill="none" stroke="currentColor" stroke-width="1.3"/>{mark}</svg>')


def badge(s):
    kind = "none" if not s["label"] else "warn" if s["below"] else "good"
    return f'<span class="badge {kind}">{icon(kind)}<span>{e(s["label"] or "no v3 result")}</span></span>'


def why_below(r):
    """Which side of the bar a below-bar result missed, in the map's own numbers."""
    parts = []
    if r["of"] and r["loaded"] / r["of"] < RECALL_MIN:
        parts.append(f"loaded for {r['loaded']} of the {r['of']} held-out prompts that should load it, under the "
                     f"{round(RECALL_MIN * 100)}% bar")
    if r["false"]:
        parts.append(f"loaded for {r['false']} of the {r['not_of']} that should not, where the bar allows none")
    text = "; ".join(parts) or "below its bar on the held-out prompts"
    return text[0].upper() + text[1:] + "."


def card(s):
    r = s["result"]
    below = f'<p class="below-note">{e(why_below(r))}</p>' if s["below"] else ""
    # The frame names the suite and says every member works alone; only the master's own role is left to say.
    role = '<p class="suite">Suite master · runs the members it finds installed</p>' if s["suite"] and s["master"] else ""
    never = "".join(f"<li>{inline(n)}</li>" for n in s["never"])
    cls = "card" + (" is-master" if s["suite"] and s["master"] else "") + (" is-below" if s["below"] else "")
    open_li = (f'<li class="{cls}" id="skill-{e(s["name"])}" '
               f'data-cat="{e(s["category"])}" data-below="{"1" if s["below"] else "0"}">')
    return open_li + "\n" + "".join([  # a card is two lines, so the file stays short
        f'<div class="card-head"><h4 class="name"><a href="{e(s["page"])}">{e(s["name"])}</a></h4>{badge(s)}</div>',
        role, f'<p class="purpose">{inline(s["purpose"])}</p>', below,
        f'<dl class="facts"><div><dt>Needs</dt><dd>{e(s["needs"])}</dd></div>'
        f'<div><dt>Plugin</dt><dd><code>{e(s["plugin"])}</code></dd></div></dl>',
        f'<details class="never"><summary>What it never does</summary><ul>{never}</ul></details>',
        f'<div class="cmd">{command(s["install"])}<button type="button" class="copy" hidden '
        f'data-copy="{e(s["install"])}" aria-label="Copy the install command for {e(s["name"])}">Copy</button></div>',
        "</li>"])


def runs(members):
    """Consecutive skills of one suite, or of none, as (suite id, [skills]): the map's groups, read back."""
    out = []
    for s in members:
        if out and out[-1][0] == s["suite"]:
            out[-1][1].append(s)
        else:
            out.append((s["suite"], [s]))
    return out


def group(sid, members):
    """A grid of cards; a suite's grid sits in a frame named by the map's own label for it."""
    grid = ['<ul class="grid" role="list">', *(card(s) for s in members), "</ul>"]
    if not sid:
        return grid
    label = md.suite_label(members[0]["suite_title"], members)
    hid = f'suite-{e(members[0]["category"])}-{e(sid)}'  # unique even if a suite ever spans two categories
    return [f'<div class="suite-group" role="group" aria-labelledby="{hid}" data-suite="{e(sid)}">',
            f'<p class="suite-label" id="{hid}">{e(label)}</p>', *grid, "</div>"]


def sections(d):
    out = []
    for c in d["categories"]:
        cid, members = c["id"], [s for s in d["skills"] if s["category"] == c["id"]]
        out += [f'<section class="cat" data-cat="{e(cid)}" aria-labelledby="cat-{e(cid)}">',
                f'<h3 id="cat-{e(cid)}">{e(c["title"])} <span class="n" data-total="{len(members)}">{len(members)}'
                f'</span></h3>', f'<p class="cat-desc">{e(c["description"])}</p>']
        for sid, run in runs(members):
            out += group(sid, run)
        out.append("</section>")
    return out
