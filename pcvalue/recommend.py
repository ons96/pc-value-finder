"""Recommend CLI: ranked builds with full cost breakdown, JSON and HTML output."""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pcvalue.compat import (
    Build,
    compute_upgrade_headroom,
    enumerate_builds,
    estimate_ram_channels,
    get_cpu_gaming_score,
    get_gpu_gaming_score,
    load_benchmarks,
    load_parts,
)
from pcvalue.requirements import (
    BuildSpec,
    MatchResult,
    match_direct,
    match_game,
    match_software,
)
from pcvalue.score import (
    ScoredBuild,
    get_part_price,
    mark_pareto_frontier,
    score_build,
)
from pcvalue.tco import compute_tco, load_part_power, load_regions

DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"

PURPOSE_RESOLUTION = {
    "gaming-1080p": "1080p",
    "gaming-1440p": "1440p",
    "gaming-4k": "4k",
}


def create_build_spec(build: Build, benchmarks: dict) -> BuildSpec:
    """Build the requirement view of a build, using the same fields as the scorer."""
    return BuildSpec(
        gpu_score=get_gpu_gaming_score(build.gpu.part_id, benchmarks),
        cpu_score=get_cpu_gaming_score(build.cpu.part_id, benchmarks),
        vram_gb=build.gpu.vram_gb,
        ram_total_gb=build.ram.storage_capacity_gb,
        ram_channels=estimate_ram_channels(build.ram, build.motherboard),
        storage_gb=build.storage.storage_capacity_gb,
    )


def target_requested(
    purpose: str,
    game: Optional[str],
    software: Optional[str],
    min_gpu_score: Optional[float],
    min_cpu_score: Optional[float],
    min_vram_gb: Optional[float],
    min_ram_gb: Optional[float],
    min_storage_gb: Optional[float],
) -> bool:
    if purpose in PURPOSE_RESOLUTION:
        return bool(game)
    if purpose == "software":
        return bool(software)
    if purpose == "direct":
        return any(
            t is not None
            for t in (min_gpu_score, min_cpu_score, min_vram_gb, min_ram_gb, min_storage_gb)
        )
    return False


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
) -> Optional[MatchResult]:
    """Return the requirement match for a target, or None when no target is set."""
    if not target_requested(
        purpose, game, software, min_gpu_score, min_cpu_score,
        min_vram_gb, min_ram_gb, min_storage_gb,
    ):
        return None

    spec = create_build_spec(build, benchmarks)
    if purpose in PURPOSE_RESOLUTION:
        res = resolution or PURPOSE_RESOLUTION[purpose]
        return match_game(game, res, settings or "high", fps or 60, spec)
    if purpose == "software":
        return match_software(software, spec)
    return match_direct(
        min_gpu_score=min_gpu_score,
        min_cpu_score=min_cpu_score,
        min_vram_gb=min_vram_gb,
        min_ram_gb=min_ram_gb,
        min_storage_gb=min_storage_gb,
        build=spec,
    )


def score_with_overrides(
    build: Build,
    benchmarks: dict,
    condition: str,
    region: str,
    years: float,
    load_hours_week: float,
    idle_hours_week: float,
    fx_rate: float,
    target_match: Optional[MatchResult],
    electricity_price: Optional[float],
    tax_rate: Optional[float],
    data_dir: Path,
) -> ScoredBuild:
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
    if electricity_price is not None or tax_rate is not None:
        part_prices = [
            get_part_price(p, condition, fx_rate) for p in build.get_all_parts()
        ]
        tco = compute_tco(
            part_prices,
            region,
            load_hours_per_week=load_hours_week,
            idle_hours_per_week=idle_hours_week,
            ownership_years=years,
            data_dir=data_dir,
            electricity_price_override=electricity_price,
            tax_rate_override=tax_rate,
        )
        value_score = None
        if scored.performance_score is not None and tco.purchase_cost > 0:
            value_score = scored.performance_score / tco.purchase_cost
        tco_value_score = None
        if scored.performance_score is not None and tco.net_tco > 0:
            tco_value_score = scored.performance_score / tco.net_tco
        scored = replace(
            scored,
            purchase_cost_cad=tco.purchase_cost,
            purchase_cost_usd=round(tco.purchase_cost / fx_rate, 2),
            tax_cost_cad=tco.tax_cost,
            shipping_cost_cad=tco.shipping_cost,
            electricity_cost_cad=tco.electricity_cost,
            resale_value_cad=tco.resale_value,
            net_tco_cad=tco.net_tco,
            net_tco_usd=round(tco.net_tco / fx_rate, 2),
            value_score=value_score,
            tco_value_score=tco_value_score,
        )
    return scored


