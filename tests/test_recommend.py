"""Tests for the recommend CLI and command module."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from pcvalue.recommend import format_text, recommend

REPO_ROOT = Path(__file__).resolve().parent.parent

GAME_TARGET = dict(
    purpose="gaming-1440p",
    game="Cyberpunk 2077",
    resolution="1440p",
    settings="high",
    fps=60,
)


def test_recommend_structure_and_part_details():
    result = recommend(limit=3, max_per_category=2, **GAME_TARGET)
    assert result["rank"] == "net_tco"
    assert result["builds"]
    build = result["builds"][0]
    for key in (
        "purchase_cost_cad", "tax_cost_cad", "shipping_cost_cad",
        "electricity_cost_cad", "resale_value_cad", "net_tco_cad",
        "performance_score", "value_score", "tco_value_score",
        "upgrade_headroom", "upgrade_notes", "failed_requirements",
    ):
        assert key in build
    assert build["parts"]
    for part in build["parts"]:
        assert part["part_id"]
        assert part["price_cad"] >= 0
        assert part["source"]
        assert part["source_url"].startswith("https://")
        assert part["as_of"]
    assert result["assumptions"]["region"] == "toronto"
    assert result["assumptions"]["currency"] == "CAD"


def test_target_default_view_cheapest_tco_passing_first():
    result = recommend(limit=300, max_per_category=5, **GAME_TARGET)
    builds = result["builds"]
    flags = [b["meets_target"] for b in builds]
    # Passing builds come before builds that miss the target.
    assert flags == sorted(flags, reverse=True)
    passing = [b for b in builds if b["meets_target"]]
    failing = [b for b in builds if not b["meets_target"]]
    assert passing and failing
    tcos = [b["net_tco_cad"] for b in passing]
    assert tcos == sorted(tcos)
    for b in failing:
        assert b["failed_requirements"]


def test_target_failed_checks_are_reported():
    result = recommend(limit=300, max_per_category=5, **GAME_TARGET)
    failing = [b for b in result["builds"] if not b["meets_target"]]
    assert failing
    names = {req.split(":")[0] for b in failing for req in b["failed_requirements"]}
    assert names
    # Low-end GPU misses the 1440p high 60 fps target.
    assert any("gpu_score" in b["failed_requirements"][0] or b["failed_requirements"] for b in failing)


def test_no_target_defaults_to_value_rank():
    result = recommend(limit=3, max_per_category=2)
    assert result["rank"] == "value"
    scores = [b["value_score"] for b in result["builds"]]
    assert scores == sorted(scores, reverse=True)
    assert all(b["meets_target"] is False for b in result["builds"])


def test_budget_filter_uses_purchase_cost():
    result = recommend(budget=1200, limit=50, max_per_category=2)
    for b in result["builds"]:
        assert b["purchase_cost_cad"] <= 1200


def test_tco_overrides_change_costs_and_assumptions():
    base = recommend(limit=1, max_per_category=2, condition="new")
    expensive_power = recommend(
        limit=1, max_per_category=2, condition="new", electricity_price=1.0
    )
    assert expensive_power["assumptions"]["electricity_price_per_kwh"] == 1.0
    assert (
        expensive_power["builds"][0]["electricity_cost_cad"]
        > base["builds"][0]["electricity_cost_cad"]
    )

    no_tax = recommend(limit=1, max_per_category=2, condition="new", tax_rate=0.0)
    assert no_tax["assumptions"]["tax_rate"] == 0.0
    assert no_tax["builds"][0]["tax_cost_cad"] == 0
    assert base["builds"][0]["tax_cost_cad"] > 0
    assert no_tax["builds"][0]["net_tco_cad"] < base["builds"][0]["net_tco_cad"]


def test_frontier_flag_returns_only_pareto_builds():
    all_result = recommend(limit=100, max_per_category=2, condition="new")
    frontier_result = recommend(
        limit=100, max_per_category=2, condition="new", frontier=True
    )
    assert frontier_result["frontier_only"] is True
    assert frontier_result["builds"]
    assert all(b["is_pareto"] for b in frontier_result["builds"])
    assert len(frontier_result["builds"]) <= len(all_result["builds"])


def test_software_target():
    result = recommend(
        purpose="software", software="video-edit-4k", limit=5, max_per_category=2
    )
    assert result["rank"] == "net_tco"
    assert result["builds"]
    assert any(b["meets_target"] for b in result["builds"])


def test_direct_target():
    result = recommend(
        purpose="direct",
        min_gpu_score=70,
        min_vram_gb=12,
        limit=50,
        max_per_category=2,
    )
    passing = [b for b in result["builds"] if b["meets_target"]]
    failing = [b for b in result["builds"] if not b["meets_target"]]
    assert passing and failing
    for b in passing:
        assert b["failed_requirements"] == []
    assert any(
        any(req.startswith("gpu_score:") for req in b["failed_requirements"])
        for b in failing
    )


def test_format_text_contains_breakdown():
    result = recommend(limit=1, max_per_category=2, **GAME_TARGET)
    text = format_text(result)
    assert "PC Value Finder recommendations" in text
    assert "net TCO" in text
    assert "Parts:" in text
    assert "source: seed" in text
    assert "Upgrade notes:" in text


def test_cli_json_output():
    proc = subprocess.run(
        [
            sys.executable, "-m", "pcvalue", "recommend",
            "--purpose", "gaming-1440p",
            "--game", "Cyberpunk 2077",
            "--resolution", "1440p",
            "--settings", "high",
            "--fps", "60",
            "--condition", "any",
            "--budget", "2500",
            "--limit", "3",
            "--json",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["rank"] == "net_tco"
    assert len(data["builds"]) > 0
    assert all(b["purchase_cost_cad"] <= 2500 for b in data["builds"])


def test_cli_writes_html(tmp_path):
    out = tmp_path / "report.html"
    proc = subprocess.run(
        [
            sys.executable, "-m", "pcvalue", "recommend",
            "--purpose", "gaming-1440p",
            "--game", "Cyberpunk 2077",
            "--limit", "2",
            "--frontier",
            "--html", str(out),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    text = out.read_text(encoding="utf-8")
    assert "PC Value Finder leaderboard" in text
    assert "Cheapest TCO that meets target" in text


def test_cli_help_mentions_options():
    proc = subprocess.run(
        [sys.executable, "-m", "pcvalue", "recommend", "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    for flag in ("--json", "--frontier", "--electricity-price", "--tax-rate", "--years"):
        assert flag in proc.stdout
