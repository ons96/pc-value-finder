"""Tests for the curated gaming benchmark dataset and its loader."""

import csv
from pathlib import Path

import pytest

from pcvalue.benchmarks import (
    DEFAULT_BENCHMARKS_PATH,
    GPU_RESOLUTION_BENCHMARKS,
    REQUIRED_COLUMNS,
    get_gaming_score,
    load_benchmark_table,
    load_rows,
    top_gpus,
    validate_benchmarks,
)
from pcvalue.compat import get_cpu_gaming_score, get_gpu_gaming_score, load_benchmarks


def _write_csv(path: Path, rows: list[dict], columns=REQUIRED_COLUMNS) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(columns))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in columns if key in row})


def _row(part_id, part_type, benchmark, score="50", url="https://example.com/review",
         as_of="2024-11-01", notes="test note"):
    return {
        "part_id": part_id,
        "part_type": part_type,
        "benchmark": benchmark,
        "score": score,
        "source_url": url,
        "as_of": as_of,
        "notes": notes,
    }


def _valid_min_rows():
    rows = []
    for i in range(15):
        for benchmark in GPU_RESOLUTION_BENCHMARKS.values():
            rows.append(_row(f"gpu_{i}", "GPU", benchmark, score=str(100 - i)))
    for i in range(15):
        rows.append(_row(f"cpu_{i}", "CPU", "gaming_composite", score=str(100 - i)))
    return rows


def test_dataset_has_required_columns():
    with open(DEFAULT_BENCHMARKS_PATH, newline="", encoding="utf-8") as f:
        fieldnames = csv.DictReader(f).fieldnames
    for column in REQUIRED_COLUMNS:
        assert column in fieldnames


def test_dataset_meets_coverage_requirements():
    summary = validate_benchmarks()
    assert summary["gpus"] >= 15
    assert summary["cpus"] >= 15
    assert summary["gpus_with_all_resolutions"] >= 15
    assert summary["cpus_with_gaming_score"] >= 15
    assert summary["rows"] == len(load_rows())


def test_every_row_has_provenance_and_positive_score():
    for row in load_rows():
        assert row["part_id"]
        assert row["part_type"] in ("CPU", "GPU")
        assert row["benchmark"]
        assert float(row["score"]) > 0
        assert row["source_url"].startswith(("http://", "https://"))
        assert row["as_of"]
        assert row["notes"].strip()


def test_no_duplicate_part_and_benchmark_ids():
    keys = [(row["part_id"], row["benchmark"]) for row in load_rows()]
    assert len(keys) == len(set(keys))


def test_gpus_span_budget_to_high_end():
    table = load_benchmark_table()
    gpu_1440p = {
        pid: scores["gaming_1440p"]["score"]
        for pid, scores in table.items()
        if "gaming_1440p" in scores and scores["gaming_1440p"]["part_type"] == "GPU"
    }
    assert max(gpu_1440p.values()) >= 90
    assert min(gpu_1440p.values()) <= 35


def test_existing_compat_scores_unchanged():
    benchmarks = load_benchmarks()
    assert get_gpu_gaming_score("gpu_nvidia_rtx_4070", benchmarks) == 75
    assert get_gpu_gaming_score("gpu_amd_rx_7800_xt", benchmarks) == 78
    assert get_cpu_gaming_score("cpu_amd_ryzen_7_7700x", benchmarks) == 85
    assert get_cpu_gaming_score("cpu_intel_i5_13600k", benchmarks) == 90
    assert get_cpu_gaming_score("cpu_amd_ryzen_5_7600x", benchmarks) == 78
    assert get_cpu_gaming_score("cpu_intel_i5_12400f", benchmarks) == 68


def test_get_gaming_score_by_resolution():
    assert get_gaming_score("gpu_nvidia_rtx_4090", "1080p") == 100
    assert get_gaming_score("gpu_nvidia_rtx_4090", "4k") == 100
    assert get_gaming_score("gpu_nvidia_rtx_4060", "4k") == 47
    assert get_gaming_score("cpu_amd_ryzen_7_7700x", "1440p") == 85
    assert get_gaming_score("part_that_does_not_exist", "1440p") is None
    with pytest.raises(ValueError):
        get_gaming_score("gpu_nvidia_rtx_4060", "8k")


def test_top_gpus_sorted_descending():
    top = top_gpus(5, "1440p")
    assert len(top) == 5
    assert top[0] == ("gpu_nvidia_rtx_4090", 100.0)
    scores = [score for _, score in top]
    assert scores == sorted(scores, reverse=True)


def test_validation_rejects_missing_required_column(tmp_path):
    path = tmp_path / "bad.csv"
    rows = _valid_min_rows()
    _write_csv(path, rows, columns=[c for c in REQUIRED_COLUMNS if c != "source_url"])
    with pytest.raises(ValueError, match="missing required columns"):
        validate_benchmarks(path)


def test_validation_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "dup.csv"
    rows = _valid_min_rows()
    rows.append(dict(rows[0]))
    _write_csv(path, rows)
    with pytest.raises(ValueError, match="duplicate"):
        validate_benchmarks(path)


@pytest.mark.parametrize("bad_score", ["0", "-10", "abc", "nan"])
def test_validation_rejects_bad_scores(tmp_path, bad_score):
    path = tmp_path / "bad_score.csv"
    rows = _valid_min_rows()
    rows[0]["score"] = bad_score
    _write_csv(path, rows)
    with pytest.raises(ValueError):
        validate_benchmarks(path)


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_url", ""),
        ("source_url", "ftp://example.com/x"),
        ("as_of", "2024/11/01"),
        ("notes", ""),
    ],
)
def test_validation_rejects_missing_provenance(tmp_path, field, value):
    path = tmp_path / "bad_prov.csv"
    rows = _valid_min_rows()
    rows[0][field] = value
    _write_csv(path, rows)
    with pytest.raises(ValueError):
        validate_benchmarks(path)


def test_validation_rejects_missing_resolution_and_small_dataset(tmp_path):
    path = tmp_path / "small.csv"
    rows = _valid_min_rows()
    # Drop all 4K rows.
    rows = [r for r in rows if r["benchmark"] != "gaming_4k"]
    _write_csv(path, rows)
    with pytest.raises(ValueError) as exc:
        validate_benchmarks(path)
    assert "4K" in str(exc.value)

    path2 = tmp_path / "few.csv"
    _write_csv(path2, _valid_min_rows()[:9])
    with pytest.raises(ValueError):
        validate_benchmarks(path2)


def test_valid_fixture_passes(tmp_path):
    path = tmp_path / "ok.csv"
    _write_csv(path, _valid_min_rows())
    summary = validate_benchmarks(path)
    assert summary["gpus"] == 15
    assert summary["cpus"] == 15