def upgrade_notes(headroom: dict) -> list[str]:
    notes = []
    if "cpu_upgrades" in headroom:
        notes.append(f"{headroom['cpu_upgrades']} same-socket CPU upgrade option(s)")
    if "free_ram_slots" in headroom:
        notes.append(
            f"{headroom['free_ram_slots']} free RAM slot(s), max {headroom.get('max_ram_gb')} GB"
        )
    if "free_m2_slots" in headroom:
        notes.append(f"{headroom['free_m2_slots']} free M.2 slot(s)")
    if "psu_headroom_w" in headroom:
        notes.append(f"{headroom['psu_headroom_w']} W PSU headroom above load target")
    return notes


def part_rows(build: Build, condition: str, fx_rate: float) -> list[dict]:
    rows = []
    for part in build.get_all_parts():
        price = get_part_price(part, condition, fx_rate)
        rows.append(
            {
                "part_id": part.part_id,
                "part_type": part.part_type,
                "manufacturer": part.manufacturer,
                "model": part.model,
                "condition": price.condition,
                "price_cad": round(price.price, 2),
                "shipping_cost_cad": round(price.shipping_cost, 2),
                "source": price.source,
                "source_url": price.source_url,
                "as_of": price.as_of,
                "confidence": price.confidence,
            }
        )
    return rows


def build_to_dict(scored: ScoredBuild, condition: str, fx_rate: float) -> dict:
    return {
        "cpu_id": scored.build.cpu.part_id,
        "gpu_id": scored.build.gpu.part_id,
        "motherboard_id": scored.build.motherboard.part_id,
        "ram_id": scored.build.ram.part_id,
        "storage_id": scored.build.storage.part_id,
        "psu_id": scored.build.psu.part_id,
        "case_id": scored.build.case.part_id,
        "cooler_id": scored.build.cooler.part_id if scored.build.cooler else "",
        "condition": scored.condition,
        "condition_mix": scored.condition_mix,
        "parts": part_rows(scored.build, condition, fx_rate),
        "cpu_score": scored.cpu_score,
        "gpu_score": scored.gpu_score,
        "performance_score": scored.performance_score,
        "purchase_cost_cad": round(scored.purchase_cost_cad, 2),
        "purchase_cost_usd": round(scored.purchase_cost_usd, 2),
        "tax_cost_cad": round(scored.tax_cost_cad, 2),
        "shipping_cost_cad": round(scored.shipping_cost_cad, 2),
        "electricity_cost_cad": round(scored.electricity_cost_cad, 2),
        "resale_value_cad": round(scored.resale_value_cad, 2),
        "net_tco_cad": round(scored.net_tco_cad, 2),
        "net_tco_usd": round(scored.net_tco_usd, 2),
        "value_score": scored.value_score,
        "tco_value_score": scored.tco_value_score,
        "meets_target": scored.meets_target,
        "failed_requirements": list(scored.failed_requirements),
        "knock_ons": list(scored.knock_ons),
        "upgrade_headroom": scored.upgrade_headroom,
        "upgrade_notes": upgrade_notes(scored.upgrade_headroom),
        "is_pareto": scored.is_pareto,
    }


