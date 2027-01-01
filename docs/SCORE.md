# Score

This page defines how a build is scored, ranked and marked on the Pareto frontier.
The code is in `pcvalue/score.py` and `pcvalue/compat.py`.

## Performance score

- CPU score = the part's `gaming_composite` benchmark row.
- GPU score = the part's `gaming_composite` row (which equals its `gaming_1440p` score).
- If RAM runs in a single channel, both scores are multiplied by 0.85 (a 15% penalty).
- Performance score = `min(CPU score, GPU score)` when both are present. If only one
  score is present, the other is ignored. If neither is present, the build has no
  performance score and no value score.

Missing benchmark rows are never imputed. A requirement check that needs a missing
score fails with `missing_gpu_score` or `missing_cpu_score`.

## Value scores

- **Value score** = `performance score / purchase cost`.
- **TCO value** = `performance score / net TCO`.
- The money part uses CAD, or USD when the CLI `--currency USD` option is set.
  See [TCO.md](TCO.md) for the cost formula.

## Ranking

- `value`: highest value score first.
- `tco_value`: highest TCO value first.
- `net_tco`: lowest net TCO first. `solve` keeps only builds that meet the target.
  `recommend` lists passing builds first, then builds that miss the target with their
  failed checks.

## Pareto frontier

Sort builds by purchase cost, lowest first. A build is on the frontier when no cheaper
build has at least the same performance score. A build with no performance score is not
on the frontier. When `recommend --frontier` is used, only frontier builds are shown;
ties keep both builds.

## Target status

`meets_target` is true only when every check for the chosen target passes. Each failed
check is reported as `check_name:reason_code`, for example `gpu_score:gpu_score_low`.
See [REQUIREMENTS.md](REQUIREMENTS.md) for the check list.
