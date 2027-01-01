"""Main build enumeration and solver module."""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from pathlib import Path
from typing import Optional

from pcvalue.compat import (
    Build,
    Part,
    compute_upgrade_headroom,
    enumerate_builds,
    load_benchmarks,
    load_parts,
)
from pcvalue.requirements import (
    BuildSpec,
    ReasonCode,
    match_direct,
    match_game,
    match_software,
)
from pcvalue.score import ScoredBuild, mark_pareto_frontier, rank_builds, score_build
from pcvalue.tco import PartPower, load_part_power


DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"
DEFAULT_OUT_DIR = Path(__file__).parent.parent / "out"


def create_build_spec(build: Build, benchmarks: dict) -> BuildSpec:
    from pcvalue.compat import get_cpu_gaming_score, get_gpu_gaming_score, estimate_ram_channels

    cpu_score = get_cpu_gaming_score(build.cpu.part_id, benchmarks)
    gpu_score = get_gpu_gaming_score(build.gpu.part_id, benchmarks)
    ram_channels = estimate_ram_channels(build.ram, build.motherboard)
    vram_gb = build.gpu.vram_gb
    ram_total_gb = build.ram.storage_capacity_gb
    storage_gb = build.storage.storage_capacity_gb

    return BuildSpec(
        gpu_score=gpu_score,
        cpu_score=cpu_score,
        vram_gb=vram_gb,
        ram_total_gb=ram_total_gb,
        ram_channels=ram_channels,
        storage_gb=storage_gb,
    )


PURPOSE_RESOLUTION = {
    "gaming-1080p": "1080p",
    "gaming-1440p": "1440p",
    "gaming-4k": "4k",
}


def get_target_match(
    build: Build,
    benchmarks: dict,
    purpose: str,
    game: Optional[str],
    resolution: Optional[str],
    settings: Optional[str],
    fps: Optional[int],
    software: Optional[str],
    min_gpu_score: Optional[float] = None,
    min_cpu_score: Optional[float] = None,
    min_vram_gb: Optional[float] = None,
    min_ram_gb: Optional[float] = None,
    min_storage_gb: Optional[float] = None,
) -> Optional[object]:
    build_spec = create_build_spec(build, benchmarks)

    if purpose in PURPOSE_RESOLUTION:
        if not game:
            return None
        res = resolution or PURPOSE_RESOLUTION[purpose]
        sett = settings or "high"
        target_fps = fps or 60
        return match_game(game, res, sett, target_fps, build_spec)
    elif purpose == "software":
        if not software:
            return None
        return match_software(software, build_spec)
    elif purpose == "direct":
        thresholds = (
            min_gpu_score,
            min_cpu_score,
            min_vram_gb,
            min_ram_gb,
            min_storage_gb,
        )
        if all(t is None for t in thresholds):
            return None
        return match_direct(
            min_gpu_score=min_gpu_score,
            min_cpu_score=min_cpu_score,
            min_vram_gb=min_vram_gb,
            min_ram_gb=min_ram_gb,
            min_storage_gb=min_storage_gb,
            build=build_spec,
        )
    return None


