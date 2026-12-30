# Requirement Thresholds

This document explains the requirement thresholds for games and software, their units, sources, and how missing data is handled.

## Score Scale

All performance scores (GPU score, CPU score) use a **0–100 scale** aligned with the curated benchmark table in `data/benchmarks/`. Higher is better.

- The scale is relative: a score of 100 represents the top of the current consumer market at the time the benchmark table was curated.
- Scores are derived from cited public benchmarks (TechPowerUp, Tom's Hardware, TechSpot, GamersNexus, Puget Systems).
- Each benchmark row carries `source_url` and `as_of` date.
- Requirement thresholds use the **same scale** so they are directly comparable.

## Game Requirements (`data/requirements/games.csv`)

Columns:

| Column | Type | Unit | Description |
|--------|------|------|-------------|
| game | string | — | Game title |
| resolution | string | — | Target resolution (e.g., `1080p`, `1440p`, `4K`) |
| settings | string | — | Preset name (e.g., `low`, `medium`, `high`, `ultra`, `competitive`) |
| target_fps | integer | fps | Target average FPS (1% lows typically 10–15% lower) |
| min_gpu_score | float | 0–100 | Minimum GPU performance score |
| min_cpu_score | float | 0–100 | Minimum CPU performance score |
| min_vram_gb | float | GB | Minimum video memory |
| min_ram_gb | float | GB | Minimum system RAM |
| notes | string | — | Qualitative context (upscaling, ray tracing, CPU-bound areas, etc.) |
| source_url | string | URL | Public benchmark article or data source |
| as_of | date | YYYY-MM-DD | Date the threshold was estimated |

### How Thresholds Are Derived

1. Find 2–3 reputable benchmark articles for the game at the given resolution/settings.
2. Identify the GPU/CPU that consistently hits the target FPS (average, not 1% low).
3. Map those parts to their scores in the benchmark table.
4. Set the threshold at that score (rounded to nearest 5).
5. Add VRAM/RAM minimums from the same articles or vendor specs.
6. Record `source_url` and `as_of` for each row.

**No bulk copying of copyrighted tables.** Each row is a curated estimate with a citation.

## Software Profiles (`data/requirements/software.csv`)

Columns:

| Column | Type | Unit | Description |
|--------|------|------|-------------|
| profile | string | — | Profile identifier (e.g., `video-edit-4k`, `local-ai`) |
| min_gpu_score | float | 0–100 | Minimum GPU score (compute/encode/decode) |
| min_cpu_score | float | 0–100 | Minimum CPU score (single/multi-thread) |
| min_vram_gb | float | GB | Minimum VRAM for GPU workloads |
| min_ram_gb | float | GB | Minimum system RAM |
| min_storage_gb | float | GB | Minimum fast storage (NVMe) |
| notes | string | — | Workload context, codec, model size, etc. |
| source_url | string | URL | Vendor docs, PugetBench, or community data |
| as_of | date | YYYY-MM-DD | Date the threshold was estimated |

### Profile Examples

- `coding-compile`: CPU-heavy, modest GPU, 16 GB RAM, 500 GB NVMe.
- `video-edit-4k`: High GPU (NVENC/QSV), high CPU, 12 GB VRAM, 32 GB RAM, 2 TB NVMe.
- `local-ai`: VRAM determines model size; 16 GB VRAM for 7B–13B quantized, 32 GB RAM.
- `cad-3d`: Certified drivers preferred; high single-core CPU, 12 GB VRAM.
- `streaming-1080p60`: NVENC/x264 medium; modest GPU, 6-core CPU.

## Matching Logic (`pcvalue/requirements.py`)

### Inputs

The matcher accepts one of three target specifications:

1. **Game target**: `(game, resolution, settings, target_fps)` — looked up in `games.csv`.
2. **Software profile**: `profile` name — looked up in `software.csv`.
3. **Direct thresholds**: Explicit `min_gpu_score`, `min_cpu_score`, `min_vram_gb`, `min_ram_gb`, `min_storage_gb`.

### Build Specification

The build provides:

- `gpu_score` (0–100 or `None`)
- `cpu_score` (0–100 or `None`)
- `vram_gb` (GB or `None`)
- `ram_total_gb` (GB or `None`)
- `ram_channels` (integer: 1, 2, 4… or `None`)
- `storage_gb` (GB or `None`)

### Single-Channel Penalty

If `ram_channels < 2` (single-channel memory), both `gpu_score` and `cpu_score` are multiplied by **0.85** (15% penalty) before comparison. This models the real-world performance loss from single-channel RAM.

The penalty comes from `compat.py` rules (DIMM population). The matcher only applies it; capacity (total GB) is checked separately.

### Check Execution

For each threshold that is not `None`:

1. If the build value is `None` → **fail** with a `MISSING_*` reason code.
2. If the build value < required → **fail** with a `*_LOW` reason code.
3. If the build value ≥ required → **pass**.

All checks must pass for the overall result to pass.

### Reason Codes

| Code | Meaning |
|------|---------|
| `gpu_score_low` | Adjusted GPU score below minimum |
| `cpu_score_low` | Adjusted CPU score below minimum |
| `vram_low` | VRAM below minimum |
| `ram_total_low` | System RAM below minimum |
| `ram_channels_low` | Single-channel (or < 2 channels) |
| `storage_low` | Storage below minimum |
| `missing_gpu_score` | Build has no GPU score |
| `missing_cpu_score` | Build has no CPU score |
| `missing_vram` | Build has no VRAM data |
| `missing_ram_total` | Build has no RAM capacity data |
| `missing_ram_channels` | Build has no RAM channel data |
| `missing_storage` | Build has no storage data |
| `game_not_found` | Game/resolution/settings/fps not in CSV |
| `profile_not_found` | Software profile not in CSV |
| `invalid_target` | Malformed target specification |

### Missing Data Policy

**Missing data never passes.** If a required field is absent from the build (`None`), the check fails with a `MISSING_*` reason code. This forces the data pipeline to provide complete build specifications before a build can be marked as meeting a target.

## Example Usage

```python
from pcvalue import BuildSpec, match_game, match_software, match_direct

build = BuildSpec(
    gpu_score=78,
    cpu_score=72,
    vram_gb=12,
    ram_total_gb=16,
    ram_channels=2,
    storage_gb=1000,
)

# Game target
result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
print(result.passed, result.failed_checks)

# Software profile
result = match_software("video-edit-4k", build)

# Direct thresholds
result = match_direct(
    min_gpu_score=70,
    min_cpu_score=65,
    min_vram_gb=10,
    min_ram_gb=16,
    min_storage_gb=500,
    build=build,
)
```

## Extending Thresholds

To add a new game or software profile:

1. Find 2–3 public benchmark sources.
2. Determine the minimum parts that meet the target.
3. Map to benchmark scores.
4. Append a row to the appropriate CSV with `source_url` and `as_of`.
5. Run tests (`pytest -q`) to verify the new row loads and matches correctly.

## Overriding at Runtime

The matcher functions accept optional `games_csv` and `software_csv` path arguments for testing or custom thresholds. The CLI will expose overrides for regional electricity, tax, and FX rates per the regional tables.