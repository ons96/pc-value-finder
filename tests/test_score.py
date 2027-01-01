"""Tests for pcvalue.score module."""

import pytest
from pcvalue.compat import Build, Part, load_parts, load_benchmarks
from pcvalue.score import (
    ScoredBuild,
    get_part_price,
    compute_condition_mix,
    compute_knock_ons,
    compute_performance_score,
    score_build,
    rank_builds,
    mark_pareto_frontier,
)
from pcvalue.requirements import BuildSpec, match_game
from pcvalue.tco import load_part_power


def test_get_part_price():
    parts = load_parts()
    cpu = parts["cpu_amd_ryzen_7_7700x"]

    price_new = get_part_price(cpu, "new")
    assert price_new.condition == "new"
    assert price_new.price == 400
    assert price_new.currency == "CAD"

    price_used = get_part_price(cpu, "used")
    assert price_used.condition == "used"
    assert price_used.price == 320


def test_compute_condition_mix():
    parts = load_parts()
    cpu = parts["cpu_amd_ryzen_7_7700x"]
    gpu = parts["gpu_nvidia_rtx_4070"]
    mb = parts["mb_amd_b650"]
    ram = parts["ram_ddr5_32gb_6000"]
    storage = parts["ssd_nvme_2tb"]
    psu = parts["psu_850w_gold"]
    case = parts["case_mid_atx"]
    cooler = parts["cooler_air_tower"]
    fan = parts["fan_case_120mm"]

    build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])

    assert compute_condition_mix(build, "new") == "new"
    assert compute_condition_mix(build, "used") == "used"
    assert compute_condition_mix(build, "any") == "mixed"


def test_compute_knock_ons():
    parts = load_parts()
    cpu = parts["cpu_amd_ryzen_7_7700x"]
    gpu = parts["gpu_nvidia_rtx_4070"]
    mb = parts["mb_amd_b650"]
    ram = parts["ram_ddr5_32gb_6000"]
    storage = parts["ssd_nvme_2tb"]
    psu = parts["psu_850w_gold"]
    case = parts["case_mid_atx"]
    cooler = parts["cooler_air_tower"]
    fan = parts["fan_case_120mm"]

    build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])
    knock_ons = compute_knock_ons(build)

    assert "cooler_added" in knock_ons


def test_compute_performance_score():
    parts = load_parts()
    benchmarks = load_benchmarks()

    cpu = parts["cpu_amd_ryzen_7_7700x"]
    gpu = parts["gpu_nvidia_rtx_4070"]
    mb = parts["mb_amd_b650"]
    ram = parts["ram_ddr5_32gb_6000"]
    storage = parts["ssd_nvme_2tb"]
    psu = parts["psu_850w_gold"]
    case = parts["case_mid_atx"]
    cooler = parts["cooler_air_tower"]
    fan = parts["fan_case_120mm"]

    build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])
    cpu_score, gpu_score, perf = compute_performance_score(build, benchmarks)

    assert cpu_score == 85
    assert gpu_score == 75
    assert perf == 75


def test_compute_performance_score_single_channel_penalty():
    parts = load_parts()
    benchmarks = load_benchmarks()

    cpu = parts["cpu_amd_ryzen_7_7700x"]
    gpu = parts["gpu_nvidia_rtx_4070"]
    mb = parts["mb_amd_b650"]
    ram = parts["ram_ddr5_16gb_6000"]
    storage = parts["ssd_nvme_2tb"]
    psu = parts["psu_850w_gold"]
    case = parts["case_mid_atx"]
    cooler = parts["cooler_air_tower"]
    fan = parts["fan_case_120mm"]

    build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])
    cpu_score, gpu_score, perf = compute_performance_score(build, benchmarks)

    assert cpu_score == pytest.approx(85 * 0.85)
    assert gpu_score == pytest.approx(75 * 0.85)
    assert perf == pytest.approx(75 * 0.85)


