"""Game and software requirement matcher for PC builds."""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any


class ReasonCode(Enum):
    """Reason codes for requirement check failures."""

    GPU_SCORE_LOW = "gpu_score_low"
    CPU_SCORE_LOW = "cpu_score_low"
    VRAM_LOW = "vram_low"
    RAM_TOTAL_LOW = "ram_total_low"
    RAM_CHANNELS_LOW = "ram_channels_low"
    STORAGE_LOW = "storage_low"
    MISSING_GPU_SCORE = "missing_gpu_score"
    MISSING_CPU_SCORE = "missing_cpu_score"
    MISSING_VRAM = "missing_vram"
    MISSING_RAM_TOTAL = "missing_ram_total"
    MISSING_RAM_CHANNELS = "missing_ram_channels"
    MISSING_STORAGE = "missing_storage"
    GAME_NOT_FOUND = "game_not_found"
    PROFILE_NOT_FOUND = "profile_not_found"
    INVALID_TARGET = "invalid_target"


@dataclass(frozen=True)
class RequirementThresholds:
    """Minimum requirements for a target."""

    min_gpu_score: float | None
    min_cpu_score: float | None
    min_vram_gb: float | None
    min_ram_gb: float | None
    min_storage_gb: float | None
    notes: str
    source_url: str
    as_of: str


@dataclass(frozen=True)
class BuildSpec:
    """PC build specifications for requirement checking."""

    gpu_score: float | None
    cpu_score: float | None
    vram_gb: float | None
    ram_total_gb: float | None
    ram_channels: int | None
    storage_gb: float | None


@dataclass(frozen=True)
class CheckResult:
    """Result of a single requirement check."""

    check_name: str
    passed: bool
    required: float | None
    actual: float | None
    reason_code: ReasonCode | None = None


@dataclass(frozen=True)
class MatchResult:
    """Overall result of matching a build against requirements."""

    passed: bool
    failed_checks: tuple[CheckResult, ...]
    target_description: str

    def __bool__(self) -> bool:
        return self.passed


DEFAULT_GAMES_CSV = Path(__file__).parent.parent / "data" / "requirements" / "games.csv"
DEFAULT_SOFTWARE_CSV = Path(__file__).parent.parent / "data" / "requirements" / "software.csv"

_SINGLE_CHANNEL_PENALTY = 0.15


