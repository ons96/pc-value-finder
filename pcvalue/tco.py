"""Total Cost of Ownership (TCO) calculations for PC builds."""

from __future__ import annotations

import csv
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"


@dataclass
class RegionConfig:
    region_id: str
    country: str
    currency: str
    electricity_price_per_kwh: float
    tax_rate: float
    tax_applies_to: str  # new, used, none
    source_url: str
    as_of: str

    @classmethod
    def from_row(cls, row: dict) -> RegionConfig:
        return cls(
            region_id=row["region_id"],
            country=row["country"],
            currency=row["currency"],
            electricity_price_per_kwh=float(row["electricity_price_per_kwh"]),
            tax_rate=float(row["tax_rate"]),
            tax_applies_to=row["tax_applies_to"],
            source_url=row["source_url"],
            as_of=row["as_of"],
        )


@dataclass
class PartPower:
    part_id: str
    part_type: str
    manufacturer: str
    model: str
    idle_w: float
    load_w: float
    psu_efficiency_tier: Optional[str]
    psu_efficiency_20: Optional[float]
    psu_efficiency_50: Optional[float]
    psu_efficiency_100: Optional[float]
    source_url: str
    as_of: str

    @classmethod
    def from_row(cls, row: dict) -> PartPower:
        def parse_float(key: str) -> Optional[float]:
            val = row.get(key, "").strip()
            return float(val) if val else None

        return cls(
            part_id=row["part_id"],
            part_type=row["part_type"],
            manufacturer=row["manufacturer"],
            model=row["model"],
            idle_w=float(row["idle_w"]),
            load_w=float(row["load_w"]),
            psu_efficiency_tier=row.get("psu_efficiency_tier") or None,
            psu_efficiency_20=parse_float("psu_efficiency_20"),
            psu_efficiency_50=parse_float("psu_efficiency_50"),
            psu_efficiency_100=parse_float("psu_efficiency_100"),
            source_url=row["source_url"],
            as_of=row["as_of"],
        )


@dataclass
class PartPrice:
    part_id: str
    condition: str  # new, used, open-box, refurb
    price: float
    currency: str
    region: str
    shipping_cost: float
    source: str
    source_url: str
    as_of: str
    confidence: str


@dataclass
class DepreciationModel:
    part_type: str
    annual_depreciation_rate: float
    source_url: str
    as_of: str


@dataclass
class TCOResult:
    purchase_cost: float
    tax_cost: float
    shipping_cost: float
    electricity_cost: float
    resale_value: float
    upgrade_cost: float
    net_tco: float
    currency: str
    breakdown: dict

    def to_dict(self) -> dict:
        return {
            "purchase_cost": round(self.purchase_cost, 2),
            "tax_cost": round(self.tax_cost, 2),
            "shipping_cost": round(self.shipping_cost, 2),
            "electricity_cost": round(self.electricity_cost, 2),
            "resale_value": round(self.resale_value, 2),
            "upgrade_cost": round(self.upgrade_cost, 2),
            "net_tco": round(self.net_tco, 2),
            "currency": self.currency,
            "breakdown": self.breakdown,
        }


