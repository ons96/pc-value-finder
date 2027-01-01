"""Tests for TCO calculations."""

import pytest
from pcvalue.tco import (
    RegionConfig,
    PartPower,
    PartPrice,
    DepreciationModel,
    compute_tco,
    calculate_electricity_cost,
    calculate_purchase_cost,
    calculate_resale_value,
    get_psu_efficiency,
    load_regions,
    load_part_power,
    DEFAULT_DEPRECIATION,
)


class TestRegionConfig:
    def test_load_regions(self):
        regions = load_regions()
        assert "toronto" in regions
        assert "vancouver" in regions
        assert "new_york" in regions

        toronto = regions["toronto"]
        assert toronto.currency == "CAD"
        assert toronto.electricity_price_per_kwh == 0.124
        assert toronto.tax_rate == 0.13
        assert toronto.tax_applies_to == "new"
        assert toronto.source_url
        assert toronto.as_of == "2024-11-01"


class TestPartPower:
    def test_load_part_power(self):
        parts = load_part_power()
        assert "cpu_amd_ryzen_7_7700x" in parts
        assert "psu_850w_gold" in parts

        cpu = parts["cpu_amd_ryzen_7_7700x"]
        assert cpu.idle_w == 8
        assert cpu.load_w == 105
        assert cpu.part_type == "CPU"

        psu = parts["psu_850w_gold"]
        assert psu.psu_efficiency_20 == 0.87
        assert psu.psu_efficiency_50 == 0.90
        assert psu.psu_efficiency_100 == 0.87


class TestPSUEfficiency:
    def test_gold_psu_explicit_points(self):
        psu = PartPower(
            part_id="psu_test",
            part_type="PSU",
            manufacturer="Test",
            model="Test",
            idle_w=0,
            load_w=850,
            psu_efficiency_tier="Gold",
            psu_efficiency_20=0.87,
            psu_efficiency_50=0.90,
            psu_efficiency_100=0.87,
            source_url="",
            as_of="2024-11-01",
        )
        assert get_psu_efficiency(psu, 0.1) == 0.87
        assert get_psu_efficiency(psu, 0.3) == 0.90
        assert get_psu_efficiency(psu, 0.8) == 0.87

    def test_bronze_psu_tier_fallback(self):
        psu = PartPower(
            part_id="psu_test",
            part_type="PSU",
            manufacturer="Test",
            model="Test",
            idle_w=0,
            load_w=750,
            psu_efficiency_tier="Bronze",
            psu_efficiency_20=None,
            psu_efficiency_50=None,
            psu_efficiency_100=None,
            source_url="",
            as_of="2024-11-01",
        )
        assert get_psu_efficiency(psu, 0.1) == 0.82
        assert get_psu_efficiency(psu, 0.3) == 0.85
        assert get_psu_efficiency(psu, 0.8) == 0.82

    def test_no_psu_default(self):
        assert get_psu_efficiency(None, 0.5) == 0.85


class TestElectricityCost:
    def test_worked_example_500w_at_90_percent(self):
        parts = [
            PartPower("p1", "GPU", "NVIDIA", "Test", 10, 500, None, None, None, None, "", "2024-11-01"),
        ]
        psu = PartPower(
            "psu", "PSU", "Test", "Test", 0, 1000, "Gold",
            0.87, 0.90, 0.87, "", "2024-11-01"
        )
        cost, breakdown = calculate_electricity_cost(
            parts, psu, load_hours_per_week=0, idle_hours_per_week=0,
            electricity_price_per_kwh=0.124, ownership_years=1
        )
        assert cost == 0.0

        cost, breakdown = calculate_electricity_cost(
            parts, psu, load_hours_per_week=1, idle_hours_per_week=0,
            electricity_price_per_kwh=1.0, ownership_years=1
        )
        load_wall_w = breakdown["load_wall_w"]
        assert abs(load_wall_w - 500 / 0.90) < 0.1

    def test_zero_use_case(self):
        parts = [
            PartPower("p1", "GPU", "NVIDIA", "Test", 10, 500, None, None, None, None, "", "2024-11-01"),
        ]
        cost, _ = calculate_electricity_cost(
            parts, None, load_hours_per_week=0, idle_hours_per_week=0,
            electricity_price_per_kwh=0.124, ownership_years=3
        )
        assert cost == 0.0

    def test_electricity_calculation(self):
        parts = [
            PartPower("cpu", "CPU", "AMD", "7700X", 8, 105, None, None, None, None, "", "2024-11-01"),
            PartPower("gpu", "GPU", "NVIDIA", "4070", 10, 200, None, None, None, None, "", "2024-11-01"),
        ]
        psu = PartPower(
            "psu", "PSU", "Corsair", "RM850x", 0, 850, "Gold",
            0.87, 0.90, 0.87, "", "2024-11-01"
        )
        cost, breakdown = calculate_electricity_cost(
            parts, psu, load_hours_per_week=20, idle_hours_per_week=50,
            electricity_price_per_kwh=0.124, ownership_years=3
        )
        assert cost > 0
        assert breakdown["total_load_dc_w"] == 305
        assert breakdown["total_idle_dc_w"] == 18
        assert breakdown["psu_efficiency_load"] == 0.90


