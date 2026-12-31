"""Tests for title-to-part matching."""
import pytest
from pcvalue.data_sources.matcher import (
    PartSpec,
    normalize_text,
    extract_tokens,
    token_overlap_score,
    match_title_to_part,
    load_part_catalog,
)
from pcvalue.data_sources.models import PartMatch


def test_normalize_text():
    assert normalize_text("Intel Core i5-12600K") == "intel core i5 12600k"
    assert normalize_text("  RTX 4070  Ti  ") == "rtx 4070 ti"
    assert normalize_text("NEW! Intel i5-12600K (Retail)") == "new intel i5 12600k retail"


def test_extract_tokens():
    tokens = extract_tokens("Intel Core i5-12600K Processor")
    assert "intel" in tokens
    assert "core" in tokens
    assert "i5" in tokens
    assert "12600k" in tokens
    assert "processor" in tokens
    assert "the" not in tokens
    assert "new" not in tokens


def test_token_overlap_score():
    set1 = {"intel", "core", "i5", "12600k"}
    set2 = {"intel", "i5", "12600k", "processor"}
    score = token_overlap_score(set1, set2)
    assert score == 3 / 5  # 3 common, 5 total unique

    # No overlap
    assert token_overlap_score({"a", "b"}, {"c", "d"}) == 0.0

    # Empty sets
    assert token_overlap_score(set(), {"a"}) == 0.0
    assert token_overlap_score({"a"}, set()) == 0.0


def test_match_title_to_part():
    catalog = {
        "cpu_12600k": PartSpec(
            part_id="cpu_12600k",
            category="cpu",
            manufacturer="Intel",
            model="Core i5-12600K",
            aliases=["i5-12600K", "i5 12600K"],
        ),
        "gpu_4070": PartSpec(
            part_id="gpu_4070",
            category="gpu",
            manufacturer="NVIDIA",
            model="GeForce RTX 4070",
            aliases=["RTX 4070", "4070"],
        ),
    }

    # Exact match
    match = match_title_to_part("Intel Core i5-12600K Processor", catalog)
    assert match.part_id == "cpu_12600k"
    assert match.confidence > 0.7

    # Alias match
    match = match_title_to_part("i5 12600K Retail Box", catalog)
    assert match.part_id == "cpu_12600k"

    # GPU match
    match = match_title_to_part("NVIDIA GeForce RTX 4070 12GB", catalog)
    assert match.part_id == "gpu_4070"
    assert match.confidence > 0.6

    # No match
    match = match_title_to_part("Random unknown product XYZ", catalog)
    assert match.part_id is None
    assert match.confidence == 0.0


def test_load_part_catalog(tmp_path):
    csv_file = tmp_path / "catalog.csv"
    csv_file.write_text("""part_id,category,manufacturer,model,aliases
cpu_12600k,cpu,Intel,Core i5-12600K,"i5-12600K;i5 12600K"
gpu_4070,gpu,NVIDIA,GeForce RTX 4070,"RTX 4070;4070"
""")

    catalog = load_part_catalog(str(csv_file))
    assert len(catalog) == 2
    assert "cpu_12600k" in catalog
    assert "gpu_4070" in catalog
    assert catalog["cpu_12600k"].manufacturer == "Intel"
    assert catalog["cpu_12600k"].aliases == ["i5-12600K", "i5 12600K"]