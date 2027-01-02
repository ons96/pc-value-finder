"""Compatibility rules for PC builds."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from pcvalue.tco import PartPower, load_part_power

DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"


@dataclass
class Part:
    part_id: str
    part_type: str
    manufacturer: str
    model: str
    socket: Optional[str]
    chipset: Optional[str]
    form_factor: Optional[str]
    memory_type: Optional[str]
    max_memory_gb: Optional[int]
    memory_slots: Optional[int]
    memory_channels: Optional[int]
    max_memory_speed: Optional[int]
    tdp_w: Optional[int]
    has_stock_cooler: bool
    cooler_height_mm: Optional[int]
    gpu_length_mm: Optional[int]
    vram_gb: Optional[int]
    psu_wattage: Optional[int]
    psu_efficiency_tier: Optional[str]
    psu_connectors: Optional[str]
    storage_interface: Optional[str]
    storage_capacity_gb: Optional[int]
    case_max_gpu_length_mm: Optional[int]
    case_max_cooler_height_mm: Optional[int]
    case_form_factors: Optional[str]
    price_new_cad: Optional[float]
    price_used_cad: Optional[float]
    source_url: str
    as_of: str

    @classmethod
    def from_row(cls, row: dict) -> Part:
        def parse_int(key: str) -> Optional[int]:
            val = row.get(key, "").strip()
            return int(val) if val else None

        def parse_float(key: str) -> Optional[float]:
            val = row.get(key, "").strip()
            return float(val) if val else None

        def parse_bool(key: str) -> bool:
            val = row.get(key, "").strip().lower()
            return val in ("true", "1", "yes")

        return cls(
            part_id=row["part_id"],
            part_type=row["part_type"],
            manufacturer=row["manufacturer"],
            model=row["model"],
            socket=row.get("socket") or None,
            chipset=row.get("chipset") or None,
            form_factor=row.get("form_factor") or None,
            memory_type=row.get("memory_type") or None,
            max_memory_gb=parse_int("max_memory_gb"),
            memory_slots=parse_int("memory_slots"),
            memory_channels=parse_int("memory_channels"),
            max_memory_speed=parse_int("max_memory_speed"),
            tdp_w=parse_int("tdp_w"),
            has_stock_cooler=parse_bool("has_stock_cooler"),
            cooler_height_mm=parse_int("cooler_height_mm"),
            gpu_length_mm=parse_int("gpu_length_mm"),
            vram_gb=parse_int("vram_gb"),
            psu_wattage=parse_int("psu_wattage"),
            psu_efficiency_tier=row.get("psu_efficiency_tier") or None,
            psu_connectors=row.get("psu_connectors") or None,
            storage_interface=row.get("storage_interface") or None,
            storage_capacity_gb=parse_int("storage_capacity_gb"),
            case_max_gpu_length_mm=parse_int("case_max_gpu_length_mm"),
            case_max_cooler_height_mm=parse_int("case_max_cooler_height_mm"),
            case_form_factors=row.get("case_form_factors") or None,
            price_new_cad=parse_float("price_new_cad"),
            price_used_cad=parse_float("price_used_cad"),
            source_url=row["source_url"],
            as_of=row["as_of"],
        )


def load_parts(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, Part]:
    parts = {}
    parts_file = data_dir / "seed" / "parts.csv"
    with open(parts_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            part = Part.from_row(row)
            parts[part.part_id] = part
    return parts


def load_benchmarks(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, dict[str, float]]:
    """Load benchmarks, returning part_id -> {benchmark_name: score}."""
    benchmarks = {}
    bench_file = data_dir / "benchmarks" / "benchmarks.csv"
    with open(bench_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            part_id = row["part_id"]
            benchmark = row["benchmark"]
            score = float(row["score"])
            if part_id not in benchmarks:
                benchmarks[part_id] = {}
            benchmarks[part_id][benchmark] = score
    return benchmarks


def validate_benchmarks(data_dir: Path = DEFAULT_DATA_DIR) -> list[str]:
    """Validate benchmark CSV: required columns, no duplicate ids, positive scores."""
    errors = []
    bench_file = data_dir / "benchmarks" / "benchmarks.csv"
    if not bench_file.exists():
        return ["benchmarks file missing"]
    with open(bench_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required = {"part_id", "benchmark", "score", "source_url", "as_of"}
        if not required.issubset(set(reader.fieldnames or [])):
            errors.append("missing required columns")
            return errors
        seen = set()
        for row in reader:
            key = (row["part_id"], row["benchmark"])
            if key in seen:
                errors.append(f"duplicate id: {key}")
            seen.add(key)
            try:
                if float(row["score"]) <= 0:
                    errors.append(f"non-positive score: {key}")
            except ValueError:
                errors.append(f"invalid score: {key}")
    return errors


def get_cpu_gaming_score(part_id: str, benchmarks: dict[str, dict[str, float]]) -> Optional[float]:
    """Get the gaming composite score for a CPU."""
    return benchmarks.get(part_id, {}).get("gaming_composite")


def get_gpu_gaming_score(part_id: str, benchmarks: dict[str, dict[str, float]]) -> Optional[float]:
    """Get the gaming composite score for a GPU."""
    return benchmarks.get(part_id, {}).get("gaming_composite")


@dataclass
class Build:
    cpu: Part
    gpu: Part
    motherboard: Part
    ram: Part
    storage: Part
    psu: Part
    case: Part
    cooler: Optional[Part]
    fans: list[Part]

    def get_all_parts(self) -> list[Part]:
        parts = [self.cpu, self.gpu, self.motherboard, self.ram, self.storage, self.psu, self.case]
        if self.cooler:
            parts.append(self.cooler)
        parts.extend(self.fans)
        return parts

    def get_part_ids(self) -> list[str]:
        return [p.part_id for p in self.get_all_parts()]


def check_cpu_motherboard(cpu: Part, mb: Part) -> tuple[bool, str]:
    if cpu.socket and mb.socket and cpu.socket != mb.socket:
        return False, f"CPU socket {cpu.socket} != motherboard socket {mb.socket}"
    return True, ""


def check_ram_motherboard(ram: Part, mb: Part) -> tuple[bool, str]:
    if ram.memory_type and mb.memory_type and ram.memory_type != mb.memory_type:
        return False, f"RAM type {ram.memory_type} != motherboard type {mb.memory_type}"
    if mb.max_memory_gb and ram.storage_capacity_gb and ram.storage_capacity_gb > mb.max_memory_gb:
        return False, f"RAM capacity {ram.storage_capacity_gb}GB > motherboard max {mb.max_memory_gb}GB"
    return True, ""


def check_gpu_case(gpu: Part, case: Part) -> tuple[bool, str]:
    if gpu.gpu_length_mm and case.case_max_gpu_length_mm:
        if gpu.gpu_length_mm > case.case_max_gpu_length_mm:
            return False, f"GPU length {gpu.gpu_length_mm}mm > case max {case.case_max_gpu_length_mm}mm"
    return True, ""


def check_cooler_case(cooler: Part, case: Part) -> tuple[bool, str]:
    if cooler.cooler_height_mm and case.case_max_cooler_height_mm:
        if cooler.cooler_height_mm > case.case_max_cooler_height_mm:
            return False, f"Cooler height {cooler.cooler_height_mm}mm > case max {case.case_max_cooler_height_mm}mm"
    return True, ""


def check_motherboard_case(mb: Part, case: Part) -> tuple[bool, str]:
    if mb.form_factor and case.case_form_factors:
        supported = [f.strip() for f in case.case_form_factors.split(",")]
        if mb.form_factor not in supported:
            return False, f"Motherboard form factor {mb.form_factor} not supported by case (supports {supported})"
    return True, ""


def check_psu_wattage(build: Build, part_power_map: dict[str, PartPower]) -> tuple[bool, str, int]:
    total_load_w = 0
    for part in build.get_all_parts():
        if part.part_type == "PSU":
            continue
        pp = part_power_map.get(part.part_id)
        if pp:
            total_load_w += pp.load_w

    required_w = int(total_load_w * 1.3)
    if build.psu.psu_wattage and build.psu.psu_wattage < required_w:
        return False, f"PSU {build.psu.psu_wattage}W < required {required_w}W (with 30% headroom)", required_w
    return True, "", required_w


def check_psu_connectors(build: Build) -> tuple[bool, str]:
    if not build.psu.psu_connectors:
        return True, ""
    connectors = build.psu.psu_connectors.lower()
    gpu = build.gpu
    if gpu.vram_gb and gpu.vram_gb >= 12:
        if "8-pin pcie" not in connectors and "6+2 pin" not in connectors:
            return False, "GPU requires 8-pin PCIe connector not provided by PSU"
    return True, ""


def check_storage_motherboard(storage: Part, mb: Part) -> tuple[bool, str]:
    if storage.storage_interface and "nvme" in storage.storage_interface.lower():
        return True, ""
    return True, ""


def needs_aftermarket_cooler(cpu: Part) -> bool:
    return not cpu.has_stock_cooler


def estimate_ram_channels(ram: Part, mb: Part) -> int:
    if ram.memory_channels:
        return ram.memory_channels
    if mb.memory_channels:
        return mb.memory_channels
    return 2


def validate_build(build: Build, part_power_map: dict[str, PartPower]) -> tuple[bool, list[str]]:
    errors = []

    ok, msg = check_cpu_motherboard(build.cpu, build.motherboard)
    if not ok:
        errors.append(msg)

    ok, msg = check_ram_motherboard(build.ram, build.motherboard)
    if not ok:
        errors.append(msg)

    ok, msg = check_gpu_case(build.gpu, build.case)
    if not ok:
        errors.append(msg)

    if build.cooler:
        ok, msg = check_cooler_case(build.cooler, build.case)
        if not ok:
            errors.append(msg)

    ok, msg = check_motherboard_case(build.motherboard, build.case)
    if not ok:
        errors.append(msg)

    ok, msg, _ = check_psu_wattage(build, part_power_map)
    if not ok:
        errors.append(msg)

    ok, msg = check_psu_connectors(build)
    if not ok:
        errors.append(msg)

    ok, msg = check_storage_motherboard(build.storage, build.motherboard)
    if not ok:
        errors.append(msg)

    return len(errors) == 0, errors


def get_cooler_options(cpu: Part, parts: dict[str, Part], case: Part) -> list[Part]:
    coolers = []
    for part in parts.values():
        if part.part_type == "Cooler":
            if cpu.socket and part.socket and cpu.socket not in part.socket:
                continue
            ok, _ = check_cooler_case(part, case)
            if ok:
                coolers.append(part)
    return coolers


def get_fan_options(parts: dict[str, Part], count: int = 2) -> list[Part]:
    fans = [p for p in parts.values() if p.part_type == "Fan"]
    return fans[:count]


def compute_build_performance(build: Build, benchmarks: dict[str, dict[str, float]]) -> tuple[Optional[float], Optional[float], Optional[float]]:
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


def compute_upgrade_headroom(
    build: Build,
    parts: dict[str, Part],
    part_power_map: Optional[dict[str, PartPower]] = None,
) -> dict:
    headroom = {}

    if build.cpu.socket:
        cpu_upgrades = [
            p for p in parts.values()
            if p.part_type == "CPU" and p.socket == build.cpu.socket
            and p.tdp_w and build.cpu.tdp_w and p.tdp_w > build.cpu.tdp_w
        ]
        headroom["cpu_upgrades"] = len(cpu_upgrades)

    if build.motherboard.memory_slots and build.motherboard.max_memory_gb:
        max_ram_gb = build.motherboard.max_memory_gb
        # A RAM kit row records its stick count in memory_slots.
        slots_used = build.ram.memory_slots or 1
        slots_total = build.motherboard.memory_slots
        headroom["free_ram_slots"] = max(0, slots_total - slots_used)
        headroom["max_ram_gb"] = max_ram_gb

    if build.motherboard.form_factor:
        m2_slots = 2
        headroom["free_m2_slots"] = max(0, m2_slots - 1)

    if build.psu.psu_wattage:
        if part_power_map is None:
            part_power_map = load_part_power()
        ok, _, required_w = check_psu_wattage(build, part_power_map)
        headroom["psu_headroom_w"] = build.psu.psu_wattage - required_w

    return headroom


def enumerate_builds(
    parts: dict[str, Part],
    part_power_map: dict[str, PartPower],
    max_per_category: int = 5,
    condition: str = "new",
) -> list[Build]:
    cpus = [p for p in parts.values() if p.part_type == "CPU"][:max_per_category]
    gpus = [p for p in parts.values() if p.part_type == "GPU"][:max_per_category]
    mbs = [p for p in parts.values() if p.part_type == "Motherboard"][:max_per_category]
    rams = [p for p in parts.values() if p.part_type == "RAM"][:max_per_category]
    storages = [p for p in parts.values() if p.part_type == "SSD"][:max_per_category]
    psus = [p for p in parts.values() if p.part_type == "PSU"][:max_per_category]
    cases = [p for p in parts.values() if p.part_type == "Case"][:max_per_category]
    coolers = [p for p in parts.values() if p.part_type == "Cooler"]
    fans = [p for p in parts.values() if p.part_type == "Fan"]

    builds = []

    for cpu in cpus:
        for gpu in gpus:
            for mb in mbs:
                ok, _ = check_cpu_motherboard(cpu, mb)
                if not ok:
                    continue

                for ram in rams:
                    ok, _ = check_ram_motherboard(ram, mb)
                    if not ok:
                        continue

                    for storage in storages:
                        for psu in psus:
                            for case in cases:
                                ok, _ = check_gpu_case(gpu, case)
                                if not ok:
                                    continue
                                ok, _ = check_motherboard_case(mb, case)
                                if not ok:
                                    continue

                                cooler = None
                                if needs_aftermarket_cooler(cpu):
                                    cooler_options = get_cooler_options(cpu, parts, case)
                                    if cooler_options:
                                        cooler = cooler_options[0]
                                    else:
                                        continue

                                fan_options = get_fan_options(parts, 2)
                                if len(fan_options) < 2:
                                    continue

                                build = Build(
                                    cpu=cpu, gpu=gpu, motherboard=mb, ram=ram,
                                    storage=storage, psu=psu, case=case,
                                    cooler=cooler, fans=fan_options
                                )

                                ok, errors = validate_build(build, part_power_map)
                                if ok:
                                    builds.append(build)

    return builds