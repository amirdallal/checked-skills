"""
scout_contacts.py - which contact links fingerprint.py may keep: the business's own, never a person's.

A mailto: is kept only for a role mailbox (info@, hello@, bookings@, orders@ ...); a person's mailbox is left out,
whatever its domain. A tel: is kept as the business number unless it is a direct line: an extension or pause in the
number (;ext=12, x12, ,12, p12, w12) or a link labelled cell, mobile, personal, direct line or extension (its text,
title, aria-label or an image's alt). What is left out is only counted. A label written outside the link cannot be
seen; the skill's own rule (no owner or staff details) still applies to whoever reads the page. Standard library only.
"""

import html as htmllib
import re
import urllib.parse

ROLE_MAILBOX = re.compile(
    r"(info|hello|hi|contact|contactus|enquiries|enquiry|inquiries|inquiry|bookings?|book|reservations?|reserve|"
    r"orders?|office|frontdesk|reception|appointments?|admin|sales|support|help|service|services|customerservice|"
    r"care|team|studio|shop|store|events?|catering|mail|general|billing|accounts|press|media|marketing|careers|"
    r"jobs|hr|feedback|wholesale|gifts?|giftcards?|manager|management|webmaster|clinic|salon|kitchen|"
    r"restaurant|cafe|takeout|pickup|delivery|hire|rentals?|quotes?|estimates?)\d*")
DIRECT_NUMBER = re.compile(r"\d\s*(?:;\s*ext=|ext\.?|x|,|;|p|w)\s*\d", re.I)
DIRECT_LABEL = re.compile(r"\b(cell|cellphone|mobile|personal|direct\s+(?:line|dial|number)|ext|extension)\b", re.I)
ALT_TEXT = re.compile(r"(?:title|aria-label|alt)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", re.I)


def role_mailto(href):
    """`mailto:info@x` for a role address; None for anything else (a person's mailbox, a bad address)."""
    addr = urllib.parse.unquote(href[7:].split("?", 1)[0]).strip().lower()
    local, at, domain = addr.partition("@")
    ok = at and "," not in addr and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", domain)
    return f"mailto:{addr}" if ok and ROLE_MAILBOX.fullmatch(local) else None


def tel_labels(html):
    """{tel href: its link text, title, aria-label and image alt text}."""
    out = {}
    for attrs, text in re.findall(r"<a\b([^>]*)>(.*?)</a>", html, re.I | re.S):
        href = re.search(r"href\s*=\s*[\"'](tel:[^\"']+)", attrs, re.I)
        if href:
            words = " ".join(a + b for a, b in ALT_TEXT.findall(attrs + text))
            label = htmllib.unescape(re.sub(r"<[^>]+>", " ", text)) + " " + words
            out[href.group(1)] = out.get(href.group(1), "") + " " + label
    return out


def contacts(html, hrefs):
    """{tel, mailto, notKept} for the page: at most three of each kept, and counts of what was left out."""
    mails = {h for h in hrefs if h.lower().startswith("mailto:")}
    roles = {m for m in map(role_mailto, mails) if m}
    labels = tel_labels(html)
    tels = {h for h in hrefs if h.lower().startswith("tel:")}
    business = {h for h in tels if not DIRECT_NUMBER.search(urllib.parse.unquote(h[4:]))
                and not DIRECT_LABEL.search(labels.get(h, ""))}
    return {"tel": sorted(business)[:3], "mailto": sorted(roles)[:3],
            "notKept": {"mailto": sum(1 for m in mails if not role_mailto(m)), "tel": len(tels) - len(business)}}
