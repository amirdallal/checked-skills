"""What the trigger evals cost, from the token counts each run records, and the cap evals/PROTOCOL.md sets.

tools/run_evals.py starts no run that could take the spend past the cap: before each start it reserves, for every
run in flight and the new one, the most any run has cost so far. A run's cost is known only when it ends, so the
spend can pass the cap by what the runs in flight cost beyond that reserve; --jobs bounds how many there are. Until
one run has a cost, runs start one at a time. Failed runs are never verdicts, so they are not in evals/runs.jsonl:
their cost goes to evals/failed-runs.jsonl and counts in every later invocation. A failed run is charged at least
the reserve: one that timed out may report fewer tokens than it used, or none.
"""
import re
from pathlib import Path

from .workspace import current_protocol

CAP_RE = re.compile(r"spend passes \$(\d+(?:\.\d+)?)", re.I)
# Dollars per million tokens: the list prices evals/PROTOCOL.md uses. A model alias or id matches by containing the key.
PRICES = {
    "haiku": {"input_tokens": 0.10, "cache_creation_input_tokens": 0.125, "cache_read_input_tokens": 0.01,
              "output_tokens": 0.50},
    "sonnet": {"input_tokens": 2.0, "cache_creation_input_tokens": 2.50, "cache_read_input_tokens": 0.10,
               "output_tokens": 10.0},
}


def price(model):
    return next((p for k, p in PRICES.items() if k in str(model).lower()), None)


def cost(tokens, prices):
    """Dollars for one run's token counts. A kind of token with no price counts at the highest price listed."""
    top = max(prices.values())
    return sum(prices.get(k, top) * int(v or 0) for k, v in (tokens or {}).items()) / 1e6


def protocol_cap(root):
    """The dollar figure in "spend passes $<n>" in the protocol in force (workspace.current_protocol), or None."""
    p = Path(root) / current_protocol(root)
    m = CAP_RE.search(p.read_text(encoding="utf-8")) if p.is_file() else None
    return float(m.group(1)) if m else None


class Budget:
    """Spend of one measurement: the saved runs it already holds, the failed runs earlier invocations paid for
    (dollar figures from evals/failed-runs.jsonl), then every run this invocation starts, failed ones included."""

    def __init__(self, cap, prices, saved=(), failed=()):
        self.cap, self.prices = cap, prices
        costs = [cost(r.get("tokens"), prices) for r in saved]
        self.failed = sum(float(d) for d in failed)
        self.spent = sum(costs) + self.failed
        self.reserve = max(costs + [float(d) for d in failed], default=0.0)  # the most one run has cost

    def can_start(self, in_flight):
        if not self.reserve:  # no run has a cost yet: one at a time, and none once the cap is reached
            return in_flight == 0 and self.spent < self.cap
        return self.spent + (in_flight + 1) * self.reserve <= self.cap

    def add(self, tokens, failed=False):
        """Count one finished run; returns what it cost."""
        c = cost(tokens, self.prices)
        if failed:
            c = max(c, self.reserve)  # a run that timed out may report no tokens but still ran
            self.failed += c
        self.spent += c
        self.reserve = max(self.reserve, c)
        return c