def _sort_builds(
    builds: list[ScoredBuild],
    rank_mode: str,
    currency: str,
) -> list[ScoredBuild]:
    def cost(b: ScoredBuild) -> float:
        return b.net_tco_cad if currency == "CAD" else b.net_tco_usd

    if rank_mode == "net_tco":
        passing = sorted((b for b in builds if b.meets_target), key=cost)
        failing = sorted((b for b in builds if not b.meets_target), key=cost)
        return passing + failing
    if rank_mode == "tco_value":
        return sorted(builds, key=lambda b: (b.tco_value_score or -1), reverse=True)
    return sorted(builds, key=lambda b: (b.value_score or -1), reverse=True)


def recommend(
    purpose: str = "gaming-1440p",
    budget: Optional[float] = None,
    condition: str = "new",
    currency: str = "CAD",
    game: Optional[str] = None,
    resolution: Optional[str] = None,
    settings: Optional[str] = None,
    fps: Optional[int] = None,
    software: Optional[str] = None,
    min_gpu_score: Optional[float] = None,
    min_cpu_score: Optional[float] = None,
    min_vram_gb: Optional[float] = None,
    min_ram_gb: Optional[float] = None,
    min_storage_gb: Optional[float] = None,
    region: str = "toronto",
    years: float = 5.0,
    load_hours_week: float = 10.0,
    idle_hours_week: float = 20.0,
    rank: Optional[str] = None,
    budget_basis: str = "purchase",
    frontier: bool = False,
    limit: int = 10,
    fx_rate: float = 1.35,
    electricity_price: Optional[float] = None,
    tax_rate: Optional[float] = None,
    max_per_category: int = 5,
    beam_width: int = 100,
    data_dir: Path = DEFAULT_DATA_DIR,
) -> dict:
    """Score, filter and rank builds, returning a JSON-safe result dict."""
    regions = load_regions(data_dir)
    if region not in regions:
        raise ValueError(f"Unknown region: {region}")
    region_cfg = regions[region]

    parts = load_parts(data_dir)
    benchmarks = load_benchmarks(data_dir)
    part_power_map = load_part_power(data_dir)

    requested = target_requested(
        purpose, game, software, min_gpu_score, min_cpu_score,
        min_vram_gb, min_ram_gb, min_storage_gb,
    )
    rank_mode = rank or ("net_tco" if requested else "value")

    scored_builds: list[ScoredBuild] = []
    first_match: Optional[MatchResult] = None
    for build in enumerate_builds(parts, part_power_map, max_per_category, condition)[:beam_width]:
        target_match = get_target_match(
            build, benchmarks, purpose, game, resolution, settings, fps, software,
            min_gpu_score=min_gpu_score,
            min_cpu_score=min_cpu_score,
            min_vram_gb=min_vram_gb,
            min_ram_gb=min_ram_gb,
            min_storage_gb=min_storage_gb,
        )
        if first_match is None and target_match is not None:
            first_match = target_match
        scored = score_with_overrides(
            build,
            benchmarks,
            condition,
            region,
            years,
            load_hours_week,
            idle_hours_week,
            fx_rate,
            target_match,
            electricity_price,
            tax_rate,
            data_dir,
        )
        if not scored.upgrade_headroom:
            scored.upgrade_headroom = compute_upgrade_headroom(build, parts)
        scored_builds.append(scored)

    filtered = scored_builds
    if budget is not None:
        if budget_basis == "tco":
            cost_attr = "net_tco_cad" if currency == "CAD" else "net_tco_usd"
        else:
            cost_attr = "purchase_cost_cad" if currency == "CAD" else "purchase_cost_usd"
        filtered = [b for b in filtered if getattr(b, cost_attr) <= budget]

    mark_pareto_frontier(filtered, currency)
    if frontier:
        filtered = [b for b in filtered if b.is_pareto]

    ordered = _sort_builds(filtered, rank_mode, currency)
    shown = ordered[:limit] if limit and limit > 0 else ordered

    assumptions = {
        "region": region,
        "country": region_cfg.country,
        "currency": currency,
        "condition": condition,
        "ownership_years": years,
        "load_hours_per_week": load_hours_week,
        "idle_hours_per_week": idle_hours_week,
        "electricity_price_per_kwh": (
            electricity_price if electricity_price is not None else region_cfg.electricity_price_per_kwh
        ),
        "tax_rate": tax_rate if tax_rate is not None else region_cfg.tax_rate,
        "tax_applies_to": region_cfg.tax_applies_to,
        "region_source_url": region_cfg.source_url,
        "region_as_of": region_cfg.as_of,
        "fx_rate_cad_per_usd": fx_rate,
        "budget": budget,
        "budget_basis": budget_basis,
    }
    target = {
        "purpose": purpose,
        "game": game,
        "resolution": resolution,
        "settings": settings,
        "fps": fps,
        "software": software,
        "min_gpu_score": min_gpu_score,
        "min_cpu_score": min_cpu_score,
        "min_vram_gb": min_vram_gb,
        "min_ram_gb": min_ram_gb,
        "min_storage_gb": min_storage_gb,
        "description": first_match.target_description if first_match is not None else "",
    }
    return {
        "as_of": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "assumptions": assumptions,
        "target": target,
        "rank": rank_mode,
        "frontier_only": frontier,
        "counts": {"scored": len(scored_builds), "matched_filter": len(filtered), "shown": len(shown)},
        "builds": [build_to_dict(b, condition, fx_rate) for b in shown],
    }


