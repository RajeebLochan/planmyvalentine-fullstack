from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.core.models import DateTemplate, InvitationTheme, TaxonomyTerm, Venue

TAXONOMIES = {
    TaxonomyTerm.Kind.CATEGORY: (
        "Food and dining",
        "Arts and culture",
        "Outdoor",
        "At home",
        "Games",
        "Travel",
    ),
    TaxonomyTerm.Kind.MOOD: (
        "Romantic",
        "Fun",
        "Relaxing",
        "Adventurous",
        "Foodie",
        "Creative",
        "Private",
        "Meaningful",
        "Playful",
    ),
    TaxonomyTerm.Kind.INTEREST: (
        "Food",
        "Music",
        "Art",
        "Nature",
        "Books",
        "Games",
        "Photography",
        "Travel",
        "Cooking",
    ),
    TaxonomyTerm.Kind.OCCASION: (
        "Casual date",
        "First date",
        "Anniversary",
        "Birthday",
        "Valentine's Day",
        "Proposal",
        "Surprise",
        "Reconnecting",
        "Long-distance date",
        "At-home date",
    ),
}

THEMES = (
    ("Classic Romance", False),
    ("Minimal", False),
    ("Sunset", True),
    ("Midnight", True),
    ("Floral", True),
    ("Adventure", True),
    ("Starlit", True),
    ("Garden", True),
)

DEMO_VENUES = (
    {
        "name": "Demo cosy café concept",
        "category": "Café",
        "area": "Bhubaneswar",
        "description": "Unverified demo data used to preview the planning interface.",
        "setting": Venue.Setting.INDOOR,
    },
    {
        "name": "Demo outdoor walk concept",
        "category": "Outdoor activity",
        "area": "Bhubaneswar",
        "description": "Unverified demo data; choose a real public location before visiting.",
        "setting": Venue.Setting.OUTDOOR,
    },
)


class Command(BaseCommand):
    help = "Load idempotent taxonomies, themes, templates, and clearly unverified demo venues."

    @transaction.atomic
    def handle(self, *args, **options):
        taxonomy_count = 0
        for kind, names in TAXONOMIES.items():
            for name in names:
                _, created = TaxonomyTerm.objects.update_or_create(
                    kind=kind,
                    slug=slugify(name),
                    defaults={"name": name, "active": True},
                )
                taxonomy_count += int(created)

        for name, premium in THEMES:
            InvitationTheme.objects.update_or_create(
                slug=slugify(name),
                defaults={"name": name, "premium": premium, "active": True},
            )

        DateTemplate.objects.update_or_create(
            slug="thoughtful-evening-demo",
            defaults={
                "title": "Thoughtful evening template",
                "occasion": "Casual date",
                "city": "",
                "estimated_budget": 1000,
                "is_demo": True,
                "active": True,
                "content": {
                    "summary": "A generic editable template; no real venue is implied.",
                    "itinerary": [
                        {"order": 1, "title": "Choose a shared activity"},
                        {"order": 2, "title": "Share a meal"},
                    ],
                },
            },
        )

        for venue in DEMO_VENUES:
            Venue.objects.update_or_create(
                city="Bhubaneswar",
                slug=slugify(venue["name"]),
                defaults={
                    **venue,
                    "country": "India",
                    "address": "",
                    "phone": "",
                    "booking_url": "",
                    "opening_hours": {},
                    "is_verified": False,
                    "is_demo": True,
                    "is_active": True,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete ({taxonomy_count} new taxonomy terms). "
                "All demo venues remain explicitly unverified."
            )
        )
