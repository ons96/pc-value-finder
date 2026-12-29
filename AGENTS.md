# AGENTS.md - pc-value-finder

## Mission

Daily-refreshed ranking of PC builds by value for money (performance per dollar) and by lowest total cost of ownership (TCO) for a target game or software, gaming first, Toronto (CAD) default with USD support. Read README.md first.

## Rules

- Free tier only. No paid data or paid APIs.
- Respect robots.txt and terms of service on every source. Never scrape sites that prohibit automated access (PCPartPicker, Canada Computers, Memory Express, Newegg, Best Buy, Amazon). Use official APIs, manual CSV imports, or permitted feeds.
- Every price row carries: part_id, condition (new/used/open-box/refurb), price, currency, region, shipping_cost (optional), source, source_url, as_of, confidence.
- Every benchmark row carries: source_url, as_of, and a use note.
- Regional money and energy inputs (electricity price per kWh, sales tax, FX rate) live in dated tables with source_url and check date. Never hardcode a rate in logic; allow CLI override.
- Requirement thresholds for games and software are curated estimates with source_url and as_of. Missing data fails the requirement with a reason code; it never passes by default.
- TCO output must show each part of the number: purchase, tax, shipping, electricity, resale, net TCO.
- Never commit API keys or secrets. Read them from environment variables.
- Python 3 stdlib first (csv, sqlite3, json, argparse, unittest/pytest). Add a dependency only with a reason in the PR.
- Solver output must be deterministic. Every compatibility, requirement and TCO rule needs tests.
- Do not edit files outside this repo.
- Board tasks: `ons96/task-board`, label `project:pc-value-finder`.
