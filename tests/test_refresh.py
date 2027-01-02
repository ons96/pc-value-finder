"""Tests for the daily refresh pipeline and workflow definition."""

import csv
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from pcvalue.recommend import DEFAULT_DATA_DIR
from pcvalue.refresh import (
    compute_price_changes,
    load_previous_snapshot,
    run_refresh,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run(tmp_path, as_of="2027-01-01", **overrides):
    kwargs = dict(
        out_dir=tmp_path / "out",
        snapshots_dir=tmp_path / "data" / "snapshots",
        data_dir=tmp_path / "data",
        as_of=as_of,
        env={},
        limit=3,
    )
    kwargs.update(overrides)
    return run_refresh(**kwargs)


def _copy_data(tmp_path):
    shutil.copytree(DEFAULT_DATA_DIR, tmp_path / "data")


def test_refresh_writes_snapshot_coverage_and_page(tmp_path):
    _copy_data(tmp_path)
    summary = _run(tmp_path, as_of="2027-01-01")

    out = tmp_path / "out"
    snapshot = tmp_path / "data" / "snapshots" / "2027-01-01.json"
    assert snapshot.exists()
    assert (out / "index.html").exists()
    assert (out / "coverage.json").exists()
    assert (out / "builds.csv").exists()
    assert (out / "pcvalue.sqlite").exists()

    coverage = json.loads((out / "coverage.json").read_text(encoding="utf-8"))
    sources = coverage["sources"]
    assert sources["seed"]["status"] == "ok"
    assert sources["seed"]["rows"] > 0
    assert sources["manual_csv"]["status"] == "skipped"
    assert sources["ebay"]["status"] == "skipped"
    assert sources["ebay"]["reason"] == "missing credentials"
    assert sources["reddit"]["status"] == "skipped"
    assert sources["reddit"]["reason"] == "missing credentials"
    assert coverage["failures"] == []

    snap = json.loads(snapshot.read_text(encoding="utf-8"))
    assert snap["as_of"] == "2027-01-01"
    assert "cpu_amd_ryzen_7_7700x" in snap["prices"]
    assert set(snap["top_builds"]) == {"new", "used", "any"}
    assert summary["price_changes"]["compared_to"] is None

    html = (out / "index.html").read_text(encoding="utf-8")
    assert "Cheapest TCO that meets target" in html
    assert "Best value builds" in html
    assert "Price changes" in html
    assert "No previous snapshot yet" in html

    conn = sqlite3.connect(out / "pcvalue.sqlite")
    count = conn.execute("SELECT COUNT(*) FROM builds").fetchone()[0]
    conn.close()
    assert count > 0
    with open(out / "builds.csv", newline="", encoding="utf-8") as f:
        assert next(csv.DictReader(f))


def test_refresh_second_day_reports_price_drops_and_rises(tmp_path):
    _copy_data(tmp_path)
    _run(tmp_path, as_of="2027-01-01")

    manual = tmp_path / "manual_prices.csv"
    manual.write_text(
        "part_id,condition,price,as_of\n"
        "cpu_amd_ryzen_7_7700x,new,350,2027-01-02\n"
        "gpu_nvidia_rtx_4070,new,650,2027-01-02\n",
        encoding="utf-8",
    )
    summary = _run(tmp_path, as_of="2027-01-02", prices_csv=manual)

    changes = summary["price_changes"]
    assert changes["compared_to"] == "2027-01-01"
    assert changes["drops"][0]["part_id"] == "cpu_amd_ryzen_7_7700x"
    assert changes["drops"][0]["from"] == 400.0
    assert changes["drops"][0]["to"] == 350.0
    assert changes["drops"][0]["pct"] == -12.5
    assert changes["rises"][0]["part_id"] == "gpu_nvidia_rtx_4070"
    assert changes["rises"][0]["from"] == 600.0
    assert changes["rises"][0]["to"] == 650.0

    coverage = json.loads((tmp_path / "out" / "coverage.json").read_text(encoding="utf-8"))
    assert coverage["sources"]["manual_csv"]["status"] == "ok"
    assert coverage["sources"]["manual_csv"]["rows"] == 2

    html = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert "Biggest drops" in html
    assert "cpu_amd_ryzen_7_7700x" in html
    assert "-12.50%" in html
    assert "Compared with snapshot 2027-01-01" in html

    snapshot = json.loads(
        (tmp_path / "data" / "snapshots" / "2027-01-02.json").read_text(encoding="utf-8")
    )
    assert snapshot["prices"]["cpu_amd_ryzen_7_7700x"]["new"] == 350.0
    assert snapshot["price_changes"]["compared_to"] == "2027-01-01"


def test_manual_prices_change_build_costs(tmp_path):
    _copy_data(tmp_path)
    first = _run(tmp_path, as_of="2027-01-01")
    snap1 = json.loads(Path(first["snapshot_path"]).read_text(encoding="utf-8"))

    manual = tmp_path / "manual_prices.csv"
    manual.write_text(
        "part_id,condition,price,as_of\n"
        "cpu_amd_ryzen_7_7700x,new,100,2027-01-02\n"
        "cpu_intel_i5_13600k,new,100,2027-01-02\n"
        "cpu_amd_ryzen_5_7600x,new,100,2027-01-02\n"
        "cpu_intel_i5_12400f,new,100,2027-01-02\n"
        "gpu_nvidia_rtx_4070,new,400,2027-01-02\n"
        "gpu_amd_rx_7800_xt,new,400,2027-01-02\n"
        "gpu_nvidia_rtx_4060,new,200,2027-01-02\n"
        "gpu_amd_rx_7600,new,200,2027-01-02\n"
        "ssd_nvme_2tb,new,80,2027-01-02\n"
        "ssd_nvme_1tb,new,80,2027-01-02\n",
        encoding="utf-8",
    )
    second = _run(tmp_path, as_of="2027-01-02", prices_csv=manual)
    snap2 = json.loads(Path(second["snapshot_path"]).read_text(encoding="utf-8"))

    top1 = snap1["top_builds"]["new"][0]["purchase_cost_cad"]
    top2 = snap2["top_builds"]["new"][0]["purchase_cost_cad"]
    assert top2 < top1


def test_invalid_manual_csv_fails_visibly_without_secrets(tmp_path, capsys):
    _copy_data(tmp_path)
    manual = tmp_path / "bad.csv"
    manual.write_text("part_id,condition,price\ncpu_amd_ryzen_7_7700x,new,abc\n", encoding="utf-8")
    secret = "do-not-print-this-secret"
    with pytest.raises(SystemExit) as exc:
        _run(
            tmp_path,
            prices_csv=manual,
            env={"EBAY_CLIENT_ID": secret, "EBAY_CLIENT_SECRET": secret},
        )
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert "Refresh failed" in captured.out
    assert secret not in captured.out
    assert secret not in captured.err

    coverage = json.loads((tmp_path / "out" / "coverage.json").read_text(encoding="utf-8"))
    assert coverage["sources"]["manual_csv"]["status"] == "error"
    assert coverage["failures"]
    assert secret not in json.dumps(coverage)


def test_present_credentials_are_not_logged_or_embedded(tmp_path):
    _copy_data(tmp_path)
    secret = "credential-value-123"
    summary = _run(
        tmp_path,
        env={
            "EBAY_CLIENT_ID": secret,
            "EBAY_CLIENT_SECRET": secret,
            "REDDIT_CLIENT_ID": secret,
            "REDDIT_CLIENT_SECRET": "other-secret",
        },
    )
    assert summary["sources"]["ebay"]["status"] == "skipped"
    coverage_text = (tmp_path / "out" / "coverage.json").read_text(encoding="utf-8")
    for text in (coverage_text, (tmp_path / "out" / "index.html").read_text(encoding="utf-8")):
        assert secret not in text
        assert "other-secret" not in text


def test_compute_price_changes_handles_missing_previous():
    changes = compute_price_changes({"p": {"new": 10.0}}, None)
    assert changes == {"compared_to": None, "drops": [], "rises": [], "unchanged": 0}


def test_load_previous_snapshot_ignores_same_day(tmp_path):
    snap_dir = tmp_path / "snaps"
    snap_dir.mkdir()
    (snap_dir / "2027-01-01.json").write_text('{"as_of":"2027-01-01"}', encoding="utf-8")
    (snap_dir / "2027-01-02.json").write_text('{"as_of":"2027-01-02"}', encoding="utf-8")
    assert load_previous_snapshot(snap_dir, "2027-01-02")["as_of"] == "2027-01-01"
    assert load_previous_snapshot(snap_dir, "2027-01-01") is None
    assert load_previous_snapshot(snap_dir, "2026-12-31") is None


def test_refresh_cli_runs(tmp_path):
    _copy_data(tmp_path)
    proc = subprocess.run(
        [
            sys.executable, "-m", "pcvalue", "refresh",
            "--out-dir", str(tmp_path / "out"),
            "--snapshots-dir", str(tmp_path / "data" / "snapshots"),
            "--data-dir", str(tmp_path / "data"),
            "--as-of", "2027-01-01",
            "--limit", "2",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Refresh complete for 2027-01-01" in proc.stdout
    assert "source ebay: skipped" in proc.stdout
    assert (tmp_path / "out" / "index.html").exists()


def test_solve_subcommand_still_works(tmp_path):
    proc = subprocess.run(
        [sys.executable, "-m", "pcvalue", "solve", "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert "--purpose" in proc.stdout


def test_workflow_definition_has_required_settings():
    workflow_path = REPO_ROOT / ".github" / "workflows" / "refresh.yml"
    assert workflow_path.exists()
    text = workflow_path.read_text(encoding="utf-8")
    assert "schedule:" in text
    assert "cron:" in text
    assert "workflow_dispatch:" in text
    assert "timeout-minutes: 20" in text
    assert "cache: pip" in text
    assert "contents: write" in text
    assert "python -m pcvalue refresh" in text
    assert "data/snapshots" in text
    assert "--out-dir out" in text
    assert "[skip ci]" in text
    assert "github.actor != 'github-actions[bot]'" in text
    assert "EBAY_CLIENT_ID: ${{ secrets.EBAY_CLIENT_ID }}" in text
    # No push trigger, so the job's own commit cannot re-trigger it.
    assert "push:" not in text

    try:
        import yaml
    except ImportError:
        return
    parsed = yaml.safe_load(text)
    assert set(parsed[True].keys()) >= {"schedule", "workflow_dispatch"}
    assert len(parsed["jobs"]) == 1
    job = parsed["jobs"]["refresh"]
    assert job["timeout-minutes"] <= 20
