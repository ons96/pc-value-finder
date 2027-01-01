"""Tests for pcvalue.requirements module."""

import pytest

from pcvalue import (
    BuildSpec,
    ReasonCode,
    list_games,
    list_software,
    match_direct,
    match_game,
    match_software,
)


def test_list_games():
    games = list_games()
    assert len(games) >= 10
    assert ("Cyberpunk 2077", "1440p", "high", 60) in games


def test_list_software():
    profiles = list_software()
    assert len(profiles) >= 5
    assert "video-edit-4k" in profiles
    assert "local-ai" in profiles


class TestMatchGame:
    def test_pass_all_checks(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=75,
            vram_gb=12,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is True
        assert len(result.failed_checks) == 0

    def test_fail_gpu_score_low(self):
        build = BuildSpec(
            gpu_score=60,
            cpu_score=75,
            vram_gb=12,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "gpu_score" in failed
        assert failed["gpu_score"].reason_code == ReasonCode.GPU_SCORE_LOW
        assert failed["gpu_score"].required == 75
        assert failed["gpu_score"].actual == 60

    def test_fail_cpu_score_low(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=60,
            vram_gb=12,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "cpu_score" in failed
        assert failed["cpu_score"].reason_code == ReasonCode.CPU_SCORE_LOW

    def test_fail_vram_low(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=75,
            vram_gb=8,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "vram_gb" in failed
        assert failed["vram_gb"].reason_code == ReasonCode.VRAM_LOW
        assert failed["vram_gb"].required == 12
        assert failed["vram_gb"].actual == 8

    def test_fail_ram_total_low(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=75,
            vram_gb=12,
            ram_total_gb=8,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "ram_total_gb" in failed
        assert failed["ram_total_gb"].reason_code == ReasonCode.RAM_TOTAL_LOW

    def test_missing_gpu_score_fails(self):
        build = BuildSpec(
            gpu_score=None,
            cpu_score=75,
            vram_gb=12,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "gpu_score" in failed
        assert failed["gpu_score"].reason_code == ReasonCode.MISSING_GPU_SCORE

    def test_missing_cpu_score_fails(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=None,
            vram_gb=12,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "cpu_score" in failed
        assert failed["cpu_score"].reason_code == ReasonCode.MISSING_CPU_SCORE

    def test_missing_vram_fails(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=75,
            vram_gb=None,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "vram_gb" in failed
        assert failed["vram_gb"].reason_code == ReasonCode.MISSING_VRAM

    def test_missing_ram_total_fails(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=75,
            vram_gb=12,
            ram_total_gb=None,
            ram_channels=2,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "ram_total_gb" in failed
        assert failed["ram_total_gb"].reason_code == ReasonCode.MISSING_RAM_TOTAL

    def test_single_channel_penalty_applied(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=75,
            vram_gb=12,
            ram_total_gb=16,
            ram_channels=1,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "gpu_score" in failed
        assert failed["gpu_score"].reason_code == ReasonCode.GPU_SCORE_LOW
        assert failed["gpu_score"].actual == pytest.approx(80 * 0.85)

    def test_single_channel_penalty_cpu(self):
        build = BuildSpec(
            gpu_score=90,
            cpu_score=70,
            vram_gb=12,
            ram_total_gb=16,
            ram_channels=1,
            storage_gb=1000,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "cpu_score" in failed
        assert failed["cpu_score"].actual == pytest.approx(70 * 0.85)

    def test_game_not_found(self):
        build = BuildSpec(
            gpu_score=90,
            cpu_score=80,
            vram_gb=16,
            ram_total_gb=32,
            ram_channels=2,
            storage_gb=2000,
        )
        result = match_game("Nonexistent Game", "1440p", "high", 60, build)
        assert result.passed is False
        assert len(result.failed_checks) == 1
        assert result.failed_checks[0].reason_code == ReasonCode.GAME_NOT_FOUND

    def test_multiple_failures_reported(self):
        build = BuildSpec(
            gpu_score=50,
            cpu_score=50,
            vram_gb=6,
            ram_total_gb=8,
            ram_channels=1,
            storage_gb=500,
        )
        result = match_game("Cyberpunk 2077", "1440p", "high", 60, build)
        assert result.passed is False
        assert len(result.failed_checks) >= 4
        names = {c.check_name for c in result.failed_checks}
        assert "gpu_score" in names
        assert "cpu_score" in names
        assert "vram_gb" in names
        assert "ram_total_gb" in names
        assert "ram_channels" in names


class TestMatchSoftware:
    def test_pass_video_edit_4k(self):
        build = BuildSpec(
            gpu_score=75,
            cpu_score=80,
            vram_gb=16,
            ram_total_gb=32,
            ram_channels=2,
            storage_gb=2000,
        )
        result = match_software("video-edit-4k", build)
        assert result.passed is True

    def test_fail_storage_low(self):
        build = BuildSpec(
            gpu_score=75,
            cpu_score=80,
            vram_gb=16,
            ram_total_gb=32,
            ram_channels=2,
            storage_gb=500,
        )
        result = match_software("video-edit-4k", build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "storage_gb" in failed
        assert failed["storage_gb"].reason_code == ReasonCode.STORAGE_LOW
        assert failed["storage_gb"].required == 2000

    def test_missing_storage_fails(self):
        build = BuildSpec(
            gpu_score=75,
            cpu_score=80,
            vram_gb=16,
            ram_total_gb=32,
            ram_channels=2,
            storage_gb=None,
        )
        result = match_software("video-edit-4k", build)
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "storage_gb" in failed
        assert failed["storage_gb"].reason_code == ReasonCode.MISSING_STORAGE

    def test_profile_not_found(self):
        build = BuildSpec(
            gpu_score=90,
            cpu_score=80,
            vram_gb=16,
            ram_total_gb=32,
            ram_channels=2,
            storage_gb=2000,
        )
        result = match_software("nonexistent-profile", build)
        assert result.passed is False
        assert result.failed_checks[0].reason_code == ReasonCode.PROFILE_NOT_FOUND


class TestMatchDirect:
    def test_pass_direct_thresholds(self):
        build = BuildSpec(
            gpu_score=70,
            cpu_score=65,
            vram_gb=10,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=500,
        )
        result = match_direct(
            min_gpu_score=65,
            min_cpu_score=60,
            min_vram_gb=8,
            min_ram_gb=16,
            min_storage_gb=500,
            build=build,
        )
        assert result.passed is True

    def test_fail_direct_gpu(self):
        build = BuildSpec(
            gpu_score=60,
            cpu_score=65,
            vram_gb=10,
            ram_total_gb=16,
            ram_channels=2,
            storage_gb=500,
        )
        result = match_direct(
            min_gpu_score=65,
            min_cpu_score=60,
            min_vram_gb=8,
            min_ram_gb=16,
            min_storage_gb=500,
            build=build,
        )
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "gpu_score" in failed
        assert failed["gpu_score"].reason_code == ReasonCode.GPU_SCORE_LOW

    def test_none_threshold_skipped(self):
        build = BuildSpec(
            gpu_score=50,
            cpu_score=50,
            vram_gb=4,
            ram_total_gb=8,
            ram_channels=2,
            storage_gb=256,
        )
        result = match_direct(
            min_gpu_score=None,
            min_cpu_score=None,
            min_vram_gb=None,
            min_ram_gb=None,
            min_storage_gb=None,
            build=build,
        )
        assert result.passed is True
        assert len(result.failed_checks) == 0

    def test_direct_with_single_channel_penalty(self):
        build = BuildSpec(
            gpu_score=80,
            cpu_score=80,
            vram_gb=10,
            ram_total_gb=16,
            ram_channels=1,
            storage_gb=500,
        )
        result = match_direct(
            min_gpu_score=70,
            min_cpu_score=70,
            min_vram_gb=8,
            min_ram_gb=16,
            min_storage_gb=500,
            build=build,
        )
        assert result.passed is False
        failed = {c.check_name: c for c in result.failed_checks}
        assert "gpu_score" in failed
        assert failed["gpu_score"].actual == pytest.approx(80 * 0.85)


class TestReasonCodes:
    def test_all_reason_codes_exist(self):
        codes = [
            "GPU_SCORE_LOW",
            "CPU_SCORE_LOW",
            "VRAM_LOW",
            "RAM_TOTAL_LOW",
            "RAM_CHANNELS_LOW",
            "STORAGE_LOW",
            "MISSING_GPU_SCORE",
            "MISSING_CPU_SCORE",
            "MISSING_VRAM",
            "MISSING_RAM_TOTAL",
            "MISSING_RAM_CHANNELS",
            "MISSING_STORAGE",
            "GAME_NOT_FOUND",
            "PROFILE_NOT_FOUND",
            "INVALID_TARGET",
        ]
        for code in codes:
            assert hasattr(ReasonCode, code)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])