def format_text(result: dict) -> str:
    lines = []
    target = result["target"]
    assumptions = result["assumptions"]
    lines.append("PC Value Finder recommendations")
    lines.append(f"Target: {target['description'] or 'best value (no target)'}")
    lines.append(
        f"Region: {assumptions['region']} ({assumptions['currency']}) | "
        f"condition: {assumptions['condition']} | ownership: {assumptions['ownership_years']} years"
    )
    lines.append(
        f"Assumptions: load {assumptions['load_hours_per_week']} h/week, "
        f"idle {assumptions['idle_hours_per_week']} h/week, "
        f"electricity ${assumptions['electricity_price_per_kwh']}/kWh, "
        f"tax {assumptions['tax_rate'] * 100:.2f}% ({assumptions['tax_applies_to']}), "
        f"rates as of {assumptions['region_as_of']} ({assumptions['region_source_url']})"
    )
    lines.append(
        f"Rank: {result['rank']} | frontier only: {result['frontier_only']} | "
        f"showing {result['counts']['shown']} of {result['counts']['matched_filter']} builds"
    )
    lines.append("")
    has_target = bool(target["description"])
    for index, b in enumerate(result["builds"], 1):
        if not has_target:
            status = "NO TARGET"
        else:
            status = "PASS" if b["meets_target"] else "MISS"
        lines.append(
            f"#{index} [{status}] net TCO ${b['net_tco_cad']:.2f} CAD | "
            f"purchase ${b['purchase_cost_cad']:.2f} + tax ${b['tax_cost_cad']:.2f} + "
            f"shipping ${b['shipping_cost_cad']:.2f} + electricity ${b['electricity_cost_cad']:.2f} - "
            f"resale ${b['resale_value_cad']:.2f}"
        )
        perf = b["performance_score"]
        lines.append(
            f"   performance {perf:.1f} (GPU {b['gpu_score']:.1f}, CPU {b['cpu_score']:.1f}) | "
            f"value {b['value_score'] or 0:.6f} | tco_value {b['tco_value_score'] or 0:.6f} | "
            f"pareto {b['is_pareto']} | condition mix {b['condition_mix']}"
        )
        lines.append("   Parts:")
        for p in b["parts"]:
            lines.append(
                f"     - {p['part_id']} ({p['part_type']} {p['manufacturer']} {p['model']}): "
                f"${p['price_cad']:.2f} CAD [{p['condition']}] source: {p['source']} "
                f"{p['source_url']} as_of {p['as_of']}"
            )
        if b["upgrade_notes"]:
            lines.append("   Upgrade notes: " + "; ".join(b["upgrade_notes"]))
        if b["failed_requirements"]:
            lines.append("   Failed checks: " + "; ".join(b["failed_requirements"]))
        lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m pcvalue recommend",
        description="Recommend ranked builds with full cost breakdown.",
    )
    parser.add_argument(
        "--purpose",
        choices=["gaming-1440p", "gaming-1080p", "gaming-4k", "software", "direct"],
        default="gaming-1440p",
    )
    parser.add_argument("--budget", type=float, help="Budget limit")
    parser.add_argument("--budget-basis", choices=["purchase", "tco"], default="purchase")
    parser.add_argument("--condition", choices=["new", "used", "any"], default="new")
    parser.add_argument("--currency", choices=["CAD", "USD"], default="CAD")
    parser.add_argument("--game", type=str)
    parser.add_argument("--resolution", type=str)
    parser.add_argument("--settings", type=str)
    parser.add_argument("--fps", type=int)
    parser.add_argument("--software", type=str)
    parser.add_argument("--min-gpu-score", type=float)
    parser.add_argument("--min-cpu-score", type=float)
    parser.add_argument("--min-vram-gb", type=float)
    parser.add_argument("--min-ram-gb", type=float)
    parser.add_argument("--min-storage-gb", type=float)
    parser.add_argument("--region", type=str, default="toronto")
    parser.add_argument("--years", type=float, default=5.0)
    parser.add_argument("--load-hours-week", type=float, default=10.0)
    parser.add_argument("--idle-hours-week", type=float, default=20.0)
    parser.add_argument("--electricity-price", type=float, help="Override electricity price per kWh")
    parser.add_argument("--tax-rate", type=float, help="Override sales tax rate, for example 0.13 for 13 percent")
    parser.add_argument("--rank", choices=["value", "tco_value", "net_tco"], default=None)
    parser.add_argument("--frontier", action="store_true", help="Show only Pareto-optimal builds")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--fx-rate", type=float, default=1.35)
    parser.add_argument("--max-per-category", type=int, default=5)
    parser.add_argument("--beam-width", type=int, default=100)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    parser.add_argument("--html", type=Path, help="Also write a static HTML report to this path")
    return parser


