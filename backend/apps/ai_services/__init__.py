"""AI planning services.

The package intentionally keeps provider calls out of API views.  Import the
public facade from here so the mock and OpenAI implementations remain
interchangeable.
"""

from .service import DatePlanAIService, PlanGenerationError

__all__ = ["DatePlanAIService", "PlanGenerationError"]
