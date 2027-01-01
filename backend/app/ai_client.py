"""The only code that talks to an online AI: Groq first, Gemini if Groq fails."""

import base64
import hashlib
import json
import logging
from collections.abc import Callable
from typing import Protocol

import groq
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app import config
from app.watch import AI_SAVED, AI_SECONDS, measured

log = logging.getLogger(__name__)

Asker = Callable[[str, str, str, bytes | None], str]


class AiUnavailable(Exception):
    """No AI could answer."""


class BadAnswer(Exception):
    """The AI answered, but not in the shape we asked for."""


def ask_groq(model: str, system: str, question: str, image: bytes | None) -> str:
    key = config.settings.groq_api_key.get_secret_value()
    if not key:
        raise AiUnavailable("GROQ_API_KEY is not set")
    content: str | list[dict] = question
    if image:
        url = "data:image/jpeg;base64," + base64.b64encode(image).decode()
        content = [
            {"type": "text", "text": question},
            {"type": "image_url", "image_url": {"url": url}},
        ]
    client = groq.Groq(
        api_key=key, timeout=config.AI_TIMEOUT_SECONDS, max_retries=config.AI_RETRIES
    )
    answer = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
        response_format={"type": "json_object"},
        max_completion_tokens=config.AI_MAX_TOKENS[model],
        temperature=0.3,
    )
    return answer.choices[0].message.content or ""


def ask_gemini(model: str, system: str, question: str, image: bytes | None) -> str:
    key = config.settings.gemini_api_key.get_secret_value()
    if not key:
        raise AiUnavailable("GEMINI_API_KEY is not set")
    client = genai.Client(
        api_key=key, http_options=types.HttpOptions(timeout=config.AI_TIMEOUT_SECONDS * 1000)
    )
    contents: list = [question]
    if image:
        contents.append(types.Part.from_bytes(data=image, mime_type="image/jpeg"))
    answer = client.models.generate_content(
        model=config.BACKUP_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system, response_mime_type="application/json", temperature=0.3
        ),
    )
    return answer.text or ""


class Answers(Protocol):
    """Where answers are kept, so the same question is asked only once."""

    def cached_answer(self, key: str) -> str | None: ...
    def cache_answer(self, key: str, answer: str) -> None: ...


class AiClient:
    def __init__(
        self, database: Answers, first: Asker = ask_groq, backup: Asker = ask_gemini
    ) -> None:
        self.database = database
        self.askers = [first, backup]

    def ask[Answer: BaseModel](
        self,
        model: str,
        system: str,
        question: str,
        shape: type[Answer],
        image: bytes | None = None,
    ) -> Answer:
        """Ask for JSON and check its shape. The same question is asked online only once."""
        picture = hashlib.sha256(image).hexdigest() if image else ""
        key = hashlib.sha256(json.dumps([model, system, question, picture]).encode()).hexdigest()
        if saved := self.database.cached_answer(key):
            AI_SAVED.labels(model).inc()
            return shape.model_validate_json(saved)

        text = self._ask_online(model, system, question, image)
        try:
            answer = shape.model_validate_json(text)
        except ValidationError as error:
            raise BadAnswer("The answer was not valid JSON in the shape we asked for.") from error
        self.database.cache_answer(key, text)
        return answer

    def _ask_online(self, model: str, system: str, question: str, image: bytes | None) -> str:
        for asker in self.askers:
            service = asker.__name__.removeprefix("ask_")
            used = config.BACKUP_MODEL if service == "gemini" else model
            try:
                with measured("asked an AI", AI_SECONDS, service=service, model=used):
                    return asker(model, system, question, image)
            except Exception as error:  # any failure means: try the next AI
                # Only the kind of error is logged. Its text could hold request details.
                log.warning("%s failed: %s", asker.__name__, type(error).__name__)
        raise AiUnavailable("Neither Groq nor Gemini could answer")
