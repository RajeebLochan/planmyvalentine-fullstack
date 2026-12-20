from __future__ import annotations

import json
from typing import Any

from .schemas import PlanRequest, VerifiedVenue

SYSTEM_PROMPT = """You create practical, inclusive date itineraries for adults.
Return only data matching the supplied schema. Respect the requested currency,
total budget, allergies, dietary constraints, accessibility needs, setting, and
time window. Never suggest illegal, unsafe, explicit, manipulative, or
surveillance-based activities. Do not present relationship counselling.

Use a venue_id only when that exact ID appears in VERIFIED_VENUES. If no
suitable verified venue is present, use venue_id=null and describe a generic
activity without claiming a real business exists. Include realistic travel
time, no overlapping items, explicit assumptions, a useful backup, and a
weather-independent alternative. Costs must be non-negative and their sum must
not exceed the total budget. State each instruction once and keep descriptions
warm, specific, and concise."""


def build_user_input(request: PlanRequest, venues: list[VerifiedVenue]) -> str:
    payload: dict[str, Any] = request.model_dump(mode="json")
    safe_venues = [venue.model_dump(mode="json") for venue in venues]
    return (
        "PLAN_REQUIREMENTS\n"
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + "\nVERIFIED_VENUES\n"
        + json.dumps(safe_venues, ensure_ascii=False, separators=(",", ":"))
    )
