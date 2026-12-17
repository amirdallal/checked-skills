# Merge rules

How the master turns several member reports into one.

## 1. Collect

Take every finding from every member report that ran. Keep each one's member ID (`SEC-003`, `UX-011`) as its source.

## 2. Deduplicate

- Find candidates three ways: equal `Key`; the same key area and the same location (URL, route or `file:line`); or one
  lists the other in `Related`. Keys are written by different audits and may word one problem differently, so the
  second and third ways matter.
- Read each candidate pair. Merge only when fixing one would fix the other. Otherwise keep both and link them with
  `Related`.
- Keep one merged finding. It takes the **highest severity** of the group, the **highest confidence**, the **strongest
  evidence** (measured beats read in code, read in code beats suspected), and the union of scope.
- Its `Sources` line lists every member ID merged into it.
- When members disagree on the fix, keep both fixes and add a question for the owner (step 5).

Two examples. "Missing alt text on product images" (accessibility) and "product images not described for image
search" (SEO) share one fix, so they merge into one finding that keeps both impacts. "Slow product page" (performance)
and "product page missing structured data" (SEO) share a location but not a fix, so they stay apart.

## 3. Renumber

Number merged findings by severity: `W-P0-001`, `W-P0-002`, then `W-P1-001` and so on, in the order the severity
scale gives (severity, then confidence, then effort).

## 4. Themes

A theme is a cause behind three or more findings, usually from two or more members. Name the cause, not the symptoms.
For example: "Errors are swallowed in server code" behind a silent payment failure (`SHOP-004`), an admin save that
reports success after failing (`ADM-009`) and empty catch blocks (`CODE-002`). A theme gets one fix line that
addresses the cause, and lists its findings. A finding can belong to at most one theme.

## 5. Conflicts become questions

When two members recommend opposite things, do not pick a winner silently. Write a question for the owner with both
options and their cost. Typical conflicts:

- Marketing wants a third-party widget; performance flags its script weight.
- SEO wants more indexable pages; security wants a route hidden.
- UX wants fewer form fields; e-commerce needs a field for tax or shipping.

When one side is a safety or legal duty (security, accessibility, payments), say so in the question. It usually wins,
but the owner decides.

## 6. Fix plan

Group findings into batches a person could do in one sitting or one pull request: same file, same system, or same
theme. Order batches by their worst finding, then by total effort (smaller first). Give each batch its findings and
total effort from the effort scale.

## 7. Coverage

The merged report's "Not checked" line lists every member not run (not installed, not chosen, or no access) and every
area a member itself reported as not checked.
