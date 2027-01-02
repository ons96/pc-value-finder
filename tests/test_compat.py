"""Tests for pcvalue.compat module."""

import pytest
from pcvalue.compat import (
    Part,
    Build,
    load_parts,
    load_benchmarks,
    validate_benchmarks,
    check_cpu_motherboard,
    check_ram_motherboard,
    check_gpu_case,
    check_cooler_case,
    check_motherboard_case,
    check_psu_wattage,
    check_psu_connectors,
    needs_aftermarket_cooler,
    estimate_ram_channels,
    validate_build,
    enumerate_builds,
    compute_build_performance,
    compute_upgrade_headroom,
)
from pcvalue.tco import load_part_power


def test_load_parts():
    parts = load_parts()
    assert "cpu_amd_ryzen_7_7700x" in parts
    assert "gpu_nvidia_rtx_4070" in parts
    assert "mb_amd_b650" in parts

    cpu = parts["cpu_amd_ryzen_7_7700x"]
    assert cpu.part_type == "CPU"
    assert cpu.socket == "AM5"
    assert cpu.tdp_w == 105
    assert cpu.has_stock_cooler is False

    gpu = parts["gpu_nvidia_rtx_4070"]
    assert gpu.part_type == "GPU"
    assert gpu.vram_gb == 12
    assert gpu.gpu_length_mm is not None


def test_load_benchmarks():
    benchmarks = load_benchmarks()
    assert "cpu_amd_ryzen_7_7700x" in benchmarks
    assert "gpu_nvidia_rtx_4070" in benchmarks

    cpu_bench = benchmarks["cpu_amd_ryzen_7_7700x"]
    assert "gaming_composite" in cpu_bench
    assert cpu_bench["gaming_composite"] == 85

    gpu_bench = benchmarks["gpu_nvidia_rtx_4070"]
    assert "gaming_composite" in gpu_bench
    assert gpu_bench["gaming_composite"] == 75


def test_validate_benchmarks():
    errors = validate_benchmarks()
    assert errors == []


def test_check_cpu_motherboard():
    parts = load_parts()
    cpu = parts["cpu_amd_ryzen_7_7700x"]
    mb = parts["mb_amd_b650"]
    ok, msg = check_cpu_motherboard(cpu, mb)
    assert ok is True
    assert msg == ""

    cpu_intel = parts["cpu_intel_i5_13600k"]
    ok, msg = check_cpu_motherboard(cpu_intel, mb)
    assert ok is False
    assert "socket" in msg


def test_check_ram_motherboard():
    parts = load_parts()
    ram = parts["ram_ddr5_32gb_6000"]
    mb = parts["mb_amd_b650"]
    ok, msg = check_ram_motherboard(ram, mb)
    assert ok is True


def test_check_gpu_case():
    parts = load_parts()
    gpu = parts["gpu_nvidia_rtx_4070"]
    case = parts["case_mid_atx"]
    ok, msg = check_gpu_case(gpu, case)
    assert ok is True


def test_check_cooler_case():
    parts = load_parts()
    cooler = parts["cooler_air_tower"]
    case = parts["case_mid_atx"]
    ok, msg = check_cooler_case(cooler, case)
    assert ok is True


def test_check_motherboard_case():
    parts = load_parts()
    mb = parts["mb_amd_b650"]
    case = parts["case_mid_atx"]
    ok, msg = check_motherboard_case(mb, case)
    assert ok is True


def test_check_psu_wattage():
    parts = load_parts()
    part_power = load_part_power()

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
    ok, msg, required = check_psu_wattage(build, part_power)
    assert ok is True


def test_check_psu_connectors():
    parts = load_parts()
    psu = parts["psu_850w_gold"]
    gpu = parts["gpu_nvidia_rtx_4070"]

    from pcvalue.compat import Build
    cpu = parts["cpu_amd_ryzen_7_7700x"]
    mb = parts["mb_amd_b650"]
    ram = parts["ram_ddr5_32gb_6000"]
    storage = parts["ssd_nvme_2tb"]
    case = parts["case_mid_atx"]
    cooler = parts["cooler_air_tower"]
    fan = parts["fan_case_120mm"]

    build = Build(cpu, gpu, mb, ram, storage, psu, case, cooler, [fan, fan])
    ok, msg = check_psu_connectors(build)
    assert ok is True


def test_needs_aftermarket_cooler():
    parts = load_parts()
    cpu_no_cooler = parts["cpu_amd_ryzen_7_7700x"]
    cpu_with_cooler = parts["cpu_intel_i5_12400f"]

    assert needs_aftermarket_cooler(cpu_no_cooler) is True
    assert needs_aftermarket_cooler(cpu_with_cooler) is False


def test_estimate_ram_channels():
    parts = load_parts()
    ram = parts["ram_ddr5_32gb_6000"]
    mb = parts["mb_amd_b650"]
    channels = estimate_ram_channels(ram, mb)
    assert channels == 2


def test_validate_build():
    parts = load_parts()
    part_power = load_part_power()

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
    ok, errors = validate_build(build, part_power)
    assert ok is True
    assert len(errors) == 0


def test_enumerate_builds():
    parts = load_parts()
    part_power = load_part_power()

    builds = enumerate_builds(parts, part_power, max_per_category=2)
    assert len(builds) > 0

    for build in builds:
        ok, errors = validate_build(build, part_power)
        assert ok is True, f"Build validation failed: {errors}"


def test_compute_build_performance():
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
    cpu_score, gpu_score, bottleneck = compute_build_performance(build, benchmarks)

    assert cpu_score == 85
    assert gpu_score == 75
    assert bottleneck == 75


def test_compute_upgrade_headroom():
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
    headroom = compute_upgrade_headroom(build, parts)

    assert "cpu_upgrades" in headroom
    assert "free_ram_slots" in headroom
    assert "max_ram_gb" in headroom
    assert "free_m2_slots" in headroom
    assert "psu_headroom_w" in headroom


if __name__ == "__main__":
    pytest.main([__file__, "-v"])