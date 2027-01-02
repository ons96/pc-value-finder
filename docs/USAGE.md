# Usage

`pc-value-finder` is a Python 3 package (standard library first). It runs on GitHub-hosted
Actions free minutes or any cloud Python 3.12 environment. No local laptop is needed and no
paid APIs or secrets are required for the default seed data.

## Quick start

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## Solve all builds to CSV and SQLite

```bash
python -m pcvalue solve \
  --purpose gaming-1440p --budget 1500 --condition new \
  --game "Cyberpunk 2077" --resolution 1440p --settings high --fps 60 \
  --region toronto --currency CAD \
  --years 5 --load-hours-week 10 --idle-hours-week 20 \
  --rank value
```

Writes `out/builds.csv` and `out/pcvalue.sqlite`. `--rank` accepts `value`, `tco_value`
or `net_tco` (only builds that meet the target, lowest net TCO first).

## Recommend builds (CLI, JSON or HTML)

```bash
python -m pcvalue recommend \
  --purpose gaming-1440p --budget 1500 --region toronto --currency CAD \
  --condition any --limit 10
```

With a target (`--game ...` or `--software video-edit-4k` or direct thresholds), the
default view is "cheapest net TCO that meets the target". Builds that miss the target are
listed after passing builds with their failed checks.

Options:

- Target: `--game --resolution --settings --fps`, `--software NAME`, or direct
  `--min-gpu-score --min-cpu-score --min-vram-gb --min-ram-gb --min-storage-gb`.
- TCO: `--years`, `--load-hours-week`, `--idle-hours-week`, `--electricity-price`,
  `--tax-rate` (for example `0.13` for 13%). Defaults come from
  `data/regional/regions.csv` and are printed with source URL and date.
- Views: `--rank value|tco_value|net_tco`, `--frontier` (Pareto-optimal builds only),
  `--budget` with `--budget-basis purchase|tco`.
- Output: default text, `--json` for machine-readable output, `--html PATH` to also write
  a static report.

Each printed build shows the parts with per-part price, condition, source, source URL and
date, then purchase, tax, shipping, electricity, resale, net TCO, performance, value
scores, upgrade notes and failed checks.

## Daily refresh and static leaderboard

```bash
python -m pcvalue refresh --out-dir out --snapshots-dir data/snapshots \
  --game "Cyberpunk 2077" --resolution 1440p --settings high --fps 60
```

This runs in one step:

1. Collect prices. The seed table is always read; `data/prices/latest.csv` is optional
   manual price input (`part_id,condition,price`). eBay and Reddit adapters skip cleanly
   when `EBAY_CLIENT_ID`/`EBAY_CLIENT_SECRET` or `REDDIT_CLIENT_ID`/`REDDIT_CLIENT_SECRET`
   are not set.
2. Solve and score builds for `new`, `used` and `any` conditions.
3. Write `out/builds.csv`, `out/pcvalue.sqlite`, `out/index.html`, `out/coverage.json`
   (per-source status and failures) and a dated snapshot `data/snapshots/YYYY-MM-DD.json`.
4. Compare prices with the previous snapshot and show the biggest drops and rises on the
   page.

`.github/workflows/refresh.yml` runs this daily at 09:17 UTC and on `workflow_dispatch`,
runs the tests, and commits the new snapshot and `out/` files. Secrets are optional and
never written to logs or files. A price data error fails the job visibly and is recorded
in `out/coverage.json`.

## Data and assumptions

- Prices, power draw, benchmark scores and rates are curated estimates with source URL
  and date per row in `data/`. Verify before buying.
- Sales tax and electricity rates come from `data/regional/regions.csv`. Override them in
  the CLI when needed.
- The performance model is `min(GPU gaming score, CPU gaming score)` with a 15% penalty
  for single-channel RAM. Value score is `performance / purchase cost`; TCO value is
  `performance / net TCO`.
- Net TCO = parts + sales tax + shipping + electricity - resale.
