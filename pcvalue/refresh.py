"""Daily refresh: collect prices, solve, publish leaderboard and snapshot."""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pcvalue.recommend import DEFAULT_DATA_DIR, recommend
from pcvalue.report import render_leaderboard_html, write_html
from pcvalue.solve import solve

DEFAULT_OUT_DIR = Path(__file__).parent.parent / "out"
DEFAULT_SNAPSHOTS_DIR = Path(__file__).parent.parent / "data" / "snapshots"

REQUIRED_PRICE_COLUMNS = ("part_id", "condition", "price")
CREDENTIAL_ENV_VARS = {
    "ebay": ("EBAY_CLIENT_ID", "EBAY_CLIENT_SECRET"),
    "reddit": ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"),
}


def _seed_prices(data_dir: Path) -> tuple[dict, dict]:
    prices: dict[str, dict[str, Optional[float]]] = {}
    as_of = ""
    parts_file = data_dir / "seed" / "parts.csv"
    with open(parts_file, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            new = row.get("price_new_cad", "").strip()
            used = row.get("price_used_cad", "").strip()
            prices[row["part_id"]] = {
                "new": float(new) if new else None,
                "used": float(used) if used else None,
            }
            as_of = max(as_of, row.get("as_of", ""))
    return prices, {"status": "ok", "rows": len(prices), "as_of": as_of}


def _read_manual_prices(path: Path, prices: dict) -> tuple[dict, list[str]]:
    info = {"status": "skipped", "rows": 0, "reason": "no price CSV", "as_of": ""}
    errors: list[str] = []
    if not path.exists():
        return info, errors

    info = {"status": "ok", "rows": 0, "as_of": ""}
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_PRICE_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            info["status"] = "error"
            info["reason"] = "missing columns: " + ", ".join(missing)
            errors.append(f"manual CSV {path}: missing columns {', '.join(missing)}")
            return info, errors
        for line_no, row in enumerate(reader, 2):
            part_id = (row.get("part_id") or "").strip()
            condition = (row.get("condition") or "").strip().lower()
            raw_price = (row.get("price") or "").strip()
            if not part_id or condition not in ("new", "used"):
                errors.append(f"manual CSV {path}:{line_no}: bad part_id or condition")
                continue
            try:
                price = float(raw_price)
            except ValueError:
                errors.append(f"manual CSV {path}:{line_no}: bad price")
                continue
            if price < 0:
                errors.append(f"manual CSV {path}:{line_no}: negative price")
                continue
            if part_id not in prices:
                errors.append(f"manual CSV {path}:{line_no}: unknown part_id {part_id}")
                continue
            prices[part_id][condition] = price
            info["rows"] += 1
            info["as_of"] = max(info["as_of"], (row.get("as_of") or "").strip())

    if errors:
        info["status"] = "error"
        info["reason"] = f"{len(errors)} bad row(s)"
    return info, errors


def _credential_source_status(name: str, env: dict) -> dict:
    var_names = CREDENTIAL_ENV_VARS[name]
    if not all(env.get(var) for var in var_names):
        return {"status": "skipped", "rows": 0, "reason": "missing credentials"}
    # Credentials are present, but the API collectors ship with task #1580.
    return {"status": "skipped", "rows": 0, "reason": "collector module not available in this build"}


def collect_price_rows(
    data_dir: Path,
    prices_csv: Optional[Path] = None,
    env: Optional[dict] = None,
) -> tuple[dict, dict, list[str]]:
    """Collect price rows from local sources, recording per-source status.

    Missing credentials are a clean skip. Real data errors are returned in
    ``errors`` and flagged in the coverage map, never silently ignored.
    """
    env = os.environ if env is None else env
    prices, seed_info = _seed_prices(data_dir)
    coverage: dict[str, dict] = {"seed": seed_info}

    manual_path = Path(prices_csv) if prices_csv else data_dir / "prices" / "latest.csv"
    manual_info, errors = _read_manual_prices(manual_path, prices)
    coverage["manual_csv"] = manual_info

    coverage["ebay"] = _credential_source_status("ebay", env)
    coverage["reddit"] = _credential_source_status("reddit", env)
    return prices, coverage, errors


def load_previous_snapshot(snapshots_dir: Path, as_of: str) -> Optional[dict]:
    snapshots_dir = Path(snapshots_dir)
    if not snapshots_dir.exists():
        return None
    candidates = sorted(
        p for p in snapshots_dir.glob("*.json") if p.stem < as_of
    )
    if not candidates:
        return None
    try:
        with open(candidates[-1], encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def compute_price_changes(
    current_prices: dict,
    previous_snapshot: Optional[dict],
    limit: int = 5,
) -> dict:
    """Compare price rows with the previous snapshot and sort biggest moves."""
    if not previous_snapshot:
        return {"compared_to": None, "drops": [], "rises": [], "unchanged": 0}
    previous_prices = previous_snapshot.get("prices", {})
    drops = []
    rises = []
    unchanged = 0
    for part_id, conditions in current_prices.items():
        for condition, new_price in conditions.items():
            if new_price is None:
                continue
            old_price = previous_prices.get(part_id, {}).get(condition)
            if old_price is None:
                continue
            if abs(new_price - old_price) < 1e-9:
                unchanged += 1
                continue
            change = new_price - old_price
            pct = (change / old_price * 100) if old_price else 0.0
            entry = {
                "part_id": part_id,
                "condition": condition,
                "from": old_price,
                "to": new_price,
                "change": round(change, 2),
                "pct": round(pct, 2),
            }
            if change < 0:
                drops.append(entry)
            else:
                rises.append(entry)
    drops.sort(key=lambda e: e["change"])
    rises.sort(key=lambda e: e["change"], reverse=True)
    return {
        "compared_to": previous_snapshot.get("as_of"),
        "drops": drops[:limit],
        "rises": rises[:limit],
        "unchanged": unchanged,
    }


def _materialize_data_dir(data_dir: Path, prices: dict) -> tuple[Path, Path]:
    """Copy data into a temp dir with collected prices written into parts.csv."""
    temp_dir = Path(tempfile.mkdtemp(prefix="pcvalue-refresh-"))
    target = temp_dir / "data"
    shutil.copytree(data_dir, target)
    parts_file = target / "seed" / "parts.csv"
    with open(parts_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    for row in rows:
        current = prices.get(row["part_id"], {})
        if current.get("new") is not None:
            row["price_new_cad"] = f"{current['new']:g}"
        if current.get("used") is not None:
            row["price_used_cad"] = f"{current['used']:g}"
    with open(parts_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return temp_dir, target


def run_refresh(
    out_dir: Path = DEFAULT_OUT_DIR,
    snapshots_dir: Path = DEFAULT_SNAPSHOTS_DIR,
    data_dir: Path = DEFAULT_DATA_DIR,
    as_of: Optional[str] = None,
    purpose: str = "gaming-1440p",
    game: Optional[str] = "Cyberpunk 2077",
    resolution: Optional[str] = "1440p",
    settings: Optional[str] = "high",
    fps: Optional[int] = 60,
    software: Optional[str] = None,
    region: str = "toronto",
    currency: str = "CAD",
    years: float = 5.0,
    load_hours_week: float = 10.0,
    idle_hours_week: float = 20.0,
    electricity_price: Optional[float] = None,
    tax_rate: Optional[float] = None,
    prices_csv: Optional[Path] = None,
    limit: int = 10,
    env: Optional[dict] = None,
) -> dict:
    """Run one refresh: prices, solve, snapshots, coverage and HTML page."""
    out_dir = Path(out_dir)
    snapshots_dir = Path(snapshots_dir)
    as_of = as_of or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    prices, source_coverage, errors = collect_price_rows(
        data_dir, prices_csv=prices_csv, env=env
    )
    coverage = {
        "as_of": as_of,
        "generated_at": generated_at,
        "sources": source_coverage,
        "failures": errors,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    coverage_path = out_dir / "coverage.json"
    coverage_path.write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")

    if errors:
        print("Refresh failed: price collection errors:")
        for error in errors:
            print(f"  - {error}")
        raise SystemExit(1)

    previous = load_previous_snapshot(snapshots_dir, as_of)
    price_changes = compute_price_changes(prices, previous, limit)

    temp_root, merged_data_dir = _materialize_data_dir(data_dir, prices)
    try:
        views: dict[str, list[dict]] = {}
        assumptions: dict = {}
        target_description = ""
        for condition in ("new", "used", "any"):
            result = recommend(
                purpose=purpose,
                condition=condition,
                currency=currency,
                game=game,
                resolution=resolution,
                settings=settings,
                fps=fps,
                software=software,
                region=region,
                years=years,
                load_hours_week=load_hours_week,
                idle_hours_week=idle_hours_week,
                electricity_price=electricity_price,
                tax_rate=tax_rate,
                limit=limit,
                data_dir=merged_data_dir,
            )
            views[condition] = result["builds"]
            assumptions = result["assumptions"]
            target_description = result["target"]["description"] or "best value (no target)"

        solve(
            purpose=purpose,
            condition="new",
            currency=currency,
            game=game,
            resolution=resolution,
            settings=settings,
            fps=fps,
            software=software,
            region=region,
            years=years,
            load_hours_week=load_hours_week,
            idle_hours_week=idle_hours_week,
            rank="value",
            data_dir=merged_data_dir,
            out_dir=out_dir,
        )
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)

    html = render_leaderboard_html(
        views,
        assumptions,
        coverage=source_coverage,
        price_changes=price_changes,
        target_description=target_description,
        as_of=as_of,
        limit=limit,
    )
    html_path = out_dir / "index.html"
    write_html(html_path, html)

    snapshots_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = snapshots_dir / f"{as_of}.json"
    snapshot = {
        "as_of": as_of,
        "generated_at": generated_at,
        "prices": prices,
        "coverage": coverage,
        "price_changes": price_changes,
        "top_builds": {
            condition: [
                {
                    "cpu_id": b["cpu_id"],
                    "gpu_id": b["gpu_id"],
                    "purchase_cost_cad": b["purchase_cost_cad"],
                    "net_tco_cad": b["net_tco_cad"],
                    "performance_score": b["performance_score"],
                    "value_score": b["value_score"],
                    "tco_value_score": b["tco_value_score"],
                    "meets_target": b["meets_target"],
                    "is_pareto": b["is_pareto"],
                }
                for b in builds
            ]
            for condition, builds in views.items()
        },
    }
    snapshot_path.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")

    return {
        "as_of": as_of,
        "snapshot_path": str(snapshot_path),
        "html_path": str(html_path),
        "coverage_path": str(coverage_path),
        "builds_csv": str(out_dir / "builds.csv"),
        "sqlite_path": str(out_dir / "pcvalue.sqlite"),
        "sources": source_coverage,
        "price_changes": price_changes,
        "top_builds": {condition: len(builds) for condition, builds in views.items()},
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m pcvalue refresh",
        description="Collect prices, solve builds and publish the static leaderboard.",
    )
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--snapshots-dir", type=Path, default=DEFAULT_SNAPSHOTS_DIR)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--as-of", type=str, default=None, help="Snapshot date (YYYY-MM-DD)")
    parser.add_argument(
        "--purpose",
        choices=["gaming-1440p", "gaming-1080p", "gaming-4k", "software", "direct"],
        default="gaming-1440p",
    )
    parser.add_argument("--game", type=str, default="Cyberpunk 2077")
    parser.add_argument("--resolution", type=str, default="1440p")
    parser.add_argument("--settings", type=str, default="high")
    parser.add_argument("--fps", type=int, default=60)
    parser.add_argument("--software", type=str)
    parser.add_argument("--region", type=str, default="toronto")
    parser.add_argument("--currency", choices=["CAD", "USD"], default="CAD")
    parser.add_argument("--years", type=float, default=5.0)
    parser.add_argument("--load-hours-week", type=float, default=10.0)
    parser.add_argument("--idle-hours-week", type=float, default=20.0)
    parser.add_argument("--electricity-price", type=float)
    parser.add_argument("--tax-rate", type=float)
    parser.add_argument("--prices-csv", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=10)
    return parser


def main(argv: Optional[list[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    summary = run_refresh(
        out_dir=args.out_dir,
        snapshots_dir=args.snapshots_dir,
        data_dir=args.data_dir,
        as_of=args.as_of,
        purpose=args.purpose,
        game=args.game,
        resolution=args.resolution,
        settings=args.settings,
        fps=args.fps,
        software=args.software,
        region=args.region,
        currency=args.currency,
        years=args.years,
        load_hours_week=args.load_hours_week,
        idle_hours_week=args.idle_hours_week,
        electricity_price=args.electricity_price,
        tax_rate=args.tax_rate,
        prices_csv=args.prices_csv,
        limit=args.limit,
    )
    changes = summary["price_changes"]
    print(f"Refresh complete for {summary['as_of']}")
    print(f"Snapshot: {summary['snapshot_path']}")
    print(f"Leaderboard: {summary['html_path']}")
    print(f"Coverage: {summary['coverage_path']}")
    print(
        "Builds: "
        + ", ".join(f"{cond}={count}" for cond, count in sorted(summary["top_builds"].items()))
    )
    print(
        f"Price changes: {len(changes['drops'])} drop(s), {len(changes['rises'])} rise(s)"
        + (f" vs {changes['compared_to']}" if changes.get("compared_to") else " (no previous snapshot)")
    )
    for name, info in sorted(summary["sources"].items()):
        note = f" ({info['reason']})" if info.get("reason") else ""
        print(f"  source {name}: {info['status']} rows={info.get('rows', 0)}{note}")


if __name__ == "__main__":
    main()
