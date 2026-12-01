"""Payment views for the Hotel AI application.

Stripe PaymentIntent creation and status checking, plus webhook endpoint.
"""

import json

import stripe
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from hotel_ai.bookings.models import Booking
from .models import PaymentIntent


# Stripe configuration
stripe.api_key = ""
stripe.api_version = "2024-09-30"


@api_view(["POST"])
@permission_classes([AllowAny])
def payment_intent_create(request, booking_id):
    """Create a Stripe PaymentIntent for a booking.

    Expected request body:
    {
        "amount": 1234,  // in cents (PLN)
        "currency": "pln",
        "payment_method_types": ["card"],
    }

    Returns:
    {
        "client_secret": "...",
        "payment_intent_id": "...",
        "status": "requires_payment_method",
    }
    """
    try:
        booking = Booking.objects.get(pk=booking_id)
    except Booking.DoesNotExist:
        return Response(
            {"error": "Booking not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    # Normalise amount to cents if passed as float/string
    amount = request.data.get("amount", booking.total_price * 100)
    try:
        amount = int(float(amount) * 100)
    except (ValueError, TypeError):
        return Response(
            {"error": "Invalid amount"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    currency = request.data.get("currency", "pln").lower() or "pln"

    # Check if a PaymentIntent already exists for this booking
    pi, created = PaymentIntent.objects.get_or_create(
        booking=booking,
        defaults={
            "stripe_payment_intent_id": "",
            "stripe_client_secret": "",
            "amount": amount,
            "currency": currency,
        },
    )

    if not created:
        # Update amounts if they changed
        if pi.amount != amount or pi.currency != currency:
            pi.amount = amount
            pi.currency = currency
            pi.save()

    # Create or update the Stripe PaymentIntent
    try:
        if pi.stripe_payment_intent_id:
            intent = stripe.PaymentIntent.modify(
                pi.stripe_payment_intent_id,
                amount=amount,
                currency=currency,
            )
        else:
            intent = stripe.PaymentIntent.create(
                amount=amount,
                currency=currency,
                payment_method_types=["card"],
                metadata={
                    "booking_id": str(booking.id),
                    "guest_name": f"{booking.client.first_name} {booking.client.last_name}",
                },
            )
            pi.stripe_payment_intent_id = intent.id
            pi.stripe_client_secret = intent.client_secret
            pi.status = intent.status
            pi.save()
    except stripe.StripeError as exc:
        return Response(
            {"error": str(exc)},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(
        {
            "client_secret": pi.stripe_client_secret,
            "payment_intent_id": pi.stripe_payment_intent_id,
            "status": pi.status,
            "amount": pi.amount_pln,
            "currency": pi.currency,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def payment_status(request, payment_id):
    """Retrieve the current status of a Stripe PaymentIntent.

    Returns the latest status from Stripe, useful for frontend polling.
    """
    try:
        intent = stripe.PaymentIntent.retrieve(payment_id)
    except stripe.StripeError as exc:
        return Response(
            {"error": str(exc)},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Sync local record
    try:
        pi = PaymentIntent.objects.get(stripe_payment_intent_id=payment_id)
        pi.status = intent.status
        if intent.status == "captured":
            pi.captured_at = intent.captured_at
        pi.save()
    except Exception:
        pass

    return Response(
        {
            "status": intent.status,
            "amount": intent.amount,
            "currency": intent.currency,
            "client_secret": intent.stripe_client_secret,
            "captured_at": str(intent.captured_at) if intent.captured_at else None,
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def stripe_webhook(request):
    """Handle Stripe webhook events.

    Supports:
    - payment_intent.succeeded — mark captured, update booking status
    - payment_intent.payment_failed — mark failed
    - payment_intent.canceled — mark canceled
    """
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")

    event = None
    try:
        event = stripe.Webhook.construct_event(
            payload,
            sig_header,
            stripe.Webhook_construct_secret if hasattr(stripe, "Webhook_construct_secret") else "",
        )
    except ValueError as exc:
        return Response({"error": "Invalid payload"}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    # Handle relevant events
    if event.type == "payment_intent.succeeded":
        intent = event.data.object
        try:
            pi = PaymentIntent.objects.get(
                stripe_payment_intent_id=intent.id
            )
            pi.status = "captured"
            pi.captured_at = intent.created
            pi.save()

            # Optionally update booking status to PAID
            # booking = pi.booking
            # booking.status = Booking.Status.PAID  # if you add that status
        except Exception:
            pass

    elif event.type == "payment_intent.payment_failed":
        try:
            pi = PaymentIntent.objects.get(
                stripe_payment_intent_id=intent.id
            )
            pi.status = "requires_payment_method"
        except Exception:
            pass

    elif event.type == "payment_intent.canceled":
        try:
            pi = PaymentIntent.objects.get(
                stripe_payment_intent_id=intent.id
            )
            pi.status = "canceled"
            pi.canceled_at = intent.created
        except Exception:
            pass

    return Response({"status": "received"}, status=status.HTTP_200_OK)
