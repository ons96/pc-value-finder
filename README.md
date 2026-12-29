# pc-value-finder

Find the best value-for-money PC builds for a purpose (start: gaming) from live new and used part prices in Toronto (CAD) and USD.

**Value score = estimated gaming performance / total build cost.**

## Status

Planning stage. Build tasks live on the task board: `ons96/task-board`, label `project:pc-value-finder`.

## What it will do

- Collect part prices (new and used) with source, date, currency, region and confidence on every row.
- Normalize prices to CAD (Toronto default) and USD, keeping the original currency.
- Check compatibility and build-specific costs: CPU socket and chipset, RAM type/speed/channels/slots (XMP/EXPO modelled), cooler socket/height/TDP or stock cooler, motherboard form factor, GPU length, PSU wattage and connectors, storage (M.2/SATA), case clearance.
- Enumerate compatible builds, score each by performance / total cost, save every combination to CSV and SQLite, and rank best to worst.
- Report upgrade headroom (same-socket CPU upgrade path, free DIMM and M.2 slots, PSU headroom).
- Refresh daily and publish a static recommendation page.

## Data source policy

- Respect terms of service and robots. Do not scrape sites that prohibit automated access (for example PCPartPicker, Canada Computers, Memory Express, Newegg, Best Buy, Amazon).
- Prefer official APIs (eBay Browse, Reddit Data API), manual/CSV imports with source URLs, and retailer or affiliate feeds only where permitted.
- Benchmark scores are a small curated table with source URL, date and use note per row. No bulk copies of copyrighted tables.
- Reusable inputs: `ons96/amazon-ca-price-tracker` (existing Canada price tracking patterns), OpenBenchmarking/Phoronix Test Suite (GPL-3.0) where useful, Google OR-Tools (Apache-2.0) only if stdlib search is not enough.

## Planned layout

```
pcvalue/            # Python package (stdlib first, sqlite3, csv, json)
  data_sources/     # price collectors and benchmark loaders
  compat.py         # compatibility and upgrade rules
  score.py          # value scoring
  solve.py          # build enumeration and ranking
  cli.py
  report.py
data/
  seed/             # curated seed parts
  benchmarks/       # curated gaming benchmark scores
  snapshots/        # dated price snapshots
out/
  builds.csv        # all scored builds, best to worst
  pcvalue.sqlite    # parts, prices, benchmarks, builds
  index.html        # static leaderboard
  coverage.json     # per-source collection status
tests/
docs/               # SCHEMA.md, SOURCES.md, BENCHMARKS.md
```

## Prior art

Archived April 2026 stubs exist (`ons96/pc-build-optimizer`, `ons96/pc-build-spreadsheet-optimizer`, `ons96/ai-pc-upgrade-calculator`, `ons96/value-research-tool`). They contain docs only and no code. This repo starts fresh.

## Note

Prices are estimates. Verify before buying.
