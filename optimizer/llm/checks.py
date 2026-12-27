"""Small helpers used to check the data returned by the LLM."""

import math
from typing import Any

from ..common.errors import InvalidReplyError


def require(condition: bool, message: str) -> None:
    """Stop with a clear message when the LLM response is not usable."""
    if not condition:
        raise InvalidReplyError(f"Invalid LLM response: {message}")


def is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_number(value: Any) -> bool:
    """True for a finite number that is zero or more (bool is not a number here)."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def is_text_list(value: Any) -> bool:
    return isinstance(value, list) and all(is_text(item) for item in value)
