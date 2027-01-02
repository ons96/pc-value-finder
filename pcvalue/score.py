"""Value and TCO scoring for PC builds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from pcvalue.compat import Build, Part
from pcvalue.requirements import BuildSpec, MatchResult, ReasonCode
from pcvalue.tco import PartPower, PartPrice, TCOResult, compute_tco, load_part_power


@dataclass
class ScoredBuild:
    build: Build
    condition: str
    cpu_score: Optional[float]
    gpu_score: Optional[float]
    performance_score: Optional[float]
    purchase_cost_cad: float
    purchase_cost_usd: float
    tax_cost_cad: float
    shipping_cost_cad: float
    electricity_cost_cad: float
    resale_value_cad: float
    net_tco_cad: float
    net_tco_usd: float
    value_score: Optional[float]
    tco_value_score: Optional[float]
    meets_target: bool
    failed_requirements: list[str]
    condition_mix: str
    knock_ons: list[str]
    upgrade_headroom: dict
    is_pareto: bool = False


def get_part_price(part: Part, condition: str, fx_rate: float = 1.35) -> PartPrice:
    """Return the seed price for a part in the requested condition.

    ``condition="any"`` picks the cheapest available condition (new or used)
    for each part and records the chosen condition on the price row.
    """
    if condition == "new":
        price_cad = part.price_new_cad or 0
        resolved_condition = "new"
    elif condition == "any":
        candidates = []
        if part.price_new_cad is not None:
            candidates.append(("new", part.price_new_cad))
        if part.price_used_cad is not None:
            candidates.append(("used", part.price_used_cad))
        if candidates:
            resolved_condition, price_cad = min(candidates, key=lambda c: c[1])
        else:
            resolved_condition, price_cad = "new", 0.0
    else:
        price_cad = part.price_used_cad if part.price_used_cad is not None else (part.price_new_cad or 0) * 0.8
        resolved_condition = condition

    return PartPrice(
        part_id=part.part_id,
        condition=resolved_condition,
        price=price_cad,
        currency="CAD",
        region="toronto",
        shipping_cost=10.0 if price_cad > 100 else 5.0,
        source="seed",
        source_url=part.source_url,
        as_of=part.as_of,
        confidence="high",
    )


def compute_condition_mix(build: Build, condition: str) -> str:
    if condition == "any":
        return "mixed"
    return condition


def compute_knock_ons(build: Build) -> list[str]:
    knock_ons = []
    if build.cooler:
        knock_ons.append("cooler_added")
    part_power_map = load_part_power()
    total_load = sum(
        part_power_map.get(p.part_id, PartPower("", "", "", "", 0, 0, None, None, None, None, "", "")).load_w
        for p in build.get_all_parts()
    )
    required_w = int(total_load * 1.3)
    if build.psu.psu_wattage and build.psu.psu_wattage > required_w:
        knock_ons.append("psu_upsized")
    return knock_ons


def compute_performance_score(build: Build, benchmarks: dict) -> tuple[Optional[float], Optional[float], Optional[float]]:
    from pcvalue.compat import get_cpu_gaming_score, get_gpu_gaming_score, estimate_ram_channels

    cpu_score = get_cpu_gaming_score(build.cpu.part_id, benchmarks)
    gpu_score = get_gpu_gaming_score(build.gpu.part_id, benchmarks)

    ram_channels = estimate_ram_channels(build.ram, build.motherboard)
    if ram_channels < 2 and cpu_score is not None:
        cpu_score = cpu_score * 0.85
    if ram_channels < 2 and gpu_score is not None:
        gpu_score = gpu_score * 0.85

    if cpu_score is not None and gpu_score is not None:
        bottleneck_score = min(cpu_score, gpu_score)
    elif cpu_score is not None:
        bottleneck_score = cpu_score
    elif gpu_score is not None:
        bottleneck_score = gpu_score
    else:
        bottleneck_score = None

    return cpu_score, gpu_score, bottleneck_score


def score_build(
    build: Build,
    benchmarks: dict,
    condition: str,
    region: str = "toronto",
    ownership_years: float = 5.0,
    load_hours_per_week: float = 10.0,
    idle_hours_per_week: float = 20.0,
    fx_rate: float = 1.35,
    target_match: Optional[MatchResult] = None,
) -> ScoredBuild:
    part_prices = [get_part_price(p, condition, fx_rate) for p in build.get_all_parts()]

    tco_result = compute_tco(
        part_prices,
        region,
        load_hours_per_week=load_hours_per_week,
        idle_hours_per_week=idle_hours_per_week,
        ownership_years=ownership_years,
    )

    cpu_score, gpu_score, performance_score = compute_performance_score(build, benchmarks)

    value_score = None
    if performance_score is not None and tco_result.purchase_cost > 0:
        value_score = performance_score / tco_result.purchase_cost

    tco_value_score = None
    if performance_score is not None and tco_result.net_tco > 0:
        tco_value_score = performance_score / tco_result.net_tco

    meets_target = target_match.passed if target_match is not None else False
    failed_requirements = []
    if target_match is not None and not target_match.passed:
        failed_requirements = [f"{c.check_name}:{c.reason_code.value}" for c in target_match.failed_checks]

    return ScoredBuild(
        build=build,
        condition=condition,
        cpu_score=cpu_score,
        gpu_score=gpu_score,
        performance_score=performance_score,
        purchase_cost_cad=tco_result.purchase_cost,
        purchase_cost_usd=round(tco_result.purchase_cost / fx_rate, 2),
        tax_cost_cad=tco_result.tax_cost,
        shipping_cost_cad=tco_result.shipping_cost,
        electricity_cost_cad=tco_result.electricity_cost,
        resale_value_cad=tco_result.resale_value,
        net_tco_cad=tco_result.net_tco,
        net_tco_usd=round(tco_result.net_tco / fx_rate, 2),
        value_score=value_score,
        tco_value_score=tco_value_score,
        meets_target=meets_target,
        failed_requirements=failed_requirements,
        condition_mix=compute_condition_mix(build, condition),
        knock_ons=compute_knock_ons(build),
        upgrade_headroom={},
    )


def rank_builds(
    builds: list[ScoredBuild],
    rank_mode: str = "value",
    budget: Optional[float] = None,
    budget_basis: str = "purchase",
    currency: str = "CAD",
) -> list[ScoredBuild]:
    filtered = builds

    if budget is not None:
        if budget_basis == "tco":
            cost_attr = "net_tco_cad" if currency == "CAD" else "net_tco_usd"
        else:
            cost_attr = "purchase_cost_cad" if currency == "CAD" else "purchase_cost_usd"
        filtered = [b for b in builds if getattr(b, cost_attr) <= budget]

    if rank_mode == "net_tco":
        filtered = [b for b in filtered if b.meets_target]
        filtered.sort(key=lambda b: b.net_tco_cad if currency == "CAD" else b.net_tco_usd)
    elif rank_mode == "tco_value":
        filtered.sort(key=lambda b: (b.tco_value_score or -1), reverse=True)
    else:
        filtered.sort(key=lambda b: (b.value_score or -1), reverse=True)

    return filtered


def mark_pareto_frontier(builds: list[ScoredBuild], currency: str = "CAD") -> None:
    """Mark builds no other build dominates on cost and performance.

    A build is dominated when another build costs the same or less and has
    greater or equal performance, with at least one strict improvement.
    Exact ties on cost and performance are both kept. Builds with no
    performance score are never Pareto-optimal.
    """
    cost_attr = "purchase_cost_cad" if currency == "CAD" else "purchase_cost_usd"

    sorted_builds = sorted(
        builds,
        key=lambda b: (
            getattr(b, cost_attr),
            -(b.performance_score if b.performance_score is not None else float("-inf")),
        ),
    )

    max_perf_cheaper = float("-inf")
    index = 0
    while index < len(sorted_builds):
        cost = getattr(sorted_builds[index], cost_attr)
        group = []
        while index < len(sorted_builds) and getattr(sorted_builds[index], cost_attr) == cost:
            group.append(sorted_builds[index])
            index += 1

        scores = [b.performance_score for b in group if b.performance_score is not None]
        group_best = max(scores) if scores else None
        for b in group:
            if (
                b.performance_score is not None
                and b.performance_score == group_best
                and b.performance_score > max_perf_cheaper
            ):
                b.is_pareto = True
            else:
                b.is_pareto = False
        if group_best is not None and group_best > max_perf_cheaper:
            max_perf_cheaper = group_best
