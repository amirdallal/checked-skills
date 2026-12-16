"""The skills map drawn as SVG: one card per skill (name, purpose, held-out v3 result), a suite framed as one group,
in light and dark, wide and narrow (phone). map_data.py reads what the cards say; map_readme.py places the output.

Deterministic: the same skills and results give byte-identical output (no dates, no randomness, sorted input).
"""
from xml.sax.saxutils import escape

from . import map_data as md

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, 'Helvetica Neue', Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', monospace"
# The signature picture's palette: teal brand, green for what holds, amber for what does not. The light green and
# amber are a shade darker than the signature's, so the small result labels clear WCAG AA (4.5:1) with room to spare.
THEMES = {
    "light": dict(bg="#ffffff", line="#d5ddd9", dot="#e7ecea", ink="#14211d", muted="#55655f", brand="#0f6e5c",
                  card="#ffffff", group="#f1f7f5", suite="#0f6e5c", good="#18692f", good_bg="#e7f4eb",
                  warn="#955200", warn_bg="#fdf3e6"),
    "dark": dict(bg="#111a18", line="#2a3a35", dot="#1b2725", ink="#e6eeea", muted="#9db0a9", brand="#1f8f78",
                 card="#16211f", group="#14231f", suite="#5cc4ab", good="#63c784", good_bg="#15261b",
                 warn="#e3a04a", warn_bg="#2a2116"),
}
# Sizes in SVG units. Wide shows at about 880 px (x0.73); narrow at about 360 px on a phone (x0.5). Every label
# lands at 10 px or more on screen, body text at 12 px or more.
FORMS = {
    False: dict(W=1200, M=36, cols=2, gap=18, pad=18, name=18, text=17, lh=24, pill=14, ph=30, cat=22, desc=16,
                dlh=22, label=14, title=26),
    True: dict(W=720, M=24, cols=1, gap=14, pad=18, name=26, text=25, lh=31, pill=20, ph=44, cat=32, desc=24,
               dlh=32, label=20, title=34),
}


def t(x, y, text, size, fill, weight=400, mono=False, anchor="start", spacing=None):
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x:g}" y="{y:g}" font-family="{MONO if mono else SANS}" font-size="{size:g}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{ls}>{escape(text)}</text>')


def icon(x, y, r, ok, c, fill):
    """A check (met its bar) or an exclamation mark (below it), drawn, so no font can drop it."""
    mark = (f'<path d="M{-r * .45:g} 0 L{-r * .1:g} {r * .38:g} L{r * .5:g} {-r * .4:g}" fill="none" stroke="{c}" '
            f'stroke-width="{r * .24:g}" stroke-linecap="round" stroke-linejoin="round"/>' if ok else
            f'<path d="M0 {-r * .5:g} L0 {r * .1:g}" stroke="{c}" stroke-width="{r * .24:g}" stroke-linecap="round"/>'
            f'<circle cx="0" cy="{r * .45:g}" r="{r * .14:g}" fill="{c}"/>')
    return (f'<g transform="translate({x:g} {y:g})"><circle cx="0" cy="0" r="{r:g}" fill="{fill}" stroke="{c}" '
            f'stroke-width="{r * .16:g}"/>{mark}</g>')


def pill_width(text, f, ok=None):
    return md.text_width(text, f["pill"], mono=True) + f["pill"] * 0.1 * len(text) + f["ph"] * (1.15 if ok is None else 1.6)


def pill(x, y, text, f, fg, bg, right=False, ok=None, dashed=False):
    """A rounded label; x is its left edge, or its right edge when right=True. Returns (svg, width)."""
    sp = f["pill"] * 0.1
    w = pill_width(text, f, ok)
    x0 = x - w if right else x
    dash = f' stroke-dasharray="{f["pill"] * .35:g} {f["pill"] * .3:g}"' if dashed else ""
    out = [f'<rect x="{x0:g}" y="{y:g}" width="{w:g}" height="{f["ph"]:g}" rx="{f["ph"] / 2:g}" fill="{bg}" '
           f'stroke="{fg}" stroke-opacity="0.55" stroke-width="1.2"{dash}/>']
    tx = x0 + f["ph"] * 0.55
    if ok is not None:
        out.append(icon(x0 + f["ph"] / 2, y + f["ph"] / 2, f["ph"] * 0.3, ok, fg, bg))
        tx = x0 + f["ph"] * 1.05
    out.append(t(tx, y + f["ph"] * 0.66, text, f["pill"], fg, 700, mono=True, spacing=f"{sp:g}"))
    return "".join(out), w


