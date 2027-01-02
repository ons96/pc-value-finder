"""Regression tests for solver correctness fixes (workstream E)."""

import csv
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from pcvalue.compat import (
    Build,
    Part,
    compute_upgrade_headroom,
    load_benchmarks,
    load_parts,
)
from pcvalue.score import (
    get_part_price,
    mark_pareto_frontier,
    score_build,
)
from pcvalue.solve import solve
from pcvalue.tco import load_part_power


def _solve_kwargs(**overrides):
    kwargs = dict(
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
    kwargs.update(overrides)
    return kwargs


def _sample_build():
    parts = load_parts()
    return Build(
        parts["cpu_amd_ryzen_7_7700x"],
        parts["gpu_nvidia_rtx_4070"],
        parts["mb_amd_b650"],
        parts["ram_ddr5_32gb_6000"],
        parts["ssd_nvme_2tb"],
        parts["psu_850w_gold"],
        parts["case_mid_atx"],
        parts["cooler_air_tower"],
        [parts["fan_case_120mm"], parts["fan_case_120mm"]],
    )


def test_get_part_price_any_picks_cheapest_condition():
    parts = load_parts()
    cpu = parts["cpu_amd_ryzen_7_7700x"]
    price = get_part_price(cpu, "any")
    # Seed used price (320) is cheaper than new (400).
    assert price.condition == "used"
    assert price.price == 320


def test_get_part_price_any_falls_back_when_used_missing():
    part = Part(
        part_id="cpu_only_new", part_type="CPU", manufacturer="Test", model="NewOnly",
        socket="AM5", chipset=None, form_factor=None, memory_type=None,
        max_memory_gb=None, memory_slots=None, memory_channels=None,
        max_memory_speed=None, tdp_w=65, has_stock_cooler=True,
        cooler_height_mm=None, gpu_length_mm=None, vram_gb=None,
        psu_wattage=None, psu_efficiency_tier=None, psu_connectors=None,
        storage_interface=None, storage_capacity_gb=None,
        case_max_gpu_length_mm=None, case_max_cooler_height_mm=None,
        case_form_factors=None, price_new_cad=200, price_used_cad=None,
        source_url="https://example.com", as_of="2024-11-01",
    )
    price = get_part_price(part, "any")
    assert price.condition == "new"
    assert price.price == 200


def test_pareto_dominates_equal_performance_at_higher_cost():
    benchmarks = load_benchmarks()
    build = _sample_build()

    def make(perf, cost):
        scored = score_build(build, benchmarks, "new")
        scored.performance_score = perf
        scored.purchase_cost_cad = cost
        return scored

    cheap_equal = make(75, 1000)
    expensive_equal = make(75, 1500)
    same_cost_lower = make(60, 1000)
    mark_pareto_frontier([expensive_equal, same_cost_lower, cheap_equal], "CAD")

    assert cheap_equal.is_pareto is True
    assert expensive_equal.is_pareto is False
    assert same_cost_lower.is_pareto is False


def test_pareto_keeps_exact_ties():
    benchmarks = load_benchmarks()
    build = _sample_build()
    a = score_build(build, benchmarks, "new")
    b = score_build(build, benchmarks, "new")
    for scored in (a, b):
        scored.performance_score = 70
        scored.purchase_cost_cad = 1200
    mark_pareto_frontier([a, b], "CAD")
    assert a.is_pareto is True
    assert b.is_pareto is True


def test_upgrade_headroom_counts_ram_kit_sticks():
    parts = load_parts()
    part_power = load_part_power()
    cpu = parts["cpu_amd_ryzen_7_7700x"]
    gpu = parts["gpu_nvidia_rtx_4070"]
    mb = parts["mb_amd_b650"]  # 4 DIMM slots
    storage = parts["ssd_nvme_2tb"]
    psu = parts["psu_850w_gold"]
    case = parts["case_mid_atx"]
    cooler = parts["cooler_air_tower"]
    fan = parts["fan_case_120mm"]

    kit = parts["ram_ddr5_32gb_6000"]  # 2 sticks
    single = parts["ram_ddr5_16gb_6000"]  # 1 stick
    build_kit = Build(cpu, gpu, mb, kit, storage, psu, case, cooler, [fan, fan])
    build_single = Build(cpu, gpu, mb, single, storage, psu, case, cooler, [fan, fan])

    assert compute_upgrade_headroom(build_kit, parts, part_power)["free_ram_slots"] == 2
    assert compute_upgrade_headroom(build_single, parts, part_power)["free_ram_slots"] == 3


def test_solve_populates_upgrade_headroom(tmp_path):
    ranked = solve(**_solve_kwargs(out_dir=tmp_path / "out"))
    assert len(ranked) > 0
    headroom = ranked[0].upgrade_headroom
    for key in ("cpu_upgrades", "free_ram_slots", "max_ram_gb", "free_m2_slots", "psu_headroom_w"):
        assert key in headroom

    with open(tmp_path / "out" / "builds.csv", newline="", encoding="utf-8") as f:
        row = next(csv.DictReader(f))
    assert json.loads(row["upgrade_headroom"]) != {}


def test_csv_header_matches_spec(tmp_path):
    solve(**_solve_kwargs(out_dir=tmp_path / "out"))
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
        "knock_ons", "upgrade_headroom", "is_pareto",
    ]
    with open(tmp_path / "out" / "builds.csv", newline="", encoding="utf-8") as f:
        assert csv.DictReader(f).fieldnames == expected_columns


