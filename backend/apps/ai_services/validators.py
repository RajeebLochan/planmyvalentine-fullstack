from __future__ import annotations

import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from pydantic import ValidationError

from .schemas import DatePlanOutput, PlanRequest, VerifiedVenue


class PlanValidationError(ValueError):
    """Raised when generated output cannot be safely repaired."""


def _normalised(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.lower()).split())


def _item_text(item) -> str:
    return _normalised(
        " ".join(
            (
                item.title,
                item.category,
                item.description,
                item.backup_option,
                " ".join(item.what_to_carry),
            )
        )
    )


def _contains_constraint(text: str, constraint: str) -> bool:
    phrase = _normalised(constraint)
    return bool(phrase and re.search(rf"\b{re.escape(phrase)}\b", text))


def _append_unique(items: list[str], value: str, *, limit: int = 20) -> None:
    if value not in items and len(items) < limit:
        items.append(value)


def _validate_personal_constraints(
    plan: DatePlanOutput,
    request: PlanRequest,
    allowed_venues: dict[int, VerifiedVenue],
) -> None:
    itinerary_text = " ".join(_item_text(item) for item in plan.itinerary)

    for avoided in request.activities_to_avoid:
        if _contains_constraint(itinerary_text, avoided):
            raise PlanValidationError(
                f'The generated itinerary included an activity marked to avoid: "{avoided}".'
            )

    if request.alcohol_free:
        plan_text = _normalised(
            " ".join(
                [
                    itinerary_text,
                    plan.summary,
                    plan.gift_suggestion,
                    plan.backup_plan,
                    plan.weather_independent_alternative,
                ]
            )
        )
        safe_phrases = (
            "alcohol free",
            "non alcoholic",
            "zero alcohol",
            "mocktail",
        )
        for phrase in safe_phrases:
            plan_text = plan_text.replace(phrase, "")
        if re.search(
            r"\b(alcohol|beer|wine|champagne|whisky|whiskey|vodka|rum|gin|cocktail)\b",
            plan_text,
        ):
            raise PlanValidationError(
                "The generated itinerary did not respect the alcohol-free requirement."
            )

    for allergy in request.allergies:
        phrase = _normalised(allergy)
        if not phrase:
            continue
        risky = re.search(rf"\b{re.escape(phrase)}\b", itinerary_text)
        safe = re.search(
            rf"\b(no|without|avoid|free from|allergy safe|allergen free) "
            rf"{re.escape(phrase)}\b|\b{re.escape(phrase)} free\b",
            itinerary_text,
        )
        if risky and not safe:
            raise PlanValidationError(
                f'The generated itinerary may conflict with the stated allergy: "{allergy}".'
            )

    dietary_terms = {
        term
        for term in (
            _normalised(request.dietary_preference),
            *(_normalised(item) for item in request.food_preferences),
        )
        if term
        and any(
            marker in term
            for marker in (
                "vegetarian",
                "vegan",
                "jain",
                "halal",
                "kosher",
                "gluten",
                "dairy",
            )
        )
    }
    accessibility_terms = {
        token
        for requirement in request.accessibility_requirements
        for token in _normalised(requirement).split()
        if len(token) >= 4 and token not in {"access", "needs", "requirement"}
    }

    for item in plan.itinerary:
        if item.venue_id is None:
            continue
        venue = allowed_venues[item.venue_id]
        dietary_metadata = _normalised(" ".join(venue.dietary_support))
        accessibility_metadata = _normalised(venue.accessibility_information)
        setting_metadata = _normalised(venue.indoor_outdoor)
        unsupported = request.setting in {"home", "online"}
        unsupported = unsupported or bool(request.allergies)
        unsupported = unsupported or any(term not in dietary_metadata for term in dietary_terms)
        unsupported = unsupported or bool(
            accessibility_terms
            and not accessibility_terms.intersection(accessibility_metadata.split())
        )
        unsupported = unsupported or bool(
            request.indoor_outdoor not in {"", "either"}
            and request.indoor_outdoor not in setting_metadata
        )
        if unsupported:
            item.venue_id = None
            _append_unique(
                plan.assumptions,
                f"Choose and personally verify a suitable venue for {item.title}.",
            )

    if request.allergies:
        _append_unique(
            plan.safety_notes,
            "Confirm allergen controls and cross-contamination risks directly before ordering.",
        )
    if dietary_terms:
        _append_unique(
            plan.safety_notes,
            "Confirm dietary requirements directly with any food provider before ordering.",
        )
    if request.accessibility_requirements:
        _append_unique(
            plan.safety_notes,
            "Confirm the requested accessibility features directly before travelling.",
        )