def badge(c):
    """(text, met or None): the result label, or a dashed 'no v3 result' when there is none to show."""
    return (c["label"].upper(), c["result"]["met"]) if c["label"] else ("NO V3 RESULT", None)


def layout(c, f, w):
    """Where a card's parts go at width w: (badge on the name row?, purpose lines, card height)."""
    text, met = badge(c)
    inner = w - 2 * f["pad"]
    inline = md.text_width(c["name"], f["name"], mono=True) + f["pad"] + pill_width(text, f, met) <= inner
    lines = md.wrap(c["purpose"], f["text"], inner)
    row = max(f["name"] * 1.15, f["ph"])
    h = f["pad"] * 2 + row + (0 if inline else f["ph"] + f["lh"] * 0.3) + f["lh"] * 0.2 + len(lines) * f["lh"]
    return inline, lines, h


def draw_card(x, y, w, h, c, f, th):
    text, met = badge(c)
    below = met is False
    inline, lines, _ = layout(c, f, w)
    stroke, sw = (th["warn"], 2) if below else (th["line"], 1.2)
    out = [f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="14" fill="{th["card"]}" stroke="{stroke}" '
           f'stroke-width="{sw}"/>']
    if below:  # the same top bar the signature puts on its "without it" card
        out.append(f'<rect x="{x + f["pad"]:g}" y="{y:g}" width="{f["pad"] * 2.4:g}" height="5" rx="2.5" '
                   f'fill="{th["warn"]}"/>')
    px, row = x + f["pad"], max(f["name"] * 1.15, f["ph"])
    top = y + f["pad"]
    out.append(t(px, top + row / 2 + f["name"] * 0.36, c["name"], f["name"], th["ink"], 700, mono=True))
    py = top + (row - f["ph"]) / 2 if inline else top + row + f["lh"] * 0.3
    colours = (th["muted"], th["card"]) if met is None else \
        (th["good"], th["good_bg"]) if met else (th["warn"], th["warn_bg"])
    if inline:
        out.append(pill(x + w - f["pad"], py, text, f, *colours, right=True, ok=met, dashed=met is None)[0])
    else:
        out.append(pill(px, py, text, f, *colours, ok=met, dashed=met is None)[0])
    cy = top + row + (0 if inline else f["ph"] + f["lh"] * 0.3) + f["lh"] * 0.2
    for line in lines:
        cy += f["lh"]
        out.append(t(px, cy - f["lh"] * 0.27, line, f["text"], th["ink"]))
    return out


