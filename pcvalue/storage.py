"""Storage helpers: CSV and SQLite for parts, prices, benchmarks, builds."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path
from typing import Iterable

from pcvalue.compat import load_parts, load_benchmarks
from pcvalue.tco import load_regions, load_part_power, PartPrice


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv_rows(path: Path, fieldnames: list[str], rows: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def ensure_sqlite(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(path)


def load_all(data_dir: Path = None) -> dict:
    from pcvalue.config import DEFAULT_DATA_DIR
    dd = data_dir or DEFAULT_DATA_DIR
    return {
        "parts": load_parts(dd),
        "benchmarks": load_benchmarks(dd),
        "regions": load_regions(dd),
        "part_power": load_part_power(dd),
    }
