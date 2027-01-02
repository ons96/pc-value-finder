# Schema (pc-value-finder)

This document defines the tables and fields used by the package.

## Part model (`Part` in `pcvalue/compat.py`)

One row per part in `data/seed/parts.csv`. Fields: part_id (str, unique, stable), part_type (CPU, GPU, Motherboard, RAM, SSD, PSU, Case, Cooler, Fan), manufacturer, model, socket, chipset, form_factor, memory_type, max_memory_gb, memory_slots, memory_channels, max_memory_speed, tdp_w, has_stock_cooler, cooler_height_mm, gpu_length_mm, vram_gb, psu_wattage, psu_efficiency_tier, psu_connectors, storage_interface, storage_capacity_gb, case_max_gpu_length_mm, case_max_cooler_height_mm, case_form_factors, price_new_cad, price_used_cad, source_url, as_of.

## Price rows (`PartPrice` in `pcvalue/tco.py`)

part_id, condition (new/used/open-box/refurb), price, currency, region, shipping_cost, source, source_url, as_of, confidence (high/medium/low).

## Benchmark rows (`data/benchmarks/benchmarks.csv`)

part_id, benchmark (e.g. gaming_composite), score (float), source_url, as_of, notes.

## Requirements rows (`data/requirements/games.csv`, `software.csv`)

games: game, resolution, settings, target_fps, min_gpu_score, min_cpu_score, min_vram_gb, min_ram_gb, notes, source_url, as_of.
software: profile, min_gpu_score, min_cpu_score, min_vram_gb, min_ram_gb, min_storage_gb, notes, source_url, as_of.

## Regional rows (`data/regional/regions.csv`)

region_id, country, currency, electricity_price_per_kwh, tax_rate, tax_applies_to (new/used/none/all), source_url, as_of.

## Part power rows (`data/power/parts_power.csv`)

part_id, part_type, manufacturer, model, idle_w, load_w, psu_efficiency_tier, psu_efficiency_20, psu_efficiency_50, psu_efficiency_100, source_url, as_of.

## Depreciation rows (`data/regional/depreciation.csv`)

part_type, annual_depreciation_rate, source_url, as_of.

## Build rows (SQLite `builds` table, CSV `out/builds.csv`)

See docs/SCORE.md and pcvalue/solve.py.

## SQLite tables

- builds: one row per scored build.
- build_parts: per-part price rows for each build.

## Storage module

pcvalue/storage.py provides helpers to read/write CSV and SQLite.

## Missing data rule

Missing data never passes a check. See docs/REQUIREMENTS.md.