def solve(
    purpose: str = "gaming-1440p",
    budget: Optional[float] = None,
    condition: str = "new",
    currency: str = "CAD",
    game: Optional[str] = None,
    resolution: Optional[str] = None,
    settings: Optional[str] = None,
    fps: Optional[int] = None,
    software: Optional[str] = None,
    region: str = "toronto",
    years: float = 5.0,
    load_hours_week: float = 10.0,
    idle_hours_week: float = 20.0,
    rank: str = "value",
    budget_basis: str = "purchase",
    max_per_category: int = 5,
    beam_width: int = 100,
    fx_rate: float = 1.35,
    data_dir: Path = DEFAULT_DATA_DIR,
    out_dir: Path = DEFAULT_OUT_DIR,
    min_gpu_score: Optional[float] = None,
    min_cpu_score: Optional[float] = None,
    min_vram_gb: Optional[float] = None,
    min_ram_gb: Optional[float] = None,
    min_storage_gb: Optional[float] = None,
) -> list[ScoredBuild]:
    parts = load_parts(data_dir)
    benchmarks = load_benchmarks(data_dir)
    part_power_map = load_part_power(data_dir)

    builds = enumerate_builds(parts, part_power_map, max_per_category, condition)

    scored_builds = []
    for build in builds[:beam_width]:
        target_match = get_target_match(
            build,
            benchmarks,
            purpose,
            game,
            resolution,
            settings,
            fps,
            software,
            min_gpu_score=min_gpu_score,
            min_cpu_score=min_cpu_score,
            min_vram_gb=min_vram_gb,
            min_ram_gb=min_ram_gb,
            min_storage_gb=min_storage_gb,
        )
        scored = score_build(
            build,
            benchmarks,
            condition,
            region=region,
            ownership_years=years,
            load_hours_per_week=load_hours_week,
            idle_hours_per_week=idle_hours_week,
            fx_rate=fx_rate,
            target_match=target_match,
        )
        scored.upgrade_headroom = compute_upgrade_headroom(build, parts, part_power_map)
        scored_builds.append(scored)

    ranked = rank_builds(scored_builds, rank, budget, budget_basis, currency)
    mark_pareto_frontier(ranked, currency)

    out_dir.mkdir(parents=True, exist_ok=True)

    write_csv(ranked, out_dir / "builds.csv")
    write_sqlite(ranked, out_dir / "pcvalue.sqlite")

    return ranked


def write_csv(builds: list[ScoredBuild], path: Path) -> None:
    fieldnames = [
        "rank",
        "cpu_id", "gpu_id", "motherboard_id", "ram_id", "storage_id", "psu_id", "case_id", "cooler_id", "fan_ids",
        "condition", "condition_mix",
        "cpu_score", "gpu_score", "performance_score",
        "purchase_cost_cad", "purchase_cost_usd",
        "tax_cost_cad", "shipping_cost_cad",
        "electricity_cost_cad", "resale_value_cad",
        "net_tco_cad", "net_tco_usd",
        "value_score", "tco_value_score",
        "meets_target", "failed_requirements",
        "knock_ons", "upgrade_headroom",
        "is_pareto",
    ]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for i, b in enumerate(builds, 1):
            fan_ids = ";".join(f.part_id for f in b.build.fans)
            cooler_id = b.build.cooler.part_id if b.build.cooler else ""
            writer.writerow({
                "rank": i,
                "cpu_id": b.build.cpu.part_id,
                "gpu_id": b.build.gpu.part_id,
                "motherboard_id": b.build.motherboard.part_id,
                "ram_id": b.build.ram.part_id,
                "storage_id": b.build.storage.part_id,
                "psu_id": b.build.psu.part_id,
                "case_id": b.build.case.part_id,
                "cooler_id": cooler_id,
                "fan_ids": fan_ids,
                "condition": b.condition,
                "condition_mix": b.condition_mix,
                "cpu_score": round(b.cpu_score, 1) if b.cpu_score else "",
                "gpu_score": round(b.gpu_score, 1) if b.gpu_score else "",
                "performance_score": round(b.performance_score, 1) if b.performance_score else "",
                "purchase_cost_cad": round(b.purchase_cost_cad, 2),
                "purchase_cost_usd": round(b.purchase_cost_usd, 2),
                "tax_cost_cad": round(b.tax_cost_cad, 2),
                "shipping_cost_cad": round(b.shipping_cost_cad, 2),
                "electricity_cost_cad": round(b.electricity_cost_cad, 2),
                "resale_value_cad": round(b.resale_value_cad, 2),
                "net_tco_cad": round(b.net_tco_cad, 2),
                "net_tco_usd": round(b.net_tco_usd, 2),
                "value_score": round(b.value_score, 6) if b.value_score else "",
                "tco_value_score": round(b.tco_value_score, 6) if b.tco_value_score else "",
                "meets_target": b.meets_target,
                "failed_requirements": ";".join(b.failed_requirements),
                "knock_ons": ";".join(b.knock_ons),
                "upgrade_headroom": json.dumps(b.upgrade_headroom),
                "is_pareto": b.is_pareto,
            })


