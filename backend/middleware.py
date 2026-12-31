"""HTTP middleware for end-to-end trace correlation and request latency headers."""

from collections.abc import Awaitable, Callable
import time
import uuid

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from backend.service import trace_id_ctx


class TraceContextMiddleware(BaseHTTPMiddleware):
    """Propagates X-Trace-ID across async contexts and records request duration."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming_trace = request.headers.get("X-Trace-ID", "").strip()
        trace_id = incoming_trace[:64] if incoming_trace else f"tr-{uuid.uuid4().hex[:12]}"

        token = trace_id_ctx.set(trace_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            trace_id_ctx.reset(token)

        response.headers["X-Trace-ID"] = trace_id
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
        return response