def test_score_build():
    parts = load_parts()
    benchmarks = load_benchmarks()

    cpu = parts["cpu_amd_ryzen_7_7700x"]
    gpu = parts["gpu_nvidia_rtx_4070"]
    mb = parts["mb_amd_b650"]
    ram = parts["ram_ddr5_32gb_6000"]
    storage = parts["ssd_nvme_2tb"]
    psu = parts["psu_850w_gold"]
    case = parts["case_mid_atx"]
    cooler = parts["cooler_air_tower"]
    fan = parts["fan_case_120mm"]

    build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])

    build_spec = BuildSpec(
        gpu_score=75,
        cpu_score=85,
        vram_gb=12,
        ram_total_gb=32,
        ram_channels=2,
        storage_gb=2000,
    )
    target_match = match_game("Cyberpunk 2077", "1440p", "high", 60, build_spec)

    scored = score_build(
        build,
        benchmarks,
        "new",
        region="toronto",
        ownership_years=5.0,
        load_hours_per_week=10.0,
        idle_hours_per_week=20.0,
        fx_rate=1.35,
        target_match=target_match,
    )

    assert isinstance(scored, ScoredBuild)
    assert scored.performance_score == 75
    assert scored.purchase_cost_cad > 0
    assert scored.net_tco_cad > 0
    assert scored.value_score is not None
    assert scored.tco_value_score is not None
    assert scored.meets_target is True
    assert scored.condition_mix == "new"
    assert "cooler_added" in scored.knock_ons


def test_score_build_fails_target():
    parts = load_parts()
    benchmarks = load_benchmarks()

    cpu = parts["cpu_amd_ryzen_7_7700x"]
    gpu = parts["gpu_nvidia_rtx_4070"]
    mb = parts["mb_amd_b650"]
    ram = parts["ram_ddr5_32gb_6000"]
    storage = parts["ssd_nvme_2tb"]
    psu = parts["psu_850w_gold"]
    case = parts["case_mid_atx"]
    cooler = parts["cooler_air_tower"]
    fan = parts["fan_case_120mm"]

    build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])

    build_spec = BuildSpec(
        gpu_score=50,
        cpu_score=50,
        vram_gb=8,
        ram_total_gb=16,
        ram_channels=2,
        storage_gb=1000,
    )
    target_match = match_game("Cyberpunk 2077", "1440p", "high", 60, build_spec)

    scored = score_build(
        build,
        benchmarks,
        "new",
        region="toronto",
        ownership_years=5.0,
        load_hours_per_week=10.0,
        idle_hours_per_week=20.0,
        fx_rate=1.35,
        target_match=target_match,
    )

    assert scored.meets_target is False
    assert len(scored.failed_requirements) > 0


def test_rank_builds_value():
    parts = load_parts()
    benchmarks = load_benchmarks()

    scored_builds = []
    for i in range(3):
        cpu = parts["cpu_amd_ryzen_7_7700x"]
        gpu = parts["gpu_nvidia_rtx_4070"]
        mb = parts["mb_amd_b650"]
        ram = parts["ram_ddr5_32gb_6000"]
        storage = parts["ssd_nvme_2tb"]
        psu = parts["psu_850w_gold"]
        case = parts["case_mid_atx"]
        cooler = parts["cooler_air_tower"]
        fan = parts["fan_case_120mm"]

        build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])
        build_spec = BuildSpec(
            gpu_score=75,
            cpu_score=85,
            vram_gb=12,
            ram_total_gb=32,
            ram_channels=2,
            storage_gb=2000,
        )
        target_match = match_game("Cyberpunk 2077", "1440p", "high", 60, build_spec)
        scored = score_build(
            build, benchmarks, "new", target_match=target_match
        )
        scored_builds.append(scored)

    ranked = rank_builds(scored_builds, "value", budget=None, budget_basis="purchase", currency="CAD")
    assert len(ranked) == 3