def _load_games(path: Path) -> dict[tuple[str, str, str, int], RequirementThresholds]:
    """Load game requirements from CSV."""
    games: dict[tuple[str, str, str, int], RequirementThresholds] = {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            key = (row["game"], row["resolution"], row["settings"], int(row["target_fps"]))
            games[key] = RequirementThresholds(
                min_gpu_score=float(row["min_gpu_score"]) if row["min_gpu_score"] else None,
                min_cpu_score=float(row["min_cpu_score"]) if row["min_cpu_score"] else None,
                min_vram_gb=float(row["min_vram_gb"]) if row["min_vram_gb"] else None,
                min_ram_gb=float(row["min_ram_gb"]) if row["min_ram_gb"] else None,
                min_storage_gb=None,
                notes=row["notes"],
                source_url=row["source_url"],
                as_of=row["as_of"],
            )
    return games


def _load_software(path: Path) -> dict[str, RequirementThresholds]:
    """Load software profiles from CSV."""
    profiles: dict[str, RequirementThresholds] = {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            profiles[row["profile"]] = RequirementThresholds(
                min_gpu_score=float(row["min_gpu_score"]) if row["min_gpu_score"] else None,
                min_cpu_score=float(row["min_cpu_score"]) if row["min_cpu_score"] else None,
                min_vram_gb=float(row["min_vram_gb"]) if row["min_vram_gb"] else None,
                min_ram_gb=float(row["min_ram_gb"]) if row["min_ram_gb"] else None,
                min_storage_gb=float(row["min_storage_gb"]) if row["min_storage_gb"] else None,
                notes=row["notes"],
                source_url=row["source_url"],
                as_of=row["as_of"],
            )
    return profiles


_GAMES_CACHE: dict[tuple[str, str, str, int], RequirementThresholds] | None = None
_SOFTWARE_CACHE: dict[str, RequirementThresholds] | None = None


def _get_games() -> dict[tuple[str, str, str, int], RequirementThresholds]:
    global _GAMES_CACHE
    if _GAMES_CACHE is None:
        _GAMES_CACHE = _load_games(DEFAULT_GAMES_CSV)
    return _GAMES_CACHE


def _get_software() -> dict[str, RequirementThresholds]:
    global _SOFTWARE_CACHE
    if _SOFTWARE_CACHE is None:
        _SOFTWARE_CACHE = _load_software(DEFAULT_SOFTWARE_CSV)
    return _SOFTWARE_CACHE


def _apply_single_channel_penalty(score: float | None, ram_channels: int | None) -> float | None:
    """Apply single-channel memory penalty to a performance score."""
    if score is None or ram_channels is None:
        return score
    if ram_channels < 2:
        return score * (1.0 - _SINGLE_CHANNEL_PENALTY)
    return score


def _check_threshold(
    name: str,
    required: float | None,
    actual: float | None,
    reason_missing: ReasonCode,
    reason_low: ReasonCode,
) -> CheckResult:
    """Check if actual meets required threshold."""
    if required is None:
        return CheckResult(name, True, None, actual, None)
    if actual is None:
        return CheckResult(name, False, required, None, reason_missing)
    passed = actual >= required
    return CheckResult(
        name,
        passed,
        required,
        actual,
        None if passed else reason_low,
    )


def match_game(
    game: str,
    resolution: str,
    settings: str,
    target_fps: int,
    build: BuildSpec,
    games_csv: Path | None = None,
) -> MatchResult:
    """Match a build against a game target.

    Args:
        game: Game name (e.g., "Cyberpunk 2077")
        resolution: Resolution string (e.g., "1440p")
        settings: Settings preset (e.g., "high")
        target_fps: Target FPS (e.g., 60)
        build: BuildSpec with GPU/CPU scores, VRAM, RAM, storage
        games_csv: Optional override path to games CSV

    Returns:
        MatchResult with pass/fail and detailed check results.
    """
    games = _load_games(games_csv) if games_csv else _get_games()
    key = (game, resolution, settings, target_fps)
    if key not in games:
        return MatchResult(
            passed=False,
            failed_checks=(
                CheckResult(
                    "game_profile",
                    False,
                    None,
                    None,
                    ReasonCode.GAME_NOT_FOUND,
                ),
            ),
            target_description=f"{game} @ {resolution} {settings} {target_fps}fps",
        )

    req = games[key]

    gpu_score_adj = _apply_single_channel_penalty(build.gpu_score, build.ram_channels)
    cpu_score_adj = _apply_single_channel_penalty(build.cpu_score, build.ram_channels)

    checks = [
        _check_threshold(
            "gpu_score",
            req.min_gpu_score,
            gpu_score_adj,
            ReasonCode.MISSING_GPU_SCORE,
            ReasonCode.GPU_SCORE_LOW,
        ),
        _check_threshold(
            "cpu_score",
            req.min_cpu_score,
            cpu_score_adj,
            ReasonCode.MISSING_CPU_SCORE,
            ReasonCode.CPU_SCORE_LOW,
        ),
        _check_threshold(
            "vram_gb",
            req.min_vram_gb,
            build.vram_gb,
            ReasonCode.MISSING_VRAM,
            ReasonCode.VRAM_LOW,
        ),
        _check_threshold(
            "ram_total_gb",
            req.min_ram_gb,
            build.ram_total_gb,
            ReasonCode.MISSING_RAM_TOTAL,
            ReasonCode.RAM_TOTAL_LOW,
        ),
    ]

    if build.ram_channels is not None and req.min_ram_gb is not None:
        checks.append(
            _check_threshold(
                "ram_channels",
                2,
                build.ram_channels,
                ReasonCode.MISSING_RAM_CHANNELS,
                ReasonCode.RAM_CHANNELS_LOW,
            )
        )

    failed = tuple(c for c in checks if not c.passed)
    return MatchResult(
        passed=len(failed) == 0,
        failed_checks=failed,
        target_description=f"{game} @ {resolution} {settings} {target_fps}fps",
    )


def match_software(
    profile: str,
    build: BuildSpec,
    software_csv: Path | None = None,
) -> MatchResult:
    """Match a build against a software profile.

    Args:
        profile: Software profile name (e.g., "video-edit-4k")
        build: BuildSpec with GPU/CPU scores, VRAM, RAM, storage
        software_csv: Optional override path to software CSV

    Returns:
        MatchResult with pass/fail and detailed check results.
    """
    profiles = _load_software(software_csv) if software_csv else _get_software()
    if profile not in profiles:
        return MatchResult(
            passed=False,
            failed_checks=(
                CheckResult(
                    "software_profile",
                    False,
                    None,
                    None,
                    ReasonCode.PROFILE_NOT_FOUND,
                ),
            ),
            target_description=f"software: {profile}",
        )

    req = profiles[profile]

    gpu_score_adj = _apply_single_channel_penalty(build.gpu_score, build.ram_channels)
    cpu_score_adj = _apply_single_channel_penalty(build.cpu_score, build.ram_channels)

    checks = [
        _check_threshold(
            "gpu_score",
            req.min_gpu_score,
            gpu_score_adj,
            ReasonCode.MISSING_GPU_SCORE,
            ReasonCode.GPU_SCORE_LOW,
        ),
        _check_threshold(
            "cpu_score",
            req.min_cpu_score,
            cpu_score_adj,
            ReasonCode.MISSING_CPU_SCORE,
            ReasonCode.CPU_SCORE_LOW,
        ),
        _check_threshold(
            "vram_gb",
            req.min_vram_gb,
            build.vram_gb,
            ReasonCode.MISSING_VRAM,
            ReasonCode.VRAM_LOW,
        ),
        _check_threshold(
            "ram_total_gb",
            req.min_ram_gb,
            build.ram_total_gb,
            ReasonCode.MISSING_RAM_TOTAL,
            ReasonCode.RAM_TOTAL_LOW,
        ),
        _check_threshold(
            "storage_gb",
            req.min_storage_gb,
            build.storage_gb,
            ReasonCode.MISSING_STORAGE,
            ReasonCode.STORAGE_LOW,
        ),
    ]

    if build.ram_channels is not None and req.min_ram_gb is not None:
        checks.append(
            _check_threshold(
                "ram_channels",
                2,
                build.ram_channels,
                ReasonCode.MISSING_RAM_CHANNELS,
                ReasonCode.RAM_CHANNELS_LOW,
            )
        )

    failed = tuple(c for c in checks if not c.passed)
    return MatchResult(
        passed=len(failed) == 0,
        failed_checks=failed,
        target_description=f"software: {profile}",
    )


def match_direct(
    min_gpu_score: float | None,
    min_cpu_score: float | None,
    min_vram_gb: float | None,
    min_ram_gb: float | None,
    min_storage_gb: float | None,
    build: BuildSpec,
    description: str = "direct thresholds",
) -> MatchResult:
    """Match a build against direct threshold values.

    Args:
        min_gpu_score: Minimum GPU score (None to skip)
        min_cpu_score: Minimum CPU score (None to skip)
        min_vram_gb: Minimum VRAM in GB (None to skip)
        min_ram_gb: Minimum system RAM in GB (None to skip)
        min_storage_gb: Minimum storage in GB (None to skip)
        build: BuildSpec with GPU/CPU scores, VRAM, RAM, storage
        description: Human-readable description of the target

    Returns:
        MatchResult with pass/fail and detailed check results.
    """
    gpu_score_adj = _apply_single_channel_penalty(build.gpu_score, build.ram_channels)
    cpu_score_adj = _apply_single_channel_penalty(build.cpu_score, build.ram_channels)

    checks = [
        _check_threshold(
            "gpu_score",
            min_gpu_score,
            gpu_score_adj,
            ReasonCode.MISSING_GPU_SCORE,
            ReasonCode.GPU_SCORE_LOW,
        ),
        _check_threshold(
            "cpu_score",
            min_cpu_score,
            cpu_score_adj,
            ReasonCode.MISSING_CPU_SCORE,
            ReasonCode.CPU_SCORE_LOW,
        ),
        _check_threshold(
            "vram_gb",
            min_vram_gb,
            build.vram_gb,
            ReasonCode.MISSING_VRAM,
            ReasonCode.VRAM_LOW,
        ),
        _check_threshold(
            "ram_total_gb",
            min_ram_gb,
            build.ram_total_gb,
            ReasonCode.MISSING_RAM_TOTAL,
            ReasonCode.RAM_TOTAL_LOW,
        ),
        _check_threshold(
            "storage_gb",
            min_storage_gb,
            build.storage_gb,
            ReasonCode.MISSING_STORAGE,
            ReasonCode.STORAGE_LOW,
        ),
    ]

    if build.ram_channels is not None and min_ram_gb is not None:
        checks.append(
            _check_threshold(
                "ram_channels",
                2,
                build.ram_channels,
                ReasonCode.MISSING_RAM_CHANNELS,
                ReasonCode.RAM_CHANNELS_LOW,
            )
        )

    failed = tuple(c for c in checks if not c.passed)
    return MatchResult(
        passed=len(failed) == 0,
        failed_checks=failed,
        target_description=description,
    )


def list_games() -> list[tuple[str, str, str, int]]:
    """List all available game targets."""
    return sorted(_get_games().keys())


def list_software() -> list[str]:
    """List all available software profiles."""
    return sorted(_get_software().keys())