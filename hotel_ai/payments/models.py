"""Payment models for the Hotel AI application.

Links Stripe PaymentIntents to Bookings.  Each booking may have at most one
active PaymentIntent; payments are captured at check-in and refunded on
cancellation/no-show as per the booking's cancellation policy.
"""

from django.db import models
from django.conf import settings


class PaymentIntent(models.Model):
    """Stripe PaymentIntent linked to a Booking."""

    booking = models.OneToOneField(
        "bookings.Booking",
        on_delete=models.CASCADE,
        related_name="payment_intent",
    )

    # Stripe identifiers
    stripe_payment_intent_id = models.CharField(
        "Stripe PaymentIntent ID",
        max_length=255,
        unique=True,
    )
    stripe_client_secret = models.CharField(
        "Stripe client secret",
        max_length=255,
        unique=True,
    )

    # State machine
    STATUS_CHOICES = [
        ("requires_payment_method", "requires_payment_method"),
        ("requires_confirmation", "requires_confirmation"),
        ("processing", "processing"),
        ("requires_capture", "requires_capture"),
        ("captured", "captured"),
        ("canceled", "canceled"),
    ]
    status = models.CharField(
        "Payment status",
        max_length=30,
        choices=STATUS_CHOICES,
        default="requires_payment_method",
    )

    # Monetary amounts (in smallest currency unit — cents for PLN)
    amount = models.PositiveIntegerField("amount in cents")
    currency = models.CharField("currency", max_length=3, default="pln")

    # Timestamps
    created_at = models.DateTimeField("created at", auto_now_add=True)
    updated_at = models.DateTimeField("updated at", auto_now=True)
    captured_at = models.DateTimeField("captured at", null=True, blank=True)
    canceled_at = models.DateTimeField("canceled at", null=True, blank=True)

    class Meta:
        verbose_name = "Payment Intent"
        verbose_name_plural = "Payment Intents"

    def __str__(self):
        return f"PaymentIntent {self.stripe_payment_intent_id} for booking {self.booking.id}"

    @property
    def amount_pln(self):
        """Return amount in PLN (human-readable)."""
        return round(self.amount / 100, 2)
