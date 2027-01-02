# Schema

Short reference for the data files and outputs. Paths are relative to the repo root.

## Input data (`data/`)

- `seed/parts.csv` — one row per part with `part_id`, `part_type`, `manufacturer`,
  `model`, compatibility fields (`socket`, `chipset`, `form_factor`, `memory_type`,
  capacity and slot fields, `tdp_w`, `has_stock_cooler`, `cooler_height_mm`,
  `gpu_length_mm`, `vram_gb`, `psu_wattage`, `psu_efficiency_tier`, `psu_connectors`,
  `storage_interface`, `storage_capacity_gb`, case limits), price columns
  `price_new_cad`, `price_used_cad`, and `source_url`, `as_of`.
- `benchmarks/benchmarks.csv` — `part_id`, `part_type`, `benchmark`, `score`,
  `source_url`, `as_of`, `notes`. See [BENCHMARKS.md](BENCHMARKS.md).
- `requirements/games.csv` — `game`, `resolution`, `settings`, `target_fps`,
  `min_gpu_score`, `min_cpu_score`, `min_vram_gb`, `min_ram_gb`, `notes`,
  `source_url`, `as_of`.
- `requirements/software.csv` — `profile`, the minimum fields including
  `min_storage_gb`, `notes`, `source_url`, `as_of`.
- `regional/regions.csv` — `region_id`, `country`, `currency`,
  `electricity_price_per_kwh`, `tax_rate`, `tax_applies_to`, `source_url`, `as_of`.
- `regional/depreciation.csv` — `part_type`, `annual_depreciation_rate`,
  `source_url`, `as_of`.
- `power/parts_power.csv` — `part_id`, `part_type`, `manufacturer`, `model`, `idle_w`,
  `load_w`, optional PSU efficiency columns (`psu_efficiency_20`, `_50`, `_100`),
  `source_url`, `as_of`.
- `prices/latest.csv` — optional manual price input for refresh:
  `part_id,condition,price` (optional `as_of`).
- `snapshots/YYYY-MM-DD.json` — dated snapshot written by refresh.

## Outputs (`out/`)

### `builds.csv`

One row per scored build: `rank`, part ids (`cpu_id` ... `cooler_id`, `fan_ids`),
`condition`, `condition_mix`, `cpu_score`, `gpu_score`, `performance_score`,
`purchase_cost_cad`, `purchase_cost_usd`, `tax_cost_cad`, `shipping_cost_cad`,
`electricity_cost_cad`, `resale_value_cad`, `net_tco_cad`, `net_tco_usd`,
`value_score`, `tco_value_score`, `meets_target`, `failed_requirements`, `knock_ons`,
`upgrade_headroom`, `is_pareto`.

### `pcvalue.sqlite`

- `builds` — same fields as `builds.csv` (`rank` is the primary key; booleans are 0/1;
  `failed_requirements` is joined by `;`, `upgrade_headroom` is JSON).
- `build_parts` — one row per part in each build: `build_id`, `part_id`, `condition`,
  `price`, `currency`, `region`, `shipping_cost`, `source`, `source_url`, `as_of`,
  `confidence`. `build_id` references `builds.rank`. Refresh clears and rewrites both
  tables.

### `coverage.json`

Per-source collection status for refresh: `sources` has `seed`, `manual_csv`, `ebay`
and `reddit`; each has `status` (`ok`, `skipped` or `error`), `rows`, and a `reason`
when skipped or failed. `failures` lists error messages. Secret values are never
written.

### `index.html`

Static leaderboard from `pcvalue/report.py`. No external scripts, fonts or CDN assets.

### Snapshot JSON

`data/snapshots/YYYY-MM-DD.json` contains `as_of`, `prices` (`part_id` ->
`condition` -> price), `top_builds` (for `new`, `used`, `any`) and `price_changes`
(drops, rises, unchanged, `compared_to`).
