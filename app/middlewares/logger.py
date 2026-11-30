import time
import logging

from starlette.types import ASGIApp, Scope, Receive, Send, Message

logger = logging.getLogger("app.request")


class RequestTimingMiddleware:

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send
    ):

        # Only track HTTP requests
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start_time = time.perf_counter()

        method = scope["method"]
        path = scope["path"]

        status_code = 500

        async def send_wrapper(message: Message):

            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

            await send(message)

        try:

            await self.app(scope, receive, send_wrapper)

        except Exception:

            duration = (
                time.perf_counter() - start_time
            ) * 1000

            logger.exception(
                "Request failed | method=%s | path=%s | "
                "status=%s | duration_ms=%.2f",
                method,
                path,
                status_code,
                duration
            )

            raise

        else:

            duration = (
                time.perf_counter() - start_time
            ) * 1000

            log_level = (
                logging.WARNING
                if status_code >= 500 or duration > 1000
                else logging.INFO
            )

            logger.log(
                log_level,
                "Request completed | method=%s | path=%s | "
                "status=%s | duration_ms=%.2f",
                method,
                path,
                status_code,
                duration
            )