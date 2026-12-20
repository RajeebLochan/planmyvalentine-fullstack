from datetime import date, time
from decimal import Decimal

from django.test import SimpleTestCase

from apps.ai_services.providers import MockDatePlanProvider
from apps.ai_services.schemas import PlanRequest, VerifiedVenue
from apps.ai_services.validators import PlanValidationError, validate_and_repair_plan


def make_request() -> PlanRequest:
    return PlanRequest(
        occasion="Anniversary",
        city="Bhubaneswar",
        date=date(2026, 8, 14),
        start_time=time(18, 0),
        duration_minutes=180,
        total_budget=Decimal("2000"),
        moods=["Meaningful"],
    )


class PlanValidationTests(SimpleTestCase):
    def test_mock_plan_recalculates_and_stays_within_budget(self) -> None:
        plan_request = make_request()
        generated = MockDatePlanProvider().generate(plan_request, [], "safe")
        generated.plan.estimated_total = Decimal("1")

        repaired = validate_and_repair_plan(generated.plan, plan_request, [])

        self.assertEqual(
            repaired.estimated_total,
            sum(item.estimated_cost for item in repaired.itinerary),
        )
        self.assertEqual(repaired.budget_status, "within_budget")

    def test_unknown_venue_id_is_removed(self) -> None:
        plan_request = make_request()
        generated = MockDatePlanProvider().generate(plan_request, [], "safe")
        generated.plan.itinerary[0].venue_id = 999

        repaired = validate_and_repair_plan(generated.plan, plan_request, [])

        self.assertIsNone(repaired.itinerary[0].venue_id)

    def test_overlapping_items_are_rejected(self) -> None:
        plan_request = make_request()
        generated = MockDatePlanProvider().generate(plan_request, [], "safe")
        generated.plan.itinerary[1].start_time = "18:30"

        with self.assertRaises(PlanValidationError):
            validate_and_repair_plan(generated.plan, plan_request, [])

    def test_model_total_cannot_hide_over_budget_items(self) -> None:
        plan_request = make_request()
        generated = MockDatePlanProvider().generate(plan_request, [], "safe")
        generated.plan.estimated_total = Decimal("0")
        generated.plan.itinerary[0].estimated_cost = Decimal("2500")

        with self.assertRaises(PlanValidationError):
            validate_and_repair_plan(generated.plan, plan_request, [])

    def test_overnight_itinerary_is_validated_across_midnight(self) -> None:
        plan_request = make_request().model_copy(
            update={"start_time": time(23, 0), "duration_minutes": 180}
        )
        generated = MockDatePlanProvider().generate(plan_request, [], "safe")

        repaired = validate_and_repair_plan(generated.plan, plan_request, [])

        self.assertEqual(repaired.itinerary[-1].end_time, "02:00")

    def test_insufficient_travel_gap_is_rejected(self) -> None:
        plan_request = make_request()
        generated = MockDatePlanProvider().generate(plan_request, [], "safe")
        generated.plan.itinerary[1].travel_minutes = 15

        with self.assertRaises(PlanValidationError):
            validate_and_repair_plan(generated.plan, plan_request, [])

    def test_avoided_activity_is_rejected(self) -> None:
        plan_request = make_request().model_copy(update={"activities_to_avoid": ["hiking"]})
        generated = MockDatePlanProvider().generate(plan_request, [], "safe")
        generated.plan.itinerary[0].title = "Sunset hiking"

        with self.assertRaises(PlanValidationError):
            validate_and_repair_plan(generated.plan, plan_request, [])

    def test_alcohol_free_plan_rejects_alcohol_suggestion(self) -> None:
        plan_request = make_request().model_copy(update={"alcohol_free": True})
        generated = MockDatePlanProvider().generate(plan_request, [], "safe")
        generated.plan.gift_suggestion = "Bring a bottle of wine"

        with self.assertRaises(PlanValidationError):
            validate_and_repair_plan(generated.plan, plan_request, [])

    def test_unverified_venue_constraint_is_repaired_to_generic_activity(self) -> None:
        plan_request = make_request().model_copy(
            update={
                "dietary_preference": "vegan",
                "allergies": ["peanut"],
                "accessibility_requirements": ["step-free entrance"],
            }
        )
        venue = VerifiedVenue(
            id=42,
            name="Example venue",
            category="food",
            dietary_support=["vegetarian-friendly"],
            accessibility_information="Call ahead for details",
        )
        generated = MockDatePlanProvider().generate(plan_request, [venue], "safe")
        generated.plan.itinerary[1].venue_id = venue.id

        repaired = validate_and_repair_plan(generated.plan, plan_request, [venue])

        self.assertIsNone(repaired.itinerary[1].venue_id)
        self.assertTrue(any("allergen" in note.lower() for note in repaired.safety_notes))
        self.assertTrue(any("accessibility" in note.lower() for note in repaired.safety_notes))