def _minutes(value: str) -> int:
    parsed = datetime.strptime(value, "%H:%M")
    return parsed.hour * 60 + parsed.minute


def _at_or_after(clock_minutes: int, lower_bound: int) -> int:
    """Place a wall-clock value on the first day where it meets the bound."""

    while clock_minutes < lower_bound:
        clock_minutes += 24 * 60
    return clock_minutes


def validate_and_repair_plan(
    plan: DatePlanOutput,
    request: PlanRequest,
    venues: list[VerifiedVenue],
) -> DatePlanOutput:
    """Recalculate model arithmetic and reject unsafe scheduling/venue output."""

    allowed_venues = {venue.id: venue for venue in venues}
    ordered = sorted(plan.itinerary, key=lambda item: item.order)
    if not ordered:
        raise PlanValidationError("The generated itinerary was empty.")

    previous_end: int | None = None
    request_start = request.start_time.hour * 60 + request.start_time.minute
    latest_end = request_start + request.duration_minutes
    for index, item in enumerate(ordered, start=1):
        item.order = index
        lower_bound = previous_end if previous_end is not None else request_start
        start = _at_or_after(_minutes(item.start_time), lower_bound)
        end = _at_or_after(_minutes(item.end_time), start + 1)
        if end - start > request.duration_minutes:
            raise PlanValidationError(f"Itinerary item {index} has an invalid time range.")
        if previous_end is not None:
            available_travel = start - previous_end
            if item.travel_minutes > available_travel:
                raise PlanValidationError(
                    f"Itinerary item {index} does not allow enough travel time."
                )
        if start < request_start or end > latest_end:
            raise PlanValidationError(
                "The generated itinerary falls outside the requested time window."
            )
        if item.venue_id is not None and item.venue_id not in allowed_venues:
            item.venue_id = None
            assumption = f"Choose and verify a suitable venue for {item.title}."
            if assumption not in plan.assumptions:
                plan.assumptions.append(assumption)
        if item.venue_id is None:
            item.map_query = f"{item.category} in {request.city}"
        else:
            venue = allowed_venues[item.venue_id]
            item.map_query = ", ".join(
                part for part in (venue.name, venue.area, request.city) if part
            )
        item.estimated_cost = item.estimated_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        previous_end = end

    _validate_personal_constraints(plan, request, allowed_venues)

    for item in ordered:
        if item.venue_id is None:
            item.map_query = f"{item.category} in {request.city}"
        else:
            venue = allowed_venues[item.venue_id]
            item.map_query = ", ".join(
                part for part in (venue.name, venue.area, request.city) if part
            )

    total = sum((item.estimated_cost for item in ordered), Decimal("0"))
    total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    plan.itinerary = ordered
    plan.estimated_total = total
    plan.currency = request.currency
    plan.city = request.city
    plan.occasion = request.occasion
    plan.budget_status = "within_budget" if total <= request.total_budget else "over_budget"
    if total > request.total_budget:
        raise PlanValidationError("A plan within the selected budget could not be generated.")
    try:
        return DatePlanOutput.model_validate(plan.model_dump())
    except ValidationError as exc:
        raise PlanValidationError("The generated plan could not be safely repaired.") from exc


def stable_safety_identifier(user_id: object, secret: str) -> str:
    """Create a privacy-preserving, stable identifier for provider safety systems."""

    import hashlib
    import hmac

    return hmac.new(
        secret.encode("utf-8"), str(user_id).encode("utf-8"), hashlib.sha256
    ).hexdigest()
