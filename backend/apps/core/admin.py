from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    AIUsageLog,
    AuditLog,
    ConsentRecord,
    Couple,
    CoupleMembership,
    DatePlan,
    DatePlanItem,
    DateTemplate,
    EmailVerificationToken,
    InvitationTheme,
    MatchOption,
    MatchResponse,
    MatchSession,
    MatchSubmission,
    Memory,
    MemoryImage,
    MemoryPrivateNote,
    Milestone,
    Notification,
    PartnerInvitation,
    PasswordResetToken,
    PaymentOrder,
    PaymentWebhookEvent,
    PromotionalPackage,
    ReportedContent,
    Subscription,
    SurpriseInvitation,
    TaxonomyTerm,
    User,
    UserPreference,
    Venue,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("email",)
    list_display = ("email", "display_name", "city", "email_verified", "is_staff", "created_at")
    list_filter = ("email_verified", "is_staff", "is_active", "country")
    search_fields = ("email", "display_name", "city")
    readonly_fields = ("created_at", "updated_at", "last_login")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Profile",
            {
                "fields": (
                    "display_name",
                    "avatar",
                    "city",
                    "country",
                    "time_zone",
                    "relationship_status",
                    "relationship_start_date",
                    "onboarding_completed_at",
                    "notification_preferences",
                )
            },
        ),
        ("Verification", {"fields": ("email_verified",)}),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Dates", {"fields": ("last_login", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "display_name", "password1", "password2", "is_staff"),
            },
        ),
    )


@admin.register(Couple)
class CoupleAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "status", "created_by", "created_at")
    list_filter = ("status", "city")
    search_fields = ("name", "city", "created_by__email")


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "category", "is_verified", "is_demo", "is_active")
    list_filter = ("city", "category", "is_verified", "is_demo", "is_active")
    search_fields = ("name", "city", "area")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(DatePlan)
class DatePlanAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "couple", "status", "plan_date", "estimated_total")
    list_filter = ("status", "occasion", "city", "is_ai_generated")
    search_fields = ("title", "owner__email", "city")


@admin.register(SurpriseInvitation)
class SurpriseInvitationAdmin(admin.ModelAdmin):
    list_display = ("recipient_name", "creator", "theme", "rsvp_status", "expires_at", "revoked_at")
    list_filter = ("theme", "rsvp_status")
    exclude = ("token_hash", "pin_hash")


@admin.register(AIUsageLog)
class AIUsageLogAdmin(admin.ModelAdmin):
    list_display = ("user", "feature", "model", "success", "latency_ms", "created_at")
    list_filter = ("feature", "model", "success")
    search_fields = ("user__email", "request_id", "error_code")
    readonly_fields = [field.name for field in AIUsageLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "actor", "target_type", "target_id", "created_at")
    list_filter = ("action", "target_type")
    search_fields = ("actor__email", "target_id")
    readonly_fields = [field.name for field in AuditLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ConsentRecord)
class ConsentRecordAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "kind",
        "version",
        "granted",
        "granted_at",
        "revoked_at",
        "updated_at",
    )
    list_filter = ("kind", "version", "granted")
    search_fields = ("user__email",)
    readonly_fields = [field.name for field in ConsentRecord._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReportedContent)
class ReportedContentAdmin(admin.ModelAdmin):
    list_display = (
        "content_type",
        "object_id",
        "reporter",
        "reason",
        "status",
        "assigned_to",
        "resolved_at",
        "created_at",
    )
    list_filter = ("status", "reason", "content_type")
    search_fields = (
        "reporter__email",
        "assigned_to__email",
        "details",
        "resolution_note",
    )
    readonly_fields = ("created_at", "updated_at", "resolved_at")
    list_select_related = ("content_type", "reporter", "assigned_to")
    ordering = ("-created_at",)


@admin.register(PromotionalPackage)
class PromotionalPackageAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "plan",
        "price_subunits",
        "currency",
        "is_active",
        "currently_available",
        "starts_at",
        "ends_at",
    )
    list_filter = ("plan", "currency", "is_active")
    search_fields = ("code", "name", "description")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-starts_at", "name")

    @admin.display(boolean=True, description="Available")
    def currently_available(self, obj):
        return obj.is_currently_available


@admin.register(PaymentOrder)
class PaymentOrderAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "plan",
        "amount_subunits",
        "currency",
        "provider",
        "status",
        "reversal_kind",
        "paid_at",
        "reversed_at",
        "created_at",
    )
    list_filter = ("plan", "provider", "status", "currency")
    search_fields = ("user__email", "receipt", "provider_order_id", "provider_payment_id")
    readonly_fields = [field.name for field in PaymentOrder._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentWebhookEvent)
class PaymentWebhookEventAdmin(admin.ModelAdmin):
    list_display = (
        "payment_order",
        "event_type",
        "provider_status",
        "amount_subunits",
        "currency",
        "entitlement_action",
        "created_at",
    )
    list_filter = ("provider", "event_type", "provider_status", "entitlement_action")
    search_fields = (
        "payment_order__user__email",
        "provider_event_id",
        "provider_entity_id",
        "provider_payment_id",
    )
    readonly_fields = [field.name for field in PaymentWebhookEvent._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(
    (
        CoupleMembership,
        PartnerInvitation,
        UserPreference,
        TaxonomyTerm,
        InvitationTheme,
        DateTemplate,
        DatePlanItem,
        MatchSession,
        MatchOption,
        MatchResponse,
        MatchSubmission,
        Milestone,
        Memory,
        MemoryPrivateNote,
        MemoryImage,
        Notification,
        Subscription,
        EmailVerificationToken,
        PasswordResetToken,
    )
)
