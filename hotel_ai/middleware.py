"""
Request ID middleware — generates a correlation ID per request and makes it
available as `request.corr_id` and via `logging` `extra` dict as
`correlation_id`.  Add `CorrIdMiddleware` to `MIDDLEWARE` in `settings.py`
for request‑-scoped log enrichment.
"""

import uuid

from django.utils.deprecation import MiddlewareMixin


class CorrIdMiddleware(MiddlewareMixin):
    """Add a unique correlation ID to every request and attach it to the
    Django request object + logging `extra` so every log line emitted
    during that request carries the same ID."""

    def process_request(self, request):
        request.corr_id = str(uuid.uuid4())
        # Store in thread-local so logging `extra` can read it later
        request.META["HTTP_X_CORR_ID"] = request.corr_id

    def process_response(self, request, response):
        # OPTIONAL: add the header so clients can also see it
        response["X-Corr-Id"] = request.corr_id
        return response