def render(pack, skills, theme, narrow):
    th, f = THEMES[theme], FORMS[narrow]
    W, M, cols, gap = f["W"], f["M"], f["cols"], f["gap"]
    uid = f"map-{theme[0]}{'n' if narrow else 'w'}"
    body, y = [], 0.0

    def grid(cards, x0, width, y):
        """Cards in rows of `cols`; a suite master gets a row of its own, full width, above its members."""
        rows, cur = [], []
        for c in cards:
            if c["master"]:
                rows += [r for r in (cur, [c]) if r]
                cur = []
                continue
            cur.append(c)
            if len(cur) == cols:
                rows.append(cur)
                cur = []
        rows += [cur] if cur else []
        for row in rows:
            n = 1 if row[0]["master"] else cols
            w = (width - (n - 1) * gap) / n
            h = max(layout(c, f, w)[2] for c in row)
            for j, c in enumerate(row):
                body.extend(draw_card(x0 + j * (w + gap), y, w, h, c, f, th))
            y += h + gap
        return y

    all_cards = [c for _, _, gs in md.cards(pack, skills) for _, _, cs in gs for c in cs]  # skills with a card
    # Header: the same mark, label and rule as the signature picture, then the key to the result labels.
    head = [f'<rect x="{M}" y="28" width="34" height="34" rx="9" fill="{th["brand"]}"/>',
            t(M + 17, 51, "ad", 16, "#ffffff", 800, anchor="middle"),
            t(M + 48, 50, f"{pack.config.get('name', '')} · the skills".upper(), f["label"], th["muted"], 600,
              mono=True, spacing="1.8"),
            t(M, 112, f"{len(all_cards)} skills", f["title"] * 1.3, th["ink"], 800) if narrow else
            t(W - M, 54, f"{len(all_cards)} skills", f["title"], th["ink"], 800, anchor="end")]
    y = 80 if not narrow else 136
    head.append(f'<line x1="{M}" y1="{y}" x2="{W - M}" y2="{y}" stroke="{th["line"]}" stroke-width="1"/>')
    y += f["ph"] * 0.6
    met = sum(1 for c in all_cards if c["label"] and c["result"]["met"])
    below = sum(1 for c in all_cards if c["label"] and not c["result"]["met"])
    if met or below:  # the tally first, in the pills' own styles, so a below-bar skill is seen before scrolling
        x = M
        for n, ok, word in ((met, True, "met their bar"), (below, False, "below their bar")):
            if n:
                svg, w = pill(x, y, f"{n} {word}".upper(), f, th["good" if ok else "warn"],
                              th["good_bg" if ok else "warn_bg"], ok=ok)
                head.append(svg)
                x += w + f["pad"] * 0.6
        y += f["ph"] + f["desc"] * 1.5
    else:
        y += f["desc"] * 0.8
    for line in md.wrap(md.legend(pack), f["desc"], W - 2 * M):
        head.append(t(M, y, line, f["desc"], th["muted"]))
        y += f["dlh"]
    y += gap
    for title, desc, groups in md.cards(pack, skills):
        y += f["cat"]
        n = sum(len(g[2]) for g in groups)
        # The count rides in the title's own <text>, so the gap after it does not depend on a width estimate.
        body.append(f'<text x="{M}" y="{y:g}" font-family="{SANS}" font-size="{f["cat"]:g}" font-weight="800" '
                    f'fill="{th["ink"]}">{escape(title)}<tspan dx="{f["cat"] * 0.45:g}" font-family="{MONO}" '
                    f'font-size="{f["cat"] * 0.8:g}" font-weight="600" fill="{th["muted"]}">{n}</tspan></text>')
        x = M + md.text_width(title, f["cat"]) * 1.12 + f["cat"] * 2.2
        if not narrow and md.text_width(desc, f["desc"]) <= W - M - x:  # one line: the description beside the title
            body.append(t(x, y, desc, f["desc"], th["muted"]))
        else:
            y += f["dlh"] * 0.3
            for line in md.wrap(desc, f["desc"], W - 2 * M):
                y += f["dlh"]
                body.append(t(M, y, line, f["desc"], th["muted"]))
        y += gap * 0.9
        for sid, stitle, cards in groups:
            if not sid:
                y = grid(cards, M, W - 2 * M, y)
                continue
            # A suite reads as one group: a tinted frame around its master and members, named once at the top.
            top, ip = y, f["pad"] * 0.8
            fr = len(body)
            masters = sum(c["master"] for c in cards)
            label = (f"{stitle} suite · {masters} master + {len(cards) - masters} members, each also works alone"
                     if masters == 1 else f"{stitle} suite · {len(cards)} skills, each works alone").upper()
            lines = md.wrap(label, f["label"] * 1.25, W - 2 * M - 2 * ip)
            y += ip
            for line in lines:
                y += f["label"] * 1.6
                body.append(t(M + ip, y - f["label"] * 0.35, line, f["label"], th["suite"], 700, mono=True,
                              spacing="1.4"))
            y = grid(cards, M + ip, W - 2 * M - 2 * ip, y + f["label"] * 0.8)
            y += ip - gap
            body.insert(fr, f'<rect x="{M}" y="{top:g}" width="{W - 2 * M:g}" height="{y - top:g}" rx="18" '
                            f'fill="{th["group"]}" stroke="{th["brand"]}" stroke-opacity="0.35" stroke-width="1.5"/>')
            y += gap
        y += gap * 0.5
    H = int(round(y + M - gap))
    alt = md.alt_text(pack, skills)
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="{uid}-t {uid}-d">',
        f'<title id="{uid}-t">{escape(pack.config.get("name", ""))}: the skills, what each does, and its trigger '
        'result</title>',
        f'<desc id="{uid}-d">{escape(alt)}</desc>',
        f'<defs><pattern id="{uid}-g" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" '
        f'r="1.1" fill="{th["dot"]}"/></pattern></defs>',
        f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="22" fill="{th["bg"]}" stroke="{th["line"]}" '
        'stroke-width="1.5"/>',
        f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="22" fill="url(#{uid}-g)"/>',
        *head, *body, "</svg>"]) + "\n"
