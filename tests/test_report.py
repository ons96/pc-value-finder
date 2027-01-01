"""Tests for the static HTML report renderer."""

from pcvalue.recommend import recommend
from pcvalue.report import render_leaderboard_html, write_html


def _views():
    new = recommend(limit=3, max_per_category=2, condition="new", **{
        "purpose": "gaming-1440p", "game": "Cyberpunk 2077",
        "resolution": "1440p", "settings": "high", "fps": 60,
    })
    used = recommend(limit=3, max_per_category=2, condition="used", **{
        "purpose": "gaming-1440p", "game": "Cyberpunk 2077",
        "resolution": "1440p", "settings": "high", "fps": 60,
    })
    return {"new": new["builds"], "used": used["builds"]}, new["assumptions"], new["target"]["description"]


def test_render_contains_required_sections_and_controls():
    views, assumptions, target = _views()
    html = render_leaderboard_html(
        views,
        assumptions,
        coverage={
            "seed": {"status": "ok", "rows": 27, "as_of": "2024-11-01"},
            "ebay": {"status": "skipped", "rows": 0, "reason": "missing credentials"},
        },
        price_changes={
            "compared_to": "2026-12-31",
            "drops": [
                {"part_id": "cpu_amd_ryzen_7_7700x", "condition": "new",
                 "from": 400.0, "to": 350.0, "change": -50.0, "pct": -12.5},
            ],
            "rises": [
                {"part_id": "gpu_nvidia_rtx_4070", "condition": "new",
                 "from": 600.0, "to": 650.0, "change": 50.0, "pct": 8.33},
            ],
            "unchanged": 20,
        },
        target_description=target,
        as_of="2027-01-01",
        limit=3,
    )
    for text in (
        "PC Value Finder leaderboard",
        "As of 2027-01-01",
        "Assumptions",
        "Price changes",
        "Biggest drops",
        "Biggest rises",
        "Cheapest TCO that meets target",
        "Best value builds",
        "All builds (filter by budget and condition)",
        "Data sources",
        "cpu_amd_ryzen_7_7700x",
        "gpu_nvidia_rtx_4070",
        "missing credentials",
        "budget-input",
        "data-condition",
        "No external scripts or CDN assets",
        "https://www.oeb.ca/rates-and-your-bill/electricity-rates",
    ):
        assert text in html, text
    # No external assets: inline style/script only.
    assert "<script src" not in html
    assert "<link " not in html


def test_render_without_previous_snapshot_notes_it():
    views, assumptions, target = _views()
    html = render_leaderboard_html(
        views, assumptions, coverage=None, price_changes=None,
        target_description=target, as_of="2027-01-01", limit=2,
    )
    assert "No previous snapshot yet" in html
    assert "seed parts table" in html


def test_render_escapes_values():
    build = {
        "condition_mix": "new",
        "cpu_id": "<script>alert(1)</script>",
        "gpu_id": "gpu",
        "meets_target": True,
        "failed_requirements": [],
        "purchase_cost_cad": 1000.0,
        "net_tco_cad": 900.0,
        "performance_score": 70.0,
        "value_score": 0.07,
        "tco_value_score": 0.08,
        "is_pareto": True,
        "upgrade_notes": [],
    }
    html = render_leaderboard_html(
        {"new": [build]}, {"region": "toronto", "country": "CA", "currency": "CAD"},
        target_description="test", as_of="2027-01-01",
    )
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_write_html_creates_parent(tmp_path):
    path = tmp_path / "nested" / "index.html"
    write_html(path, "<html>ok</html>")
    assert path.read_text(encoding="utf-8") == "<html>ok</html>"
