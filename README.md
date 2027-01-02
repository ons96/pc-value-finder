# pc-value-finder

Find the best value-for-money PC builds for a purpose (start: gaming) from new and used part prices in Toronto (CAD) and USD.

It answers two questions:

1. **Best value:** which compatible build gives the most performance per dollar?
2. **Lowest total cost of ownership (TCO):** which build costs the least over its life and still runs the games or software you need?

## Status

Working Python package with seed data: build enumerator and value/TCO scorer (`python -m pcvalue solve`), recommendation CLI with text, JSON and static HTML output (`python -m pcvalue recommend`), and a daily refresh job that writes `out/index.html`, `out/coverage.json` and dated snapshots (`python -m pcvalue refresh`). See [docs/USAGE.md](docs/USAGE.md).

Build tasks live on the task board: `ons96/task-board`, label `project:pc-value-finder`.

## What it will do

- Collect part prices (new and used) with source, date, currency, region and confidence on every row.
- Normalize prices to CAD (Toronto default) and USD, keeping the original currency.
- Check compatibility and build-specific costs: CPU socket and chipset, RAM type/speed/channels/slots/capacity (XMP/EXPO modelled), cooler socket/height/TDP or stock cooler, motherboard form factor, GPU length and VRAM, PSU wattage, efficiency and connectors, storage (M.2/SATA), case clearance.
- Enumerate compatible builds and save every combination to CSV and SQLite.
- Match builds against a target: a game at a resolution, settings and frame rate; a software profile (for example 4K video editing, local AI, coding); or direct minimum scores and memory. Builds that miss the target are flagged with the failed check.
- Compute TCO for a region and ownership period:

  `net TCO = purchase cost (parts + sales tax + shipping) + electricity cost - estimated resale value`

  - Electricity cost uses wall power: DC part load / PSU efficiency, for load and idle hours, times the local price per kWh.
  - Electricity price, sales tax and currency come from a dated regional table with a source URL. The user can override them. Default region: Toronto, Ontario.
- Rank builds three ways: value score (`performance / purchase cost`), TCO value (`performance / net TCO`), and lowest net TCO among builds that meet the target.
- Mark the Pareto frontier (no cheaper build has at least the same performance).
- Report upgrade headroom (same-socket CPU upgrade path, free DIMM and M.2 slots, PSU headroom).
- Refresh daily and publish a static recommendation page.

## Score definitions

- **Performance score:** documented bottleneck model, e.g. min(GPU score, CPU score), adjusted for the RAM channel penalty.
- **Value score:** performance score / purchase cost.
- **TCO value:** performance score / net TCO.
- **Net TCO:** all costs over the ownership period, minus estimated resale value.
- **Meets target:** true only when every check of the chosen requirement profile passes.

## Data source policy

- Respect terms of service and robots. Do not scrape sites that prohibit automated access (for example PCPartPicker, Canada Computers, Memory Express, Newegg, Best Buy, Amazon).
- Prefer official APIs (eBay Browse, Reddit Data API), manual/CSV imports with source URLs, and retailer or affiliate feeds only where permitted.
- Benchmark scores are a small curated table with source URL, date and use note per row. No bulk copies of copyrighted tables.
- Requirement thresholds, part power draw, electricity prices and tax rates are curated tables with source URL and date per row. They are estimates and can be overridden.
- Reusable inputs: `ons96/amazon-ca-price-tracker` (existing Canada price tracking patterns), OpenBenchmarking/Phoronix Test Suite (GPL-3.0) where useful, Google OR-Tools (Apache-2.0) only if stdlib search is not enough.

## Layout

```
pcvalue/            # Python package (stdlib first, sqlite3, csv, json)
  __main__.py       # python -m pcvalue entry point (solve, recommend, refresh)
  benchmarks.py     # benchmark dataset loader and validation
  compat.py         # compatibility and upgrade rules
  requirements.py   # game/software target matcher
  tco.py            # electricity, tax, shipping, resale -> net TCO
  score.py          # value and TCO scores
  solve.py          # build enumeration and ranking
  recommend.py      # recommendation CLI (text, JSON, HTML)
  refresh.py        # daily refresh pipeline (prices, snapshots, coverage)
  report.py         # static HTML leaderboard
  cli.py
data/
  seed/             # curated seed parts
  benchmarks/       # curated gaming benchmark scores with source URL and date per row
  requirements/     # game and software targets
  regional/         # electricity price, sales tax, depreciation rates
  power/            # idle/load watts per part
  snapshots/        # dated price snapshots
out/
  builds.csv        # all scored builds, best to worst
  pcvalue.sqlite    # parts, prices, benchmarks, builds
  index.html        # static leaderboard
  coverage.json     # per-source collection status
tests/
docs/               # USAGE.md, SCHEMA.md, SCORE.md, SOURCES.md, BENCHMARKS.md, REQUIREMENTS.md, TCO.md
```

## Prior art

Archived April 2026 stubs exist (`ons96/pc-build-optimizer`, `ons96/pc-build-spreadsheet-optimizer`, `ons96/ai-pc-upgrade-calculator`, `ons96/value-research-tool`). They contain docs only and no code. This repo starts fresh.

## Note

Prices, power draw and rates are estimates. Verify before buying.
