---
name: garden-check-soil
description: "Reads a soil description and reports drainage, texture and likely acidity, each rated on the shared scale. Use when someone describes their soil or asks why plants in a bed are struggling. Not for pests or watering schedules."
license: MIT
metadata:
  internal: "true"
---

# Soil check

## What it needs

- A description of the soil: colour, feel when wet, how fast water drains.

## Steps

1. Rate drainage, texture and acidity with [the shared scale](references/_shared/scale.md).

## What it never does

- Recommends a product by brand.

## Output

A three-row table: aspect, rating, why.
