from __future__ import annotations
import re


def generate_attribution_token(experiment_id: str, variant_id: str) -> str:
    """Generate hidden attribution token for email drafts."""
    return f"<!-- sc:exp={experiment_id};var={variant_id} -->"


def extract_attribution_token(text: str) -> dict[str, str] | None:
    """Extract experiment/variant IDs from an attribution token in text."""
    pattern = r"<!-- sc:exp=([a-f0-9-]+);var=([a-f0-9-]+) -->"
    match = re.search(pattern, text)
    if match:
        return {"experiment_id": match.group(1), "variant_id": match.group(2)}
    return None


def build_hubspot_properties(experiment_id: str, variant_id: str) -> dict[str, str]:
    """Build HubSpot custom properties for experiment tracking."""
    return {
        "last_outreach_experiment_id": experiment_id,
        "last_outreach_variant_id": variant_id,
    }
