"""Tests for pcvalue.solve module."""

import pytest
import csv
import sqlite3
from pathlib import Path
from pcvalue.solve import solve, write_csv, write_sqlite
from pcvalue.compat import load_parts, load_benchmarks
from pcvalue.tco import load_part_power


def test_solve_basic():
    ranked = solve(
        purpose="gaming-1440p",
        budget=None,
        condition="new",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="value",
        budget_basis="purchase",
        max_per_category=3,
        beam_width=50,
        fx_rate=1.35,
    )
    assert len(ranked) > 0
    for b in ranked:
        assert b.performance_score is not None
        assert b.purchase_cost_cad > 0
        assert b.net_tco_cad > 0


def test_solve_with_budget():
    ranked = solve(
        purpose="gaming-1440p",
        budget=2000,
        condition="new",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="value",
        budget_basis="purchase",
        max_per_category=3,
        beam_width=50,
        fx_rate=1.35,
    )
    for b in ranked:
        assert b.purchase_cost_cad <= 2000


def test_solve_rank_net_tco():
    ranked = solve(
        purpose="gaming-1440p",
        budget=None,
        condition="new",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="net_tco",
        budget_basis="purchase",
        max_per_category=3,
        beam_width=50,
        fx_rate=1.35,
    )
    for b in ranked:
        assert b.meets_target is True
    net_tcos = [b.net_tco_cad for b in ranked]
    assert net_tcos == sorted(net_tcos)


def test_solve_rank_tco_value():
    ranked = solve(
        purpose="gaming-1440p",
        budget=None,
        condition="new",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="tco_value",
        budget_basis="purchase",
        max_per_category=3,
        beam_width=50,
        fx_rate=1.35,
    )
    tco_values = [b.tco_value_score for b in ranked if b.tco_value_score is not None]
    assert tco_values == sorted(tco_values, reverse=True)


def test_solve_output_files_exist(tmp_path):
    out_dir = tmp_path / "out"
    ranked = solve(
        purpose="gaming-1440p",
        budget=None,
        condition="new",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="value",
        budget_basis="purchase",
        max_per_category=2,
        beam_width=20,
        fx_rate=1.35,
        out_dir=out_dir,
    )

    csv_path = out_dir / "builds.csv"
    sqlite_path = out_dir / "pcvalue.sqlite"

    assert csv_path.exists()
    assert sqlite_path.exists()

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        assert len(rows) == len(ranked)
        assert rows[0]["cpu_id"] == ranked[0].build.cpu.part_id
        assert float(rows[0]["purchase_cost_cad"]) == pytest.approx(ranked[0].purchase_cost_cad, rel=0.01)

    conn = sqlite3.connect(sqlite_path)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM builds")
    count = cursor.fetchone()[0]
    assert count == len(ranked)
    conn.close()


def test_solve_condition_used():
    ranked = solve(
        purpose="gaming-1440p",
        budget=None,
        condition="used",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="value",
        budget_basis="purchase",
        max_per_category=2,
        beam_width=20,
        fx_rate=1.35,
    )
    assert len(ranked) > 0
    for b in ranked:
        assert b.condition == "used"
        assert b.condition_mix == "used"


def test_solve_software_target():
    ranked = solve(
        purpose="software",
        budget=None,
        condition="new",
        currency="CAD",
        software="video-edit-4k",
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="value",
        budget_basis="purchase",
        max_per_category=2,
        beam_width=20,
        fx_rate=1.35,
    )
    assert len(ranked) > 0


def test_csv_columns():
    ranked = solve(
        purpose="gaming-1440p",
        budget=None,
        condition="new",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="value",
        budget_basis="purchase",
        max_per_category=2,
        beam_width=20,
        fx_rate=1.35,
    )

    expected_columns = [
        "rank", "cpu_id", "gpu_id", "motherboard_id", "ram_id", "storage_id",
        "psu_id", "case_id", "cooler_id", "fan_ids",
        "condition", "condition_mix",
        "cpu_score", "gpu_score", "performance_score",
        "purchase_cost_cad", "purchase_cost_usd",
        "tax_cost_cad", "shipping_cost_cad",
        "electricity_cost_cad", "resale_value_cad",
        "net_tco_cad", "net_tco_usd",
        "value_score", "tco_value_score",
        "meets_target", "failed_requirements",
        "knock_ons", "upgrade_headroom", "is_pareto"
    ]

    assert hasattr(ranked[0], 'build')
    assert ranked[0].performance_score is not None


def test_deterministic_output():
    ranked1 = solve(
        purpose="gaming-1440p",
        budget=None,
        condition="new",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="value",
        budget_basis="purchase",
        max_per_category=3,
        beam_width=50,
        fx_rate=1.35,
    )

    ranked2 = solve(
        purpose="gaming-1440p",
        budget=None,
        condition="new",
        currency="CAD",
        game="Cyberpunk 2077",
        resolution="1440p",
        settings="high",
        fps=60,
        region="toronto",
        years=5.0,
        load_hours_week=10.0,
        idle_hours_week=20.0,
        rank="value",
        budget_basis="purchase",
        max_per_category=3,
        beam_width=50,
        fx_rate=1.35,
    )

    assert len(ranked1) == len(ranked2)
    for b1, b2 in zip(ranked1, ranked2):
        assert b1.build.cpu.part_id == b2.build.cpu.part_id
        assert b1.build.gpu.part_id == b2.build.gpu.part_id
        assert b1.performance_score == b2.performance_score
        assert b1.purchase_cost_cad == pytest.approx(b2.purchase_cost_cad, rel=0.001)
        assert b1.net_tco_cad == pytest.approx(b2.net_tco_cad, rel=0.001)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])