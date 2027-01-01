# Requirements

Targets turn a game, a software profile or direct thresholds into checks a build must
pass. The code and reason codes are in `pcvalue/requirements.py`. The curated tables
are in `data/requirements/games.csv` and `data/requirements/software.csv`.

## Targets

- **Game:** `--game`, `--resolution`, `--settings`, `--fps`. The four values must match
  one row of `games.csv` (for example `Cyberpunk 2077`, `1440p`, `high`, `60`). An
  unknown combination fails with `game_profile:game_not_found`.
- **Software profile:** `--software NAME` must match one row of `software.csv` (for
  example `video-edit-4k`). An unknown name fails with
  `software_profile:profile_not_found`.
- **Direct thresholds:** `--min-gpu-score`, `--min-cpu-score`, `--min-vram-gb`,
  `--min-ram-gb`, `--min-storage-gb`. A `None` threshold is skipped. Direct mode with
  no thresholds means no target.

Each requirement row has `min_gpu_score`, `min_cpu_score`, `min_vram_gb`,
`min_ram_gb`, optional `min_storage_gb` (software only), plus `notes`, `source_url`
and `as_of`.

## Checks

For each set threshold the matcher compares the build value with the threshold:
`pass` when actual >= required, else fail.

| Check | Build value | Failure code |
| --- | --- | --- |
| `gpu_score` | GPU gaming score, 15% penalty for single-channel RAM | `gpu_score_low` or `missing_gpu_score` |
| `cpu_score` | CPU gaming score, 15% penalty for single-channel RAM | `cpu_score_low` or `missing_cpu_score` |
| `vram_gb` | GPU VRAM | `vram_low` or `missing_vram` |
| `ram_total_gb` | Total RAM | `ram_total_low` or `missing_ram_total` |
| `ram_channels` | RAM channel count (checked when RAM is required) | `ram_channels_low` or `missing_ram_channels` |
| `storage_gb` | Storage capacity (software only) | `storage_low` or `missing_storage` |

A missing build value fails the check. Missing data is never treated as a pass.

## Result

A build meets the target only when all checks pass (`meets_target = true`). The CLI
and report list failed checks as `check_name:reason_code`, for example
`gpu_score:gpu_score_low`.

## Editing targets

Update the row in the CSV and keep `notes`, `source_url` and `as_of` current. Game
thresholds use the same 0-100 gaming scale as `data/benchmarks/benchmarks.csv`; see
[BENCHMARKS.md](BENCHMARKS.md) and [SCORE.md](SCORE.md).
