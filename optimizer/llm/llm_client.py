"""Sends prompts to the LLM and returns its reply as parsed JSON."""

import json
import math
import time
from typing import Any

from huggingface_hub import InferenceClient
from huggingface_hub.errors import HfHubHTTPError, InferenceTimeoutError

from ..common import config
from ..common.errors import OptimizerError

MAX_TOKENS = 4096

# On a per-minute rate limit the API says how long to wait. Longer waits mean
# that a daily limit was reached, so waiting would not help.
MAX_RATE_LIMIT_WAITS = 2
MAX_WAIT_SECONDS = 90

SYSTEM_PROMPT = (
    "You are a cloud cost expert that acts as a JSON API. "
    "Reply with one valid JSON object and nothing else: "
    "no explanations, no markdown, no comments, no trailing commas."
)

HTTP_ERROR_HINTS = {
    401: "The API key was rejected. Check LLM_API_KEY in your .env file.",
    402: "Your account has no credits left.",
    403: "This API key is not allowed to use the model.",
    404: "Not found. Check LLM_BASE_URL and LLM_MODEL in your .env file.",
    429: "The rate limit was reached. Try again later.",
}


def ask_for_json(prompt: str) -> dict[str, Any]:
    """Send one prompt and return the JSON object in the reply.

    Raises OptimizerError if the call fails or the reply is not a JSON object.
    """
    return parse_json_reply(_send(prompt))


def _send(prompt: str) -> str:
    client = InferenceClient(
        base_url=config.get_base_url(),
        api_key=config.get_api_key(),
        timeout=config.get_timeout(),
    )
    request: dict[str, Any] = {
        "model": config.get_model(),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": MAX_TOKENS,
        "temperature": config.get_temperature(),
    }
    effort = config.get_reasoning_effort()
    if effort:
        request["extra_body"] = {"reasoning_effort": effort}
    try:
        try:
            response = _call(client, {**request, "response_format": {"type": "json_object"}})
        except HfHubHTTPError as error:
            # JSON mode is not supported everywhere, and an API may also reject
            # the model's answer in this mode. Ask without it in both cases.
            if _status(error) not in (400, 422):
                raise
            response = _call(client, request)
    except InferenceTimeoutError as error:
        raise OptimizerError(
            "The LLM took too long to answer. Try again, or raise LLM_TIMEOUT_SECONDS in .env."
        ) from error
    except HfHubHTTPError as error:
        status = _status(error)
        hint = HTTP_ERROR_HINTS.get(status, str(error))
        raise OptimizerError(f"The LLM request failed ({status}). {hint}") from error
    except Exception as error:  # Network failures, unsupported model, bad URL.
        raise OptimizerError(f"Could not reach the LLM: {error}") from error

    if not response.choices:
        raise OptimizerError("The LLM returned an empty response.")
    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise OptimizerError("The LLM reply was cut off before it was complete.")
    return choice.message.content or ""


def _call(client: InferenceClient, request: dict[str, Any]) -> Any:
    """Send the request, waiting when a per-minute rate limit is reached."""
    for _ in range(MAX_RATE_LIMIT_WAITS):
        try:
            return client.chat_completion(**request)
        except HfHubHTTPError as error:
            wait = _rate_limit_wait(error)
            if wait is None:
                raise
        print(f"      Rate limit reached. Waiting {wait} seconds...")
        time.sleep(wait)
    return client.chat_completion(**request)


def _status(error: HfHubHTTPError) -> int | None:
    return error.response.status_code if error.response is not None else None


def _rate_limit_wait(error: HfHubHTTPError) -> int | None:
    """Return the seconds to wait, or None if waiting would not help."""
    if _status(error) != 429:
        return None
    try:
        wait = math.ceil(float(error.response.headers.get("retry-after", "")))
    except ValueError:
        return None
    return wait + 1 if 0 <= wait <= MAX_WAIT_SECONDS else None


def parse_json_reply(reply: str) -> dict[str, Any]:
    """Parse the reply strictly as JSON, ignoring only a surrounding ``` fence."""
    text = reply.strip()
    if text.startswith("```") and text.endswith("```") and "\n" in text:
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise OptimizerError(
            f"The LLM did not return valid JSON ({error}). "
            f"Reply started with: {reply.strip()[:200]!r}"
        ) from error
    if not isinstance(data, dict):
        raise OptimizerError("The LLM did not return a JSON object.")
    return data
