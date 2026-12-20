from __future__ import annotations

import json
from datetime import time

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from rest_framework.exceptions import NotFound

from apps.ai_services import DatePlanAIService

from .models import DatePlan, DatePlanItem, Venue


def _json_safe(value):
    return json.loads(json.dumps(value, cls=DjangoJSONEncoder))


def generate_and_apply_plan(
    *,
    plan: DatePlan,
    user,
    request_data: dict,
    feature: str = "date_plan",
    item_id=None,
) -> DatePlan:
    verified = list(
        Venue.objects.filter(
            is_active=True, is_verified=True, city__iexact=request_data["city"]
        ).values(
            "id",
            "name",
            "category",
            "area",
            "price_level",
            "dietary_support",
            "accessibility_information",
            "setting",
        )
    )
    for venue in verified:
        venue["indoor_outdoor"] = venue.pop("setting")
    result = DatePlanAIService().generate(
        user=user,
        request_data=request_data,
        verified_venues=verified,
        feature=feature,
    )
    return _apply_generation(
        plan=plan,
        result=result,
        request_data=request_data,
        item_id=item_id,
    )


@transaction.atomic
def _apply_generation(*, plan, result, request_data, item_id=None):
    DatePlan.objects.select_for_update().get(pk=plan.pk)
    output = result.plan
    if item_id:
        target = plan.items.select_for_update().filter(pk=item_id).first()
        if not target:
            raise NotFound("The itinerary item was not found.")
        generated = next(
            (item for item in output.itinerary if item.order == target.order),
            output.itinerary[0],
        )
        for field in (
            "title",
            "category",
            "description",
            "estimated_cost",
            "travel_minutes",
            "booking_required",
            "map_query",
            "what_to_carry",
            "backup_option",
        ):
            setattr(target, field, getattr(generated, field))
        target.start_time = time.fromisoformat(generated.start_time)
        target.end_time = time.fromisoformat(generated.end_time)
        target.venue_id = generated.venue_id
        target.save()
    else:
        plan.title = output.title
        plan.summary = output.summary
        plan.occasion = output.occasion
        plan.status = DatePlan.Status.PLANNED
        plan.country = request_data["country"]
        plan.city = output.city
        plan.area = request_data.get("area", "")
        plan.plan_date = request_data["date"]
        plan.start_time = request_data["start_time"]
        plan.end_time = time.fromisoformat(output.itinerary[-1].end_time)
        plan.budget = request_data["total_budget"]
        plan.currency = output.currency
        plan.moods = output.mood
        plan.preferences_snapshot = _json_safe(request_data)
        plan.is_ai_generated = True
        plan.ai_model = result.usage.model
        plan.estimated_total = output.estimated_total
        plan.budget_status = output.budget_status
        plan.assumptions = output.assumptions
        plan.checklist = output.checklist
        plan.dress_suggestion = output.dress_suggestion
        plan.gift_suggestion = output.gift_suggestion
        plan.romantic_message = output.romantic_message
        plan.conversation_prompt = output.conversation_prompt
        plan.surprise_clue = output.surprise_clue
        plan.backup_plan = output.backup_plan
        plan.weather_independent_alternative = output.weather_independent_alternative
        plan.safety_notes = output.safety_notes
        plan.save()
        plan.items.all().delete()
        DatePlanItem.objects.bulk_create(
            [
                DatePlanItem(
                    date_plan=plan,
                    order=item.order,
                    venue_id=item.venue_id,
                    title=item.title,
                    category=item.category,
                    description=item.description,
                    start_time=time.fromisoformat(item.start_time),
                    end_time=time.fromisoformat(item.end_time),
                    estimated_cost=item.estimated_cost,
                    travel_minutes=item.travel_minutes,
                    booking_required=item.booking_required,
                    map_query=item.map_query,
                    what_to_carry=item.what_to_carry,
                    backup_option=item.backup_option,
                )
                for item in output.itinerary
            ]
        )
    plan.recalculate_estimated_total()
    return plan
