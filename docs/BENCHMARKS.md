# Benchmarks

`data/benchmarks/benchmarks.csv` holds curated gaming scores with provenance on every row.
We do not copy full tables from review sites. Each score is a hand-curated relative index
estimate read from cited public review charts, and the source URL, date and a short note
say where it came from.

## Columns

| Column | Meaning |
| --- | --- |
| `part_id` | Part key that matches `data/seed/parts.csv` when the part is in the seed data |
| `part_type` | `CPU` or `GPU` |
| `benchmark` | Score name (see below) |
| `score` | Positive number on the relative index scale |
| `source_url` | Link to the review or source used |
| `as_of` | Date of the source data, `YYYY-MM-DD` |
| `notes` | Short methodology note for this row |

## Gaming scores and normalization

- **GPU gaming scores** are a 0-100 relative index at three resolutions:
  `gaming_1080p`, `gaming_1440p` and `gaming_4k`. The top GPU in the table
  (RTX 4090) is the 100 anchor at every resolution. A lower score means proportionally
  lower average frame rate in the cited review mix.
- **CPU gaming scores** use `gaming_composite`, a 0-100 relative index of gaming
  performance (the top gaming CPU, Ryzen 7 7800X3D, is the 100 anchor). The same scale
  is used for CPU and GPU scores so `min(GPU, CPU)` is meaningful.
- **Legacy rows:** `gaming_composite` on GPUs and the synthetic rows
  (`cinebench_r23_mc`, `cinebench_r23_sc`, `3dmark_timespy`) are kept so the existing
  scorer and tests keep the same values. On a GPU, `gaming_composite` equals
  `gaming_1440p`. The loader treats it as a 1440p fallback only when
  `gaming_1440p` is absent.
- Other benchmark names are allowed and kept for information. Only the gaming rows
  feed the performance score.

## Missing cells

Missing cells are **not** imputed. If a part has no gaming score at the needed
benchmark, its score is `None`.

- The loader returns `None` for a missing score (`get_gaming_score`).
- A build with a missing GPU or CPU gaming score gets no performance score from that
  part. A requirement check that needs the missing score fails with
  `missing_gpu_score` or `missing_cpu_score` instead of passing.
- A GPU row set must have all three resolution scores to count toward the dataset
  coverage check. A new part without them is not treated as covered.

## Coverage requirements

`pcvalue/benchmarks.py` validates the file and fails loudly if any check fails:

- Required columns: `part_id`, `part_type`, `benchmark`, `score`, `source_url`,
  `as_of`, `notes`.
- No duplicate `part_id` + `benchmark` pairs.
- Scores are finite and greater than zero.
- Every row has an `http(s)` source URL, an ISO date and a non-empty note.
- At least 15 GPUs have `gaming_1080p`, `gaming_1440p` and `gaming_4k`.
- At least 15 CPUs have `gaming_composite`.

Current dataset: 17 GPUs (budget to high-end) and 18 CPUs, all with provenance.

## Loader API

```python
from pcvalue.benchmarks import (
    validate_benchmarks,      # summary dict, raises ValueError on bad data
    load_benchmark_table,     # part_id -> benchmark -> row details
    get_gaming_score,         # part_id, resolution -> score or None
    top_gpus,                 # e.g. top_gpus(5, "1440p")
)
from pcvalue.compat import load_benchmarks  # legacy {part_id: {benchmark: score}}
```

Run the checks and list the top 5 GPUs at 1440p:

```bash
python -m pytest -q tests/test_benchmarks.py
python -c "from pcvalue.benchmarks import validate_benchmarks, top_gpus; print(validate_benchmarks()); print(top_gpus(5, '1440p'))"
```

## How to add or update a score

1. Read the cited public review (do not bulk-copy tables).
2. Add one row per part and benchmark with `score`, `source_url`, `as_of` and `notes`.
   For GPUs add all three resolution rows; for CPUs add `gaming_composite`.
3. Update the date and score together when a newer review is used.
4. Run the tests above.

## Limits

Scores are estimates on a relative index, not guarantees for one game. Reviews differ
in test suite, drivers and settings, and the date on each row shows how old the source
is. Override the target thresholds in `data/requirements/` or use direct CLI thresholds
when a specific game matters.