def test_rank_builds_budget_filter():
    parts = load_parts()
    benchmarks = load_benchmarks()

    scored_builds = []
    for i in range(3):
        cpu = parts["cpu_amd_ryzen_7_7700x"]
        gpu = parts["gpu_nvidia_rtx_4070"]
        mb = parts["mb_amd_b650"]
        ram = parts["ram_ddr5_32gb_6000"]
        storage = parts["ssd_nvme_2tb"]
        psu = parts["psu_850w_gold"]
        case = parts["case_mid_atx"]
        cooler = parts["cooler_air_tower"]
        fan = parts["fan_case_120mm"]

        build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])
        build_spec = BuildSpec(
            gpu_score=75,
            cpu_score=85,
            vram_gb=12,
            ram_total_gb=32,
            ram_channels=2,
            storage_gb=2000,
        )
        target_match = match_game("Cyberpunk 2077", "1440p", "high", 60, build_spec)
        scored = score_build(
            build, benchmarks, "new", target_match=target_match
        )
        scored_builds.append(scored)

    ranked = rank_builds(scored_builds, "value", budget=1000, budget_basis="purchase", currency="CAD")
    assert len(ranked) == 0

    ranked = rank_builds(scored_builds, "value", budget=5000, budget_basis="purchase", currency="CAD")
    assert len(ranked) == 3


def test_rank_builds_net_tco_only_meets_target():
    parts = load_parts()
    benchmarks = load_benchmarks()

    scored_builds = []

    build_spec_pass = BuildSpec(
        gpu_score=75,
        cpu_score=85,
        vram_gb=12,
        ram_total_gb=32,
        ram_channels=2,
        storage_gb=2000,
    )
    target_match_pass = match_game("Cyberpunk 2077", "1440p", "high", 60, build_spec_pass)

    build_spec_fail = BuildSpec(
        gpu_score=50,
        cpu_score=50,
        vram_gb=8,
        ram_total_gb=16,
        ram_channels=2,
        storage_gb=1000,
    )
    target_match_fail = match_game("Cyberpunk 2077", "1440p", "high", 60, build_spec_fail)

    for target_match in [target_match_pass, target_match_fail]:
        cpu = parts["cpu_amd_ryzen_7_7700x"]
        gpu = parts["gpu_nvidia_rtx_4070"]
        mb = parts["mb_amd_b650"]
        ram = parts["ram_ddr5_32gb_6000"]
        storage = parts["ssd_nvme_2tb"]
        psu = parts["psu_850w_gold"]
        case = parts["case_mid_atx"]
        cooler = parts["cooler_air_tower"]
        fan = parts["fan_case_120mm"]

        build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])
        scored = score_build(
            build, benchmarks, "new", target_match=target_match
        )
        scored_builds.append(scored)

    ranked = rank_builds(scored_builds, "net_tco", budget=None, budget_basis="purchase", currency="CAD")
    assert len(ranked) == 1
    assert ranked[0].meets_target is True


def test_mark_pareto_frontier():
    parts = load_parts()
    benchmarks = load_benchmarks()

    scored_builds = []
    for perf, cost in [(50, 1000), (75, 1500), (60, 1200), (80, 2000), (70, 1800)]:
        cpu = parts["cpu_amd_ryzen_7_7700x"]
        gpu = parts["gpu_nvidia_rtx_4070"]
        mb = parts["mb_amd_b650"]
        ram = parts["ram_ddr5_32gb_6000"]
        storage = parts["ssd_nvme_2tb"]
        psu = parts["psu_850w_gold"]
        case = parts["case_mid_atx"]
        cooler = parts["cooler_air_tower"]
        fan = parts["fan_case_120mm"]

        build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])
        build_spec = BuildSpec(
            gpu_score=perf,
            cpu_score=perf,
            vram_gb=12,
            ram_total_gb=32,
            ram_channels=2,
            storage_gb=2000,
        )
        target_match = match_game("Cyberpunk 2077", "1440p", "high", 60, build_spec)
        scored = score_build(
            build, benchmarks, "new", target_match=target_match
        )
        scored.performance_score = perf
        scored.purchase_cost_cad = cost
        scored_builds.append(scored)

    mark_pareto_frontier(scored_builds, "CAD")

    pareto_count = sum(1 for b in scored_builds if b.is_pareto)
    assert pareto_count > 0

    sorted_builds = sorted(scored_builds, key=lambda b: b.purchase_cost_cad)
    max_perf = -1
    for b in sorted_builds:
        if b.performance_score >= max_perf:
            assert b.is_pareto is True
            max_perf = b.performance_score
        else:
            assert b.is_pareto is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])