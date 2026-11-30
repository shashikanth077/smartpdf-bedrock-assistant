"""Pure-ASGI middleware: request id, access log and request metrics (NFR-05)."""

import logging
import re
import time
import uuid

from app.core.logging import request_id_var
from app.core.metrics import Metrics

access_log = logging.getLogger("smartpdf.access")
_VALID_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
HEADER = b"x-request-id"


class RequestContextMiddleware:
    def __init__(self, app, metrics: Metrics) -> None:
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = dict(scope.get("headers") or []).get(HEADER, b"").decode("latin-1")
        request_id = incoming if _VALID_ID.match(incoming) else uuid.uuid4().hex
        request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500

        async def send_with_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [*message.get("headers", []), (HEADER, request_id.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            duration_ms = (time.perf_counter() - started) * 1000
            self.metrics.record_request(status, duration_ms)
            access_log.info(
                "%s %s %d %.0fms", scope.get("method"), scope.get("path"), status, duration_ms,
                extra={"http_method": scope.get("method"), "path": scope.get("path"),
                       "status": status, "duration_ms": round(duration_ms, 1)},
            )
