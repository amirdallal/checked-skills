---
name: garden-check
description: "Runs every installed garden check on a described plot and merges the findings into one list, worst first. Use when someone asks for a full garden check or a garden health report. Not for a single question about soil alone."
license: MIT
metadata:
  internal: "true"
---

# Garden check

Runs the garden checks it finds installed and merges what they report.

## What it needs

- A description of the plot, pasted in. If it is missing, ask for it.

## Steps

1. For each member skill (`garden-check-soil`, which may carry a plugin prefix), run it if installed. If it is not
   installed, say so, name the install command, and carry on with the rest.
2. Rank every finding with [the shared scale](references/_shared/scale.md).

## What it never does

- Recommends a product by brand.

## Output

One list, worst finding first.
