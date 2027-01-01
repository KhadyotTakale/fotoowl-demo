"""Logs and metrics: what ran, for which album, how long it took and whether it worked.

Logs hold IDs, steps, times and kinds of errors. Never keys, photos, names or messages.
"""

import json
import logging
import re
import sys
import time
import traceback
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

from prometheus_client import Counter, Histogram
from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger(__name__)

# Added to every line that is written while a request or a job runs.
_about: ContextVar[dict[str, str]] = ContextVar("about", default={})  # noqa: B039

REQUEST_SECONDS = Histogram(
    "http_request_seconds", "Time to answer a request", ["method", "route", "status"]
)
STEP_SECONDS = Histogram(
    "step_seconds",
    "Time for one step of an album",
    ["step", "result"],
    buckets=(0.1, 0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600, 1800),
)
AI_SECONDS = Histogram(
    "ai_request_seconds",
    "Time for one question to an online AI, with waiting for its limits",
    ["service", "model", "result"],
    buckets=(0.5, 1, 2, 5, 10, 20, 30, 60, 120),
)
AI_SAVED = Counter("ai_saved_answers", "Questions answered from saved answers", ["model"])

REQUEST_ID = re.compile(r"[A-Za-z0-9-]{8,64}")
ALBUM_PATH = re.compile(r"/albums/([a-z0-9]{1,40})(?:/|$)")
# The screen asks for these all the time, so they are logged only when something is wrong.
QUIET = {"/health", "/health/ready", "/metrics", "/albums/{album_id}/status"}
# These write every web address they open, or a lot of detail.
TOO_LOUD = ("httpx", "httpcore", "botocore", "boto3", "urllib3", "google_genai", "alembic")


class JsonLines(logging.Formatter):
    """One JSON object on each line, so a log service can filter by album or request."""

    def format(self, record: logging.LogRecord) -> str:
        line = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "message": record.getMessage(),
            "logger": record.name,
            **_about.get(),
            **getattr(record, "facts", {}),
        }
        if record.exc_info and record.exc_info[0]:
            kind, _, trace = record.exc_info
            # Where it happened and what kind of error it was. The error's own text may hold
            # details of a request, so it is left out.
            line["error"] = kind.__name__
            line["at"] = [f"{f.filename}:{f.lineno} {f.name}" for f in traceback.extract_tb(trace)]
        return json.dumps(line, ensure_ascii=False)


def set_up_logs() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLines())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    for name in TOO_LOUD:
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers, logger.propagate = [], True
    logging.getLogger("uvicorn.access").disabled = True  # Watch writes a better line


@contextmanager
def about(**facts: str) -> Iterator[None]:
    """Add these facts to every log line inside the block."""
    token = _about.set({**_about.get(), **facts})
    try:
        yield
    finally:
        _about.reset(token)


@contextmanager
def measured(name: str, histogram: Histogram, **labels: str) -> Iterator[None]:
    """Time a block. An error is counted and passed on."""
    started, result = time.perf_counter(), "failed"
    try:
        yield
        result = "ok"
    finally:
        seconds = time.perf_counter() - started
        histogram.labels(**labels, result=result).observe(seconds)
        facts = {**labels, "result": result, "seconds": round(seconds, 3)}
        log.info(name, extra={"facts": facts})


def measured_step(step: str):  # noqa: ANN201
    return measured("step finished", STEP_SECONDS, step=step)


class Watch:
    """Gives every request an ID, and writes down its route, result and time."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        sent = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        request_id = sent if REQUEST_ID.fullmatch(sent) else uuid.uuid4().hex[:16]
        status = 500  # stays like this if the request breaks before it answers

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", request_id.encode()),
                ]
            await send(message)

        facts = {"request_id": request_id}
        if album := ALBUM_PATH.match(scope["path"]):
            facts["album_id"] = album[1]
        started = time.perf_counter()
        with about(**facts):
            try:
                await self.app(scope, receive, send_with_id)
            finally:
                seconds = time.perf_counter() - started
                # The route and not the address, so there is one number for all albums.
                route = getattr(scope.get("route"), "path", "unknown")
                method = scope["method"]
                REQUEST_SECONDS.labels(method, route, str(status)).observe(seconds)
                if status >= 400 or route not in QUIET:
                    shown = {"method": method, "route": route, "status": status}
                    shown["seconds"] = round(seconds, 3)
                    log.info("request", extra={"facts": shown})