class TestPurchaseCost:
    def test_tax_new_only(self):
        region = RegionConfig(
            "toronto", "CA", "CAD", 0.124, 0.13, "new",
            "https://example.com", "2024-11-01"
        )
        prices = [
            PartPrice("cpu", "new", 400, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high"),
            PartPrice("gpu", "used", 500, "CAD", "toronto", 15, "s", "u", "2024-11-01", "high"),
        ]
        subtotal, tax, shipping, bd = calculate_purchase_cost(prices, region)
        assert subtotal == 900
        assert tax == 400 * 0.13
        assert shipping == 25
        assert bd["tax_applies_to"] == "new"

    def test_tax_all(self):
        region = RegionConfig(
            "toronto", "CA", "CAD", 0.124, 0.13, "all",
            "https://example.com", "2024-11-01"
        )
        prices = [
            PartPrice("cpu", "new", 400, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high"),
            PartPrice("gpu", "used", 500, "CAD", "toronto", 15, "s", "u", "2024-11-01", "high"),
        ]
        _, tax, _, _ = calculate_purchase_cost(prices, region)
        assert tax == 900 * 0.13

    def test_tax_none(self):
        region = RegionConfig(
            "toronto", "CA", "CAD", 0.124, 0.13, "none",
            "https://example.com", "2024-11-01"
        )
        prices = [
            PartPrice("cpu", "new", 400, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high"),
        ]
        _, tax, _, _ = calculate_purchase_cost(prices, region)
        assert tax == 0


class TestResaleValue:
    def test_resale_calculation(self):
        prices = [
            PartPrice("cpu", "new", 400, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high"),
            PartPrice("gpu", "new", 600, "CAD", "toronto", 15, "s", "u", "2024-11-01", "high"),
        ]
        part_power = {
            "cpu": PartPower("cpu", "CPU", "AMD", "7700X", 8, 105, None, None, None, None, "", "2024-11-01"),
            "gpu": PartPower("gpu", "GPU", "NVIDIA", "4070", 10, 200, None, None, None, None, "", "2024-11-01"),
        }
        models = {
            "CPU": DepreciationModel("CPU", 0.15, "", "2024-11-01"),
            "GPU": DepreciationModel("GPU", 0.25, "", "2024-11-01"),
        }
        resale, bd = calculate_resale_value(prices, part_power, models, 3.0)
        expected_cpu = 400 * (1 - 0.15) ** 3
        expected_gpu = 600 * (1 - 0.25) ** 3
        assert abs(resale - (expected_cpu + expected_gpu)) < 0.01
        assert bd["cpu"]["resale_value"] == round(expected_cpu, 2)
        assert bd["gpu"]["resale_value"] == round(expected_gpu, 2)


class TestComputeTCO:
    def test_full_tco_computation(self):
        prices = [
            PartPrice("cpu_amd_ryzen_7_7700x", "new", 400, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high"),
            PartPrice("gpu_nvidia_rtx_4070", "new", 600, "CAD", "toronto", 15, "s", "u", "2024-11-01", "high"),
            PartPrice("mb_amd_b650", "new", 250, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high"),
            PartPrice("ram_ddr5_32gb_6000", "new", 150, "CAD", "toronto", 5, "s", "u", "2024-11-01", "high"),
            PartPrice("ssd_nvme_2tb", "new", 200, "CAD", "toronto", 5, "s", "u", "2024-11-01", "high"),
            PartPrice("psu_850w_gold", "new", 130, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high"),
            PartPrice("fan_case_120mm", "new", 30, "CAD", "toronto", 0, "s", "u", "2024-11-01", "high"),
        ]
        result = compute_tco(
            prices, "toronto",
            load_hours_per_week=20, idle_hours_per_week=50,
            ownership_years=3, upgrade_cost=0
        )
        assert result.currency == "CAD"
        assert result.purchase_cost == 1760
        assert result.tax_cost == 1760 * 0.13
        assert result.shipping_cost == 55
        assert result.electricity_cost > 0
        assert result.resale_value > 0
        assert result.net_tco == (
            result.purchase_cost + result.tax_cost + result.shipping_cost +
            result.electricity_cost - result.resale_value
        )

    def test_override_precedence(self):
        prices = [
            PartPrice("cpu_amd_ryzen_7_7700x", "new", 400, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high"),
        ]
        result = compute_tco(
            prices, "toronto",
            electricity_price_override=0.20,
            tax_rate_override=0.15
        )
        assert result.breakdown["electricity"]["electricity_price_per_kwh"] == 0.20
        assert result.breakdown["purchase"]["tax_rate"] == 0.15

    def test_unknown_region_raises(self):
        prices = [PartPrice("cpu", "new", 400, "CAD", "toronto", 10, "s", "u", "2024-11-01", "high")]
        with pytest.raises(ValueError, match="Unknown region"):
            compute_tco(prices, "unknown_region")


class TestDepreciationDefaults:
    def test_default_depreciation_rates_exist(self):
        for part_type in ["CPU", "GPU", "Motherboard", "RAM", "SSD", "PSU", "Fan", "Case", "Cooler"]:
            assert part_type in DEFAULT_DEPRECIATION
            assert 0 < DEFAULT_DEPRECIATION[part_type] < 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])