def write_sqlite(builds: list[ScoredBuild], path: Path) -> None:
    conn = sqlite3.connect(path)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS builds (
            rank INTEGER PRIMARY KEY,
            cpu_id TEXT, gpu_id TEXT, motherboard_id TEXT, ram_id TEXT,
            storage_id TEXT, psu_id TEXT, case_id TEXT, cooler_id TEXT, fan_ids TEXT,
            condition TEXT, condition_mix TEXT,
            cpu_score REAL, gpu_score REAL, performance_score REAL,
            purchase_cost_cad REAL, purchase_cost_usd REAL,
            tax_cost_cad REAL, shipping_cost_cad REAL,
            electricity_cost_cad REAL, resale_value_cad REAL,
            net_tco_cad REAL, net_tco_usd REAL,
            value_score REAL, tco_value_score REAL,
            meets_target INTEGER, failed_requirements TEXT,
            knock_ons TEXT, upgrade_headroom TEXT, is_pareto INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS build_parts (
            build_id INTEGER,
            part_id TEXT,
            condition TEXT,
            price REAL,
            currency TEXT,
            region TEXT,
            shipping_cost REAL,
            source TEXT,
            source_url TEXT,
            as_of TEXT,
            confidence TEXT,
            FOREIGN KEY (build_id) REFERENCES builds(rank)
        )
    """)

    # Full refresh: clear previous rows so reruns do not keep stale builds
    # or append duplicate build_parts rows.
    cursor.execute("DELETE FROM build_parts")
    cursor.execute("DELETE FROM builds")

    for b in builds:
        fan_ids = ";".join(f.part_id for f in b.build.fans)
        cooler_id = b.build.cooler.part_id if b.build.cooler else ""
        cursor.execute("""
            INSERT OR REPLACE INTO builds VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            b.rank if hasattr(b, 'rank') else builds.index(b) + 1,
            b.build.cpu.part_id, b.build.gpu.part_id, b.build.motherboard.part_id,
            b.build.ram.part_id, b.build.storage.part_id, b.build.psu.part_id,
            b.build.case.part_id, cooler_id, fan_ids,
            b.condition, b.condition_mix,
            b.cpu_score, b.gpu_score, b.performance_score,
            b.purchase_cost_cad, b.purchase_cost_usd,
            b.tax_cost_cad, b.shipping_cost_cad,
            b.electricity_cost_cad, b.resale_value_cad,
            b.net_tco_cad, b.net_tco_usd,
            b.value_score, b.tco_value_score,
            int(b.meets_target), ";".join(b.failed_requirements),
            ";".join(b.knock_ons), json.dumps(b.upgrade_headroom), int(b.is_pareto)
        ))

        build_id = b.rank if hasattr(b, 'rank') else builds.index(b) + 1
        for part in b.build.get_all_parts():
            pp = get_part_price_for_db(part, b.condition)
            cursor.execute("""
                INSERT INTO build_parts VALUES (?,?,?,?,?,?,?,?,?,?,?)
            """, (
                build_id, pp.part_id, pp.condition, pp.price, pp.currency,
                pp.region, pp.shipping_cost, pp.source, pp.source_url,
                pp.as_of, pp.confidence
            ))

    conn.commit()
    conn.close()


def get_part_price_for_db(part: Part, condition: str, fx_rate: float = 1.35):
    """Use the same pricing rule as scoring so CSV and SQLite rows agree."""
    from pcvalue.score import get_part_price
    return get_part_price(part, condition, fx_rate)


