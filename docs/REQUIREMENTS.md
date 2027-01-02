# Requirements (pc-value-finder)

## Where thresholds come from

Game and software thresholds are rough estimates from cited public benchmarks. Each row has source_url, as_of and notes. No bulk copying of copyrighted tables.

## Units

min_gpu_score, min_cpu_score: same scale as benchmark table. min_vram_gb, min_ram_gb, min_storage_gb: gigabytes. target_fps: frames per second.

## Matcher

pcvalue/requirements.py provides match_game, match_software, match_direct. Returns pass/fail plus failed checks with required and actual values.

## Single-channel penalty

Compat rules report single-channel flag; score applies 0.85 multiplier. Capacity checked in matcher.

## Missing data

Missing data fails the check with a reason code. Never passes by default.
