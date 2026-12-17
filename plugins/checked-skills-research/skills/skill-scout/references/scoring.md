# Scoring candidates

**value = runs per 30 days x minutes per run x (1 + error-proneness)**

The unit is minutes of the user's attention per month, weighted up for tasks that go wrong. It ranks; it is not a
promise of time saved.

## Runs per 30 days

- Whole-session shapes (digest section A or a cluster in C): the number of sessions. Scale to 30 days if the window
  was different.
- Actions inside sessions (section B): the number of sessions that contain the action (calls per session goes into
  the minutes). Commit prefixes (section E): the number of commits. Say which you counted.
- Count a task once even when several sections show it.

## Minutes per run

- Whole-session shapes: the median active minutes from the digest.
- Actions inside sessions: estimate from calls per session (roughly 1-2 minutes of attention per call, more for
  inline scripts that were written by hand). Mark the figure **est.**

## Error-proneness, 0 to 2

Start from the digest's err column, divided by 2 (it runs 0 to about 3.5), then add:

- +0.2 per rerun of the same title in the window (the task had to be redone), up to +0.6;
- +0.2 per matching lesson or feedback note, up to +1;
- +0.5 when the evidence shows a written rule being broken (files in the wrong place, a step skipped).

Cap the total at 2.

## Anti-patterns

- A topic, not a shape ("billing", "the website"): split it into the repeated steps or drop it.
- A task that already has a working, used skill: it is not a candidate, unless the counts show the skill is skipped.
- A one-person-week burst (one project's launch) scored as monthly: say it was a burst and score the steady rate.
- Better done by a script or CI than by an agent (no judgment in the steps): list under "not a skill".