def load_regions(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, RegionConfig]:
    regions = {}
    regions_file = data_dir / "regional" / "regions.csv"
    with open(regions_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            region = RegionConfig.from_row(row)
            regions[region.region_id] = region
    return regions


def load_part_power(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, PartPower]:
    parts = {}
    power_file = data_dir / "power" / "parts_power.csv"
    with open(power_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            part = PartPower.from_row(row)
            parts[part.part_id] = part
    return parts


def load_depreciation_models(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, DepreciationModel]:
    models = {}
    dep_file = data_dir / "regional" / "depreciation.csv"
    if dep_file.exists():
        with open(dep_file, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                models[row["part_type"]] = DepreciationModel(
                    part_type=row["part_type"],
                    annual_depreciation_rate=float(row["annual_depreciation_rate"]),
                    source_url=row["source_url"],
                    as_of=row["as_of"],
                )
    return models


DEFAULT_DEPRECIATION = {
    "CPU": 0.15,
    "GPU": 0.25,
    "Motherboard": 0.10,
    "RAM": 0.08,
    "SSD": 0.12,
    "PSU": 0.07,
    "Fan": 0.05,
    "Case": 0.03,
    "Cooler": 0.06,
}


def get_depreciation_rate(part_type: str, models: dict[str, DepreciationModel]) -> float:
    if part_type in models:
        return models[part_type].annual_depreciation_rate
    return DEFAULT_DEPRECIATION.get(part_type, 0.15)


def get_psu_efficiency(psu: Optional[PartPower], load_fraction: float) -> float:
    if psu is None:
        return 0.85
    if psu.psu_efficiency_20 is not None and psu.psu_efficiency_50 is not None and psu.psu_efficiency_100 is not None:
        if load_fraction <= 0.2:
            return psu.psu_efficiency_20
        elif load_fraction <= 0.5:
            return psu.psu_efficiency_50
        else:
            return psu.psu_efficiency_100
    tier = (psu.psu_efficiency_tier or "").lower()
    if "titanium" in tier:
        points = {0.2: 0.90, 0.5: 0.94, 1.0: 0.90}
    elif "platinum" in tier:
        points = {0.2: 0.89, 0.5: 0.92, 1.0: 0.89}
    elif "gold" in tier:
        points = {0.2: 0.87, 0.5: 0.90, 1.0: 0.87}
    elif "silver" in tier:
        points = {0.2: 0.85, 0.5: 0.88, 1.0: 0.85}
    elif "bronze" in tier:
        points = {0.2: 0.82, 0.5: 0.85, 1.0: 0.82}
    else:
        return 0.85
    if load_fraction <= 0.2:
        return points[0.2]
    elif load_fraction <= 0.5:
        return points[0.5]
    else:
        return points[1.0]


def calculate_electricity_cost(
    parts: list[PartPower],
    psu: Optional[PartPower],
    load_hours_per_week: float,
    idle_hours_per_week: float,
    electricity_price_per_kwh: float,
    ownership_years: float,
) -> tuple[float, dict]:
    total_load_w = sum(p.load_w for p in parts)
    total_idle_w = sum(p.idle_w for p in parts)

    load_fraction = total_load_w / (psu.load_w if psu and psu.load_w > 0 else 850) if psu else 0.5
    efficiency_load = get_psu_efficiency(psu, load_fraction)
    efficiency_idle = get_psu_efficiency(psu, 0.1)

    load_wall_w = total_load_w / efficiency_load
    idle_wall_w = total_idle_w / efficiency_idle

    weekly_kwh = (load_wall_w * load_hours_per_week + idle_wall_w * idle_hours_per_week) / 1000
    annual_kwh = weekly_kwh * 52
    total_kwh = annual_kwh * ownership_years
    electricity_cost = total_kwh * electricity_price_per_kwh

    breakdown = {
        "total_load_dc_w": round(total_load_w, 1),
        "total_idle_dc_w": round(total_idle_w, 1),
        "psu_efficiency_load": round(efficiency_load, 3),
        "psu_efficiency_idle": round(efficiency_idle, 3),
        "load_wall_w": round(load_wall_w, 1),
        "idle_wall_w": round(idle_wall_w, 1),
        "weekly_kwh": round(weekly_kwh, 3),
        "annual_kwh": round(annual_kwh, 1),
        "total_kwh": round(total_kwh, 1),
        "electricity_price_per_kwh": electricity_price_per_kwh,
    }

    return electricity_cost, breakdown


def calculate_purchase_cost(
    part_prices: list[PartPrice],
    region: RegionConfig,
) -> tuple[float, float, float, dict]:
    parts_subtotal = 0.0
    tax_cost = 0.0
    shipping_cost = 0.0

    for pp in part_prices:
        parts_subtotal += pp.price
        shipping_cost += pp.shipping_cost
        if region.tax_applies_to == "new" and pp.condition == "new":
            tax_cost += pp.price * region.tax_rate
        elif region.tax_applies_to == "used" and pp.condition in ("new", "used", "open-box", "refurb"):
            tax_cost += pp.price * region.tax_rate
        elif region.tax_applies_to == "all":
            tax_cost += pp.price * region.tax_rate

    breakdown = {
        "parts_subtotal": round(parts_subtotal, 2),
        "tax_rate": region.tax_rate,
        "tax_applies_to": region.tax_applies_to,
    }

    return parts_subtotal, tax_cost, shipping_cost, breakdown


def calculate_resale_value(
    part_prices: list[PartPrice],
    part_power_map: dict[str, PartPower],
    depreciation_models: dict[str, DepreciationModel],
    ownership_years: float,
) -> tuple[float, dict]:
    resale_value = 0.0
    breakdown = {}

    for pp in part_prices:
        part_power = part_power_map.get(pp.part_id)
        part_type = part_power.part_type if part_power else "Unknown"
        rate = get_depreciation_rate(part_type, depreciation_models)
        depreciated = pp.price * (1 - rate) ** ownership_years
        resale_value += depreciated
        breakdown[pp.part_id] = {
            "original_price": round(pp.price, 2),
            "part_type": part_type,
            "annual_depreciation_rate": rate,
            "ownership_years": ownership_years,
            "resale_value": round(depreciated, 2),
        }

    return resale_value, breakdown


def compute_tco(
    part_prices: list[PartPrice],
    region_id: str,
    load_hours_per_week: float = 20.0,
    idle_hours_per_week: float = 50.0,
    ownership_years: float = 3.0,
    upgrade_cost: float = 0.0,
    data_dir: Path = DEFAULT_DATA_DIR,
    electricity_price_override: Optional[float] = None,
    tax_rate_override: Optional[float] = None,
) -> TCOResult:
    regions = load_regions(data_dir)
    if region_id not in regions:
        raise ValueError(f"Unknown region: {region_id}")
    region = regions[region_id]

    if electricity_price_override is not None:
        region.electricity_price_per_kwh = electricity_price_override
    if tax_rate_override is not None:
        region.tax_rate = tax_rate_override

    part_power_map = load_part_power(data_dir)
    depreciation_models = load_depreciation_models(data_dir)

    parts_for_power = []
    psu = None
    for pp in part_prices:
        part_power = part_power_map.get(pp.part_id)
        if part_power:
            if part_power.part_type == "PSU":
                psu = part_power
            else:
                parts_for_power.append(part_power)

    purchase_cost, tax_cost, shipping_cost, purchase_breakdown = calculate_purchase_cost(part_prices, region)
    electricity_cost, electricity_breakdown = calculate_electricity_cost(
        parts_for_power, psu, load_hours_per_week, idle_hours_per_week,
        region.electricity_price_per_kwh, ownership_years
    )
    resale_value, resale_breakdown = calculate_resale_value(
        part_prices, part_power_map, depreciation_models, ownership_years
    )

    net_tco = purchase_cost + tax_cost + shipping_cost + electricity_cost - resale_value + upgrade_cost

    breakdown = {
        "purchase": purchase_breakdown,
        "electricity": electricity_breakdown,
        "resale": resale_breakdown,
        "assumptions": {
            "region": region_id,
            "load_hours_per_week": load_hours_per_week,
            "idle_hours_per_week": idle_hours_per_week,
            "ownership_years": ownership_years,
            "upgrade_cost": upgrade_cost,
        },
    }

    return TCOResult(
        purchase_cost=purchase_cost,
        tax_cost=tax_cost,
        shipping_cost=shipping_cost,
        electricity_cost=electricity_cost,
        resale_value=resale_value,
        upgrade_cost=upgrade_cost,
        net_tco=net_tco,
        currency=region.currency,
        breakdown=breakdown,
    )


def compute_tco_from_db(
    build_id: int,
    region_id: str,
    load_hours_per_week: float = 20.0,
    idle_hours_per_week: float = 50.0,
    ownership_years: float = 3.0,
    upgrade_cost: float = 0.0,
    db_path: Path = DEFAULT_DATA_DIR.parent / "out" / "pcvalue.sqlite",
    electricity_price_override: Optional[float] = None,
    tax_rate_override: Optional[float] = None,
) -> TCOResult:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT bp.part_id, bp.condition, bp.price, bp.currency, bp.region,
               bp.shipping_cost, bp.source, bp.source_url, bp.as_of, bp.confidence
        FROM build_parts bp
        WHERE bp.build_id = ?
    """, (build_id,))
    rows = cursor.fetchall()
    conn.close()

    part_prices = [PartPrice(**dict(row)) for row in rows]

    return compute_tco(
        part_prices, region_id, load_hours_per_week, idle_hours_per_week,
        ownership_years, upgrade_cost, DEFAULT_DATA_DIR,
        electricity_price_override, tax_rate_override
    )