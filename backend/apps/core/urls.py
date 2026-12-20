from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AIUsageView,
    ConsentView,
    ContactView,
    CoupleViewSet,
    CsrfCookieView,
    DashboardViewSet,
    DatePlanViewSet,
    ForgotPasswordView,
    LoginView,
    LogoutView,
    MatchSessionViewSet,
    MemoryImageViewSet,
    MemoryViewSet,
    MilestoneViewSet,
    NotificationViewSet,
    PublicInvitationCalendarView,
    PublicInvitationRSVPView,
    PublicInvitationView,
    RazorpayWebhookView,
    RefreshView,
    RegisterView,
    ResendVerificationView,
    ResetPasswordView,
    SubscriptionCheckoutView,
    SubscriptionPlansView,
    SubscriptionVerifyView,
    SubscriptionViewSet,
    SurpriseInvitationViewSet,
    UserDataExportView,
    UserMeView,
    UserPreferenceViewSet,
    VenueViewSet,
    VerifyEmailView,
)

router = DefaultRouter()
router.register("couples", CoupleViewSet, basename="couple")
router.register("venues", VenueViewSet, basename="venue")
router.register("date-plans", DatePlanViewSet, basename="date-plan")
router.register("match-sessions", MatchSessionViewSet, basename="match-session")
router.register(
    "surprise-invitations",
    SurpriseInvitationViewSet,
    basename="surprise-invitation",
)
router.register("milestones", MilestoneViewSet, basename="milestone")
router.register("memories", MemoryViewSet, basename="memory")
router.register("memory-images", MemoryImageViewSet, basename="memory-image")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("subscriptions", SubscriptionViewSet, basename="subscription")
router.register("users/preferences", UserPreferenceViewSet, basename="user-preference")
router.register("dashboard", DashboardViewSet, basename="dashboard")

urlpatterns = [
    path("auth/csrf/", CsrfCookieView.as_view(), name="auth-csrf"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/verify-email/", VerifyEmailView.as_view(), name="auth-verify-email"),
    path(
        "auth/resend-verification/",
        ResendVerificationView.as_view(),
        name="auth-resend-verification",
    ),
    path("auth/forgot-password/", ForgotPasswordView.as_view(), name="auth-forgot-password"),
    path("auth/reset-password/", ResetPasswordView.as_view(), name="auth-reset-password"),
    path("users/me/", UserMeView.as_view(), name="user-me"),
    path("users/me/export/", UserDataExportView.as_view(), name="user-data-export"),
    path("users/me/consents/", ConsentView.as_view(), name="user-consents"),
    path("subscriptions/plans/", SubscriptionPlansView.as_view(), name="subscription-plans"),
    path(
        "subscriptions/checkout/",
        SubscriptionCheckoutView.as_view(),
        name="subscription-checkout",
    ),
    path(
        "subscriptions/verify/",
        SubscriptionVerifyView.as_view(),
        name="subscription-verify",
    ),
    path(
        "users/preferences/",
        UserPreferenceViewSet.as_view({"get": "list", "post": "create", "put": "upsert"}),
        name="user-preference-list",
    ),
    path(
        "public/invitations/<str:token>/", PublicInvitationView.as_view(), name="public-invitation"
    ),
    path(
        "public/invitations/<str:token>/rsvp/",
        PublicInvitationRSVPView.as_view(),
        name="public-invitation-rsvp",
    ),
    path(
        "public/invitations/<str:token>/calendar/",
        PublicInvitationCalendarView.as_view(),
        name="public-invitation-calendar",
    ),
    path(
        "public/payments/razorpay/webhook/",
        RazorpayWebhookView.as_view(),
        name="razorpay-webhook",
    ),
    path("public/contact/", ContactView.as_view(), name="public-contact"),
    path("ai/usage/", AIUsageView.as_view(), name="ai-usage"),
    path("", include(router.urls)),
]
