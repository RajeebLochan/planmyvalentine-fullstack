from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VerifiedVenue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=80)
    area: str = Field(default="", max_length=120)
    price_level: int | None = None
    indoor_outdoor: str = Field(default="", max_length=40)
    dietary_support: list[str] = Field(default_factory=list, max_length=20)
    accessibility_information: str = Field(default="", max_length=500)

    @field_validator("dietary_support")
    @classmethod
    def limit_dietary_labels(cls, value: list[str]) -> list[str]:
        return [" ".join(str(item).split())[:80] for item in value]


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    occasion: str = Field(min_length=1, max_length=80)
    country: str = Field(default="India", max_length=80)
    city: str = Field(default="Bhubaneswar", min_length=1, max_length=120)
    area: str = Field(default="", max_length=120)
    start_location: str = Field(default="", max_length=200)
    setting: Literal["home", "online", "outside"] = "outside"
    travel_radius_km: int = Field(default=10, ge=0, le=100)
    date: date
    start_time: time
    duration_minutes: int = Field(default=180, ge=30, le=1440)
    timing_flexibility: Literal["fixed", "flexible"] = "fixed"
    day_part: Literal["morning", "afternoon", "evening", "night"] = "evening"
    total_budget: Decimal = Field(ge=0, le=10_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    transport_included: bool = True
    spending_level: str = Field(default="balanced", max_length=40)
    moods: list[str] = Field(default_factory=list, max_length=14)
    interests: list[str] = Field(default_factory=list, max_length=30)
    food_preferences: list[str] = Field(default_factory=list, max_length=30)
    dietary_preference: str = Field(default="", max_length=80)
    allergies: list[str] = Field(default_factory=list, max_length=20)
    activities_to_avoid: list[str] = Field(default_factory=list, max_length=30)
    accessibility_requirements: list[str] = Field(default_factory=list, max_length=20)
    transportation_mode: str = Field(default="walking/cab", max_length=80)
    indoor_outdoor: str = Field(default="either", max_length=40)
    alcohol_free: bool = False
    privacy_preference: str = Field(default="balanced", max_length=80)
    surprise_mode: bool = False
    additional_notes: str = Field(default="", max_length=1200)

    @field_validator("currency")
    @classmethod
    def normalise_currency(cls, value: str) -> str:
        return value.upper()


class ItineraryItemOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    order: int = Field(ge=1, le=30)
    start_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=800)
    venue_id: int | None = None
    estimated_cost: Decimal = Field(ge=0, le=10_000_000)
    travel_minutes: int = Field(default=0, ge=0, le=300)
    booking_required: bool = False
    map_query: str = Field(default="", max_length=300)
    what_to_carry: list[str] = Field(default_factory=list, max_length=20)
    backup_option: str = Field(default="", max_length=500)


class DatePlanOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=180)
    summary: str = Field(min_length=1, max_length=800)
    occasion: str = Field(min_length=1, max_length=80)
    mood: list[str] = Field(default_factory=list, max_length=14)
    city: str = Field(min_length=1, max_length=120)
    currency: str = Field(min_length=3, max_length=3)
    estimated_total: Decimal = Field(ge=0, le=10_000_000)
    budget_status: Literal["within_budget", "over_budget"]
    assumptions: list[str] = Field(default_factory=list, max_length=20)
    itinerary: list[ItineraryItemOutput] = Field(min_length=1, max_length=30)
    dress_suggestion: str = Field(default="", max_length=500)
    gift_suggestion: str = Field(default="", max_length=500)
    romantic_message: str = Field(default="", max_length=700)
    conversation_prompt: str = Field(default="", max_length=500)
    surprise_clue: str = Field(default="", max_length=500)
    checklist: list[str] = Field(default_factory=list, max_length=30)
    backup_plan: str = Field(default="", max_length=800)
    weather_independent_alternative: str = Field(default="", max_length=800)
    safety_notes: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("currency")
    @classmethod
    def normalise_currency(cls, value: str) -> str:
        return value.upper()


class UsageMetadata(BaseModel):
    request_id: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0


class PlanGenerationResult(BaseModel):
    plan: DatePlanOutput
    usage: UsageMetadata
