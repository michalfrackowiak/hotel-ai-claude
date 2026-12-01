"""
Correlation ID filter for Django logging.

Reads the correlation ID from `request.META["HTTP_X_CORR_ID"]` (set by
`CorrIdMiddleware`) and makes it available as `log_record.correlation_id`
in the logging output.

Usage: add `"correlation_id"` to the `filters` list in `LOGGING['handlers']`
and `"filters": ["correlation_id"]` on any handler configuration.
"""

import logging


class CorrelationIdFilter(logging.Filter):
    """Add correlation_id to every log record, reading it from the current
    Django request if available."""

    def filter(self, record):
        # Try to get the correlation ID from the default thread-local
        # set by process_request in CorrIdMiddleware
        try:
            # Django's request context is available during request/response cycle
            from django.core.handlers.wsgi import WSGIHandler
            # If we're inside a request, the correlation ID is in the request
            # via the thread-local; otherwise just leave it blank
            record.correlation_id = getattr(
                getattr(record, "request", None), "corr_id", ""
            )
        except Exception:
            record.correlation_id = ""
        return True


# Module-level instance so it can be imported and added to LOGGING filters
correlation_id_filter = CorrelationIdFilter()