def main(argv: Optional[list[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    result = recommend(
        purpose=args.purpose,
        budget=args.budget,
        condition=args.condition,
        currency=args.currency,
        game=args.game,
        resolution=args.resolution,
        settings=args.settings,
        fps=args.fps,
        software=args.software,
        min_gpu_score=args.min_gpu_score,
        min_cpu_score=args.min_cpu_score,
        min_vram_gb=args.min_vram_gb,
        min_ram_gb=args.min_ram_gb,
        min_storage_gb=args.min_storage_gb,
        region=args.region,
        years=args.years,
        load_hours_week=args.load_hours_week,
        idle_hours_week=args.idle_hours_week,
        rank=args.rank,
        budget_basis=args.budget_basis,
        frontier=args.frontier,
        limit=args.limit,
        fx_rate=args.fx_rate,
        electricity_price=args.electricity_price,
        tax_rate=args.tax_rate,
        max_per_category=args.max_per_category,
        beam_width=args.beam_width,
        data_dir=args.data_dir,
    )
    if args.html:
        from pcvalue.report import render_leaderboard_html, write_html

        html = render_leaderboard_html(
            {args.condition: result["builds"]},
            result["assumptions"],
            coverage=None,
            price_changes=None,
            target_description=result["target"]["description"] or "best value (no target)",
            as_of=result["as_of"],
            limit=args.limit,
        )
        write_html(args.html, html)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(format_text(result))


if __name__ == "__main__":
    main()
