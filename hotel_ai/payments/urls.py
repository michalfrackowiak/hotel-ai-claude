"""Payment URLs for the Hotel AI application.

Provides endpoints for:
- Creating a PaymentIntent for a booking
- Retrieving payment status
- Webhook endpoint for Stripe events
"""

from django.urls import path

from . import views

urlpatterns = [
    path(
        "payments/intent/<int:booking_id>/",
        views.PaymentIntentCreateView.as_view(),
        name="payment_intent_create",
    ),
    path(
        "payments/status/<int:payment_id>/",
        views.PaymentStatusView.as_view(),
        name="payment_status",
    ),
    path(
        "payments/webhook/",
        views.stripe_webhook,
        name="stripe_webhook",
    ),
]
