"""Load and validate the curated gaming benchmark dataset with provenance."""

from __future__ import annotations

import csv
import math
from datetime import date
from pathlib import Path
from typing import Optional

DEFAULT_BENCHMARKS_PATH = (
    Path(__file__).parent.parent / "data" / "benchmarks" / "benchmarks.csv"
)

REQUIRED_COLUMNS = (
    "part_id",
    "part_type",
    "benchmark",
    "score",
    "source_url",
    "as_of",
    "notes",
)

GPU_RESOLUTION_BENCHMARKS = {
    "1080p": "gaming_1080p",
    "1440p": "gaming_1440p",
    "4k": "gaming_4k",
}

MIN_GPUS = 15
MIN_CPUS = 15
PART_TYPES = {"CPU", "GPU"}


def _is_http_url(value: str) -> bool:
    return value.startswith("http://") or value.startswith("https://")


def _is_iso_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def load_rows(path: Path = DEFAULT_BENCHMARKS_PATH) -> list[dict]:
    """Read raw rows from the benchmark CSV."""
    path = Path(path)
    if not path.exists():
        raise ValueError(f"Benchmark file not found: {path}")
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
        if missing:
            raise ValueError(
                f"Benchmark file {path} is missing required columns: {', '.join(missing)}"
            )
        return list(reader)


def validate_benchmarks(
    path: Path = DEFAULT_BENCHMARKS_PATH,
    min_gpus: int = MIN_GPUS,
    min_cpus: int = MIN_CPUS,
) -> dict:
    """Validate the benchmark dataset. Returns a summary or raises ValueError."""
    rows = load_rows(path)

    problems: list[str] = []
    seen: set[tuple[str, str]] = set()
    part_types: dict[str, str] = {}
    gpu_scores: dict[str, set[str]] = {}
    cpu_scores: dict[str, set[str]] = {}

    for line_no, row in enumerate(rows, start=2):
        part_id = (row.get("part_id") or "").strip()
        part_type = (row.get("part_type") or "").strip().upper()
        benchmark = (row.get("benchmark") or "").strip()
        score_raw = (row.get("score") or "").strip()
        source_url = (row.get("source_url") or "").strip()
        as_of = (row.get("as_of") or "").strip()
        notes = (row.get("notes") or "").strip()

        if not part_id:
            problems.append(f"line {line_no}: empty part_id")
        if part_type not in PART_TYPES:
            problems.append(f"line {line_no} ({part_id}): invalid part_type {part_type!r}")
        if not benchmark:
            problems.append(f"line {line_no} ({part_id}): empty benchmark")
        try:
            score = float(score_raw)
        except ValueError:
            problems.append(f"line {line_no} ({part_id}): score {score_raw!r} is not a number")
            score = None
        if score is not None and (not math.isfinite(score) or score <= 0):
            problems.append(f"line {line_no} ({part_id}): score must be positive, got {score_raw!r}")
        if not _is_http_url(source_url):
            problems.append(f"line {line_no} ({part_id}): source_url must start with http:// or https://")
        if not _is_iso_date(as_of):
            problems.append(f"line {line_no} ({part_id}): as_of must be YYYY-MM-DD, got {as_of!r}")
        if not notes:
            problems.append(f"line {line_no} ({part_id}): notes (methodology note) is empty")

        if part_id and benchmark:
            key = (part_id, benchmark)
            if key in seen:
                problems.append(f"line {line_no}: duplicate part_id/benchmark {key}")
            seen.add(key)

        if part_id and part_type:
            previous = part_types.get(part_id)
            if previous is not None and previous != part_type:
                problems.append(f"line {line_no} ({part_id}): part_type {part_type} != earlier {previous}")
            part_types[part_id] = part_type

        if part_type == "GPU" and part_id:
            gpu_scores.setdefault(part_id, set()).add(benchmark)
        elif part_type == "CPU" and part_id:
            cpu_scores.setdefault(part_id, set()).add(benchmark)

    complete_gpus = [
        pid for pid, benches in gpu_scores.items()
        if all(b in benches for b in GPU_RESOLUTION_BENCHMARKS.values())
    ]
    complete_cpus = [
        pid for pid, benches in cpu_scores.items()
        if "gaming_composite" in benches
    ]

    if len(complete_gpus) < min_gpus:
        problems.append(
            f"need at least {min_gpus} GPUs with 1080p, 1440p and 4K scores; found {len(complete_gpus)}"
        )
    if len(complete_cpus) < min_cpus:
        problems.append(
            f"need at least {min_cpus} CPUs with gaming_composite; found {len(complete_cpus)}"
        )

    if problems:
        raise ValueError("Invalid benchmark data:\n" + "\n".join(problems))

    return {
        "rows": len(rows),
        "gpus": len(gpu_scores),
        "cpus": len(cpu_scores),
        "gpus_with_all_resolutions": len(complete_gpus),
        "cpus_with_gaming_score": len(complete_cpus),
        "resolutions": list(GPU_RESOLUTION_BENCHMARKS.values()),
    }


def load_benchmark_table(path: Path = DEFAULT_BENCHMARKS_PATH) -> dict:
    """Validate and return part_id -> benchmark -> row details."""
    validate_benchmarks(path)
    table: dict[str, dict[str, dict]] = {}
    for row in load_rows(path):
        part_id = row["part_id"].strip()
        benchmark = row["benchmark"].strip()
        table.setdefault(part_id, {})[benchmark] = {
            "part_type": row["part_type"].strip().upper(),
            "score": float(row["score"]),
            "source_url": row["source_url"].strip(),
            "as_of": row["as_of"].strip(),
            "notes": row["notes"].strip(),
        }
    return table


def get_gaming_score(
    part_id: str,
    resolution: str = "1440p",
    path: Path = DEFAULT_BENCHMARKS_PATH,
) -> Optional[float]:
    """Return the gaming score for a part at a resolution, or None if absent.

    CPUs use gaming_composite. GPUs use gaming_1080p, gaming_1440p or gaming_4k.
    The GPU gaming_composite row is accepted as a 1440p fallback for old data.
    Missing scores are never imputed.
    """
    table = load_benchmark_table(path)
    scores = table.get(part_id)
    if not scores:
        return None
    part_type = next(iter(scores.values()))["part_type"]
    if part_type == "CPU":
        entry = scores.get("gaming_composite")
        return entry["score"] if entry else None
    key = resolution.strip().lower()
    benchmark = GPU_RESOLUTION_BENCHMARKS.get(key)
    if benchmark is None:
        raise ValueError(f"Unknown resolution: {resolution}")
    entry = scores.get(benchmark)
    if entry is None and benchmark == "gaming_1440p":
        entry = scores.get("gaming_composite")
    return entry["score"] if entry else None


def top_gpus(
    limit: int = 5,
    resolution: str = "1440p",
    path: Path = DEFAULT_BENCHMARKS_PATH,
) -> list[tuple[str, float]]:
    """Return the highest-scoring GPUs at a resolution."""
    key = resolution.strip().lower()
    if key not in GPU_RESOLUTION_BENCHMARKS:
        raise ValueError(f"Unknown resolution: {resolution}")
    benchmark = GPU_RESOLUTION_BENCHMARKS[key]
    table = load_benchmark_table(path)
    scored = []
    for part_id, scores in table.items():
        entry = scores.get(benchmark)
        if entry and entry["part_type"] == "GPU":
            scored.append((part_id, entry["score"]))
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored[:limit]
