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
        views.payment_intent_create,
        name="payment_intent_create",
    ),
    path(
        "payments/status/<int:payment_id>/",
        views.payment_status,
        name="payment_status",
    ),
    path(
        "payments/webhook/",
        views.stripe_webhook,
        name="stripe_webhook",
    ),
]
