# AGENTS.md - pc-value-finder

## Mission

Daily-refreshed ranking of PC builds by value for money (performance per dollar), gaming first, Toronto (CAD) default with USD support. Read README.md first.

## Rules

- Free tier only. No paid data or paid APIs.
- Respect robots.txt and terms of service on every source. Never scrape sites that prohibit automated access (PCPartPicker, Canada Computers, Memory Express, Newegg, Best Buy, Amazon). Use official APIs, manual CSV imports, or permitted feeds.
- Every price row carries: part_id, condition (new/used/open-box/refurb), price, currency, region, source, source_url, as_of, confidence.
- Every benchmark row carries: source_url, as_of, and a use note.
- Never commit API keys or secrets. Read them from environment variables.
- Python 3 stdlib first (csv, sqlite3, json, argparse, unittest/pytest). Add a dependency only with a reason in the PR.
- Solver output must be deterministic. Every compatibility rule needs tests.
- Do not edit files outside this repo.
- Board tasks: `ons96/task-board`, label `project:pc-value-finder`.
