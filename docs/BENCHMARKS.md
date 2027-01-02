# Benchmarks (pc-value-finder)

## Index normalization

Scores are relative gaming composite indices, higher is better. Each row has score, source_url, as_of and a short methodology note.

## Missing cells

Not imputed. A part without a benchmark score returns None and fails the related target check.

## Validation

load_benchmarks in pcvalue/compat.py loads the CSV. Tests check required columns, no duplicate ids and positive scores.
