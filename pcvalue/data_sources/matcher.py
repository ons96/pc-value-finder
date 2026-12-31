"""Title-to-part_id matching logic."""
import re
from dataclasses import dataclass
from typing import Optional

from .models import PartMatch


@dataclass
class PartSpec:
    """Canonical part specification for matching."""
    part_id: str
    category: str  # cpu, gpu, motherboard, ram, storage, psu, case, cooler
    manufacturer: str
    model: str
    aliases: list[str] = None
    key_attributes: dict = None

    def __post_init__(self):
        if self.aliases is None:
            self.aliases = []
        if self.key_attributes is None:
            self.key_attributes = {}


def normalize_text(text: str) -> str:
    """Normalize text for matching: lowercase, remove special chars, collapse whitespace."""
    text = text.lower()
    text = re.sub(r'[^\w\s]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def extract_tokens(text: str) -> set[str]:
    """Extract meaningful tokens from text."""
    normalized = normalize_text(text)
    # Remove common noise words
    noise = {'the', 'a', 'an', 'for', 'with', 'and', 'or', 'new', 'used', 'open', 'box', 'refurbished', 'refurb', 'retail', 'bulk', 'oem', 'tray'}
    tokens = {t for t in normalized.split() if t not in noise and len(t) > 1}
    return tokens


def token_overlap_score(tokens1: set[str], tokens2: set[str]) -> float:
    """Jaccard similarity of token sets."""
    if not tokens1 or not tokens2:
        return 0.0
    intersection = tokens1 & tokens2
    union = tokens1 | tokens2
    return len(intersection) / len(union)


def match_title_to_part(title: str, part_catalog: dict[str, PartSpec]) -> PartMatch:
    """
    Match a raw listing title to a canonical part_id.
    Returns PartMatch with part_id, confidence, matched_fields, and reason.
    """
    title_tokens = extract_tokens(title)
    best_match: Optional[PartSpec] = None
    best_score = 0.0
    best_matched = {}

    for part_id, spec in part_catalog.items():
        # Build searchable tokens for this part
        part_tokens = set()
        part_tokens.update(extract_tokens(spec.manufacturer))
        part_tokens.update(extract_tokens(spec.model))
        for alias in spec.aliases:
            part_tokens.update(extract_tokens(alias))
        for attr_value in spec.key_attributes.values():
            if isinstance(attr_value, str):
                part_tokens.update(extract_tokens(attr_value))

        score = token_overlap_score(title_tokens, part_tokens)

        if score > best_score:
            best_score = score
            best_match = spec
            best_matched = {
                "manufacturer": spec.manufacturer,
                "model": spec.model,
                "matched_tokens": list(title_tokens & part_tokens),
            }

    if best_match and best_score >= 0.4:
        return PartMatch(
            part_id=best_match.part_id,
            confidence=min(best_score, 0.95),
            matched_fields=best_matched,
            reason=f"Token overlap score: {best_score:.2f}",
        )

    return PartMatch(
        part_id=None,
        confidence=0.0,
        reason=f"No match above threshold (best: {best_score:.2f})",
    )


def load_part_catalog(csv_path: str) -> dict[str, PartSpec]:
    """Load part catalog from CSV file."""
    import csv
    catalog = {}
    with open(csv_path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            part_id = row.get('part_id') or row.get('id')
            if not part_id:
                continue
            aliases = []
            if row.get('aliases'):
                aliases = [a.strip() for a in row['aliases'].split(';') if a.strip()]
            key_attrs = {}
            for k, v in row.items():
                if k not in ('part_id', 'id', 'category', 'manufacturer', 'model', 'aliases') and v:
                    key_attrs[k] = v
            catalog[part_id] = PartSpec(
                part_id=part_id,
                category=row.get('category', ''),
                manufacturer=row.get('manufacturer', ''),
                model=row.get('model', ''),
                aliases=aliases,
                key_attributes=key_attrs,
            )
    return catalog