def test_solve_condition_any_uses_cheapest_price(tmp_path):
    ranked_any = solve(**_solve_kwargs(condition="any", out_dir=tmp_path / "out_any"))
    ranked_new = solve(**_solve_kwargs(condition="new", out_dir=tmp_path / "out_new"))
    assert len(ranked_any) > 0
    for b in ranked_any:
        assert b.condition_mix == "mixed"
    assert min(b.purchase_cost_cad for b in ranked_any) < min(
        b.purchase_cost_cad for b in ranked_new
    )

    conn = sqlite3.connect(tmp_path / "out_any" / "pcvalue.sqlite")
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT condition FROM build_parts")
    conditions = {row[0] for row in cursor.fetchall()}
    conn.close()
    assert conditions == {"used"}


def test_solve_direct_thresholds_filter_builds(tmp_path):
    kwargs = _solve_kwargs(
        purpose="direct",
        game=None,
        resolution=None,
        settings=None,
        fps=None,
        out_dir=tmp_path / "out",
    )
    ranked = solve(**kwargs, min_gpu_score=70, min_vram_gb=12)
    assert len(ranked) > 0
    passing = [b for b in ranked if b.meets_target]
    assert len(passing) > 0
    for b in passing:
        assert b.failed_requirements == []
    failing = [b for b in ranked if not b.meets_target]
    assert any(
        any(name.startswith("gpu_score:") for name in b.failed_requirements)
        for b in failing
    )

    # Direct purpose with no thresholds is an absent target, not a free pass.
    all_builds = solve(**kwargs)
    assert all(b.meets_target is False for b in all_builds)


def test_solve_sqlite_rerun_is_idempotent(tmp_path):
    out_dir = tmp_path / "out"
    ranked = solve(**_solve_kwargs(out_dir=out_dir))
    solve(**_solve_kwargs(out_dir=out_dir))

    conn = sqlite3.connect(out_dir / "pcvalue.sqlite")
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM builds")
    build_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM build_parts")
    part_count = cursor.fetchone()[0]
    conn.close()

    assert build_count == len(ranked)
    expected_parts = sum(len(b.build.get_all_parts()) for b in ranked)
    assert part_count == expected_parts


def test_python_m_pcvalue_help():
    repo_root = Path(__file__).resolve().parent.parent
    result = subprocess.run(
        [sys.executable, "-m", "pcvalue", "--help"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "--purpose" in result.stdout
    assert "--min-gpu-score" in result.stdout
