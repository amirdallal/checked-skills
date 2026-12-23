# checked-skills: Web audit

<!-- GENERATED from pack.json and each skill's skill.json. Do not edit by hand. -->

Nine website audits (security, performance, code quality, e-commerce, UX and accessibility, SEO, marketing, load, admin) and a master that merges them into one ranked report. This plugin is part of checked-skills, a pack of agent skills that each pass one contract checked in CI: what the skill needs, what it never does, where it came from, and evals that test when it loads.

## Skills (10)

- **webaudit**: Runs the webaudit audits you already have against one site and merges their findings into one ranked report with a fix plan.
- **webaudit-admin**: Audits a back office per staff role: real permission matrix, data exposure, forms, destructive actions, audit log.
- **webaudit-code-quality**: Reviews a web app's codebase for production risk: types, swallowed errors, logging, data access, tests, structure.
- **webaudit-ecommerce**: Walks a store's purchase path and failure paths in test mode and code; reports lost sales, wrong charges, lost orders.
- **webaudit-marketing**: Reviews whether a site persuades its audience: message, voice, proof, calls to action, pricing, capture, tracking.
- **webaudit-performance**: Measures LCP, INP, CLS and TTFB on key pages and traces each slow metric to its cause and a fix.
- **webaudit-security**: Audits a site's access control, sessions, secrets, headers, input handling, dependencies and payment integrity.
- **webaudit-seo**: Audits what search engines receive: crawling, indexing signals, metadata, structured data, sitemaps, links.
- **webaudit-stress**: Finds what breaks a site under peak traffic or outages; static capacity review first, capped load test on a go.
- **webaudit-ux-a11y**: Audits usability and WCAG 2.2 AA accessibility on a site's key journeys: keyboard, screen reader, forms, mobile.

## Where to find more

[The checked-skills repository](https://github.com/amirdallal/checked-skills) says how to get this plugin and the others. It also holds the source, the tests and the evals.

Each skill loads when a request matches its description. What each one needs and what it never does are on [its page](https://github.com/amirdallal/checked-skills/tree/main/docs/skills).

Licence: MIT (see LICENSE).
