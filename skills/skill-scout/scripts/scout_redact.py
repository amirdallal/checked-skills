"""skill-scout: redaction of prompt text, shared by extract.py. Standard library only."""
import re

SECRETS = [
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)",
    r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}", r"\bsk-[A-Za-z0-9_-]{16,}", r"\bgh[pousr]_[A-Za-z0-9]{20,}",
    r"\bgithub_pat_[A-Za-z0-9_]{20,}", r"\bAKIA[0-9A-Z]{16}\b", r"\bxox[abposr]-[A-Za-z0-9-]{10,}",
    r"https://hooks\.slack\.com/\S+", r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}",
    r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}", r"\b[0-9a-fA-F]{32,}\b",
    # long runs mixing letters and digits (keys, AWS secrets); paths and slugs have separators, so they survive
    r"(?<![\w/])(?=[A-Za-z0-9+/_-]*\d)(?=[A-Za-z0-9+/_-]*[A-Za-z])[A-Za-z0-9+/_-]{40,}={0,2}",
]
SECRETS = [re.compile(p, re.S) for p in SECRETS]
URL_CREDS = re.compile(r"(\b[a-z][a-z0-9+.-]*://)[^\s/:@]+:[^\s/@]+@", re.I)
ASSIGNED = re.compile(r"((?:password|passwd|pwd|passphrase|secret|token|api[_-]?key|auth)[\"']?\s*[=:]\s*)"
                      r"(\"[^\"]*\"|'[^']*'|[^\n,;}]+)", re.I)
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE = re.compile(r"(?<![\w.-])\+?\d[\d ().-]{7,}\d(?![\w.-])")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def redact(s):
    s = URL_CREDS.sub(r"\1[REDACTED]@", s)
    s = ASSIGNED.sub(lambda m: m.group(1) + "[REDACTED]", s)
    for rx in SECRETS:
        s = rx.sub("[REDACTED]", s)
    s = EMAIL.sub("[email]", s)
    s = IPV4.sub("[ip]", s)
    return PHONE.sub("[phone]", s)


NOISE = [re.compile(r"<system-reminder>.*?</system-reminder>", re.S),
         re.compile(r"<pasted_content[^>]*>.*?</pasted_content[^>]*>", re.S)]


def strip_noise(s):
    for rx in NOISE:
        s = rx.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(c.get("text") or "" for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""