def main():
    parser = argparse.ArgumentParser(description="PC Value Finder - Build Enumeration and Ranking")
    parser.add_argument("--purpose", choices=["gaming-1440p", "gaming-1080p", "gaming-4k", "software", "direct"], default="gaming-1440p")
    parser.add_argument("--budget", type=float, help="Maximum budget")
    parser.add_argument("--condition", choices=["new", "used", "any"], default="new")
    parser.add_argument("--currency", choices=["CAD", "USD"], default="CAD")
    parser.add_argument("--game", type=str, help="Game name for gaming purpose")
    parser.add_argument("--resolution", type=str, help="Resolution (e.g., 1440p)")
    parser.add_argument("--settings", type=str, help="Settings preset (e.g., high)")
    parser.add_argument("--fps", type=int, help="Target FPS")
    parser.add_argument("--software", type=str, help="Software profile for software purpose")
    parser.add_argument("--min-gpu-score", type=float, help="Direct target: minimum GPU score")
    parser.add_argument("--min-cpu-score", type=float, help="Direct target: minimum CPU score")
    parser.add_argument("--min-vram-gb", type=float, help="Direct target: minimum VRAM in GB")
    parser.add_argument("--min-ram-gb", type=float, help="Direct target: minimum system RAM in GB")
    parser.add_argument("--min-storage-gb", type=float, help="Direct target: minimum storage in GB")
    parser.add_argument("--region", type=str, default="toronto", help="Region for pricing/tax/electricity")
    parser.add_argument("--years", type=float, default=5.0, help="Ownership years for TCO")
    parser.add_argument("--load-hours-week", type=float, default=10.0, help="Load hours per week")
    parser.add_argument("--idle-hours-week", type=float, default=20.0, help="Idle hours per week")
    parser.add_argument("--rank", choices=["value", "tco_value", "net_tco"], default="value")
    parser.add_argument("--budget-basis", choices=["purchase", "tco"], default="purchase")
    parser.add_argument("--max-per-category", type=int, default=5, help="Max candidates per part category")
    parser.add_argument("--beam-width", type=int, default=100, help="Max builds to score")
    parser.add_argument("--fx-rate", type=float, default=1.35, help="CAD to USD exchange rate")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)

    args = parser.parse_args()

    ranked = solve(
        purpose=args.purpose,
        budget=args.budget,
        condition=args.condition,
        currency=args.currency,
        game=args.game,
        resolution=args.resolution,
        settings=args.settings,
        fps=args.fps,
        software=args.software,
        region=args.region,
        years=args.years,
        load_hours_week=args.load_hours_week,
        idle_hours_week=args.idle_hours_week,
        rank=args.rank,
        budget_basis=args.budget_basis,
        max_per_category=args.max_per_category,
        beam_width=args.beam_width,
        fx_rate=args.fx_rate,
        data_dir=args.data_dir,
        out_dir=args.out_dir,
        min_gpu_score=args.min_gpu_score,
        min_cpu_score=args.min_cpu_score,
        min_vram_gb=args.min_vram_gb,
        min_ram_gb=args.min_ram_gb,
        min_storage_gb=args.min_storage_gb,
    )

    print(f"Enumerated {len(ranked)} builds")
    print(f"Results written to {args.out_dir}/builds.csv and {args.out_dir}/pcvalue.sqlite")
    for b in ranked[:5]:
        print(f"  #{b.rank if hasattr(b, 'rank') else ranked.index(b)+1}: {b.build.cpu.part_id} + {b.build.gpu.part_id} | "
              f"perf={b.performance_score:.1f} | purchase=${b.purchase_cost_cad:.0f} CAD | "
              f"net_tco=${b.net_tco_cad:.0f} CAD | meets_target={b.meets_target} | pareto={b.is_pareto}")


if __name__ == "__main__":
    main()