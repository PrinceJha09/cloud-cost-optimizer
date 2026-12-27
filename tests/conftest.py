"""Shared by all tests: a fake LLM, so that no test needs an API key or the network."""

import json

import pytest

from optimizer.llm import llm_client


class FakeLLM:
    """Gives prepared replies in order and remembers the prompts it received."""

    def __init__(self):
        self.replies = []
        self.prompts = []

    def will_reply(self, *replies):
        """Set the next replies: text is sent as it is, other data as JSON."""
        self.replies = [r if isinstance(r, str) else json.dumps(r) for r in replies]

    def send(self, prompt):
        self.prompts.append(prompt)
        assert self.replies, "The code made more LLM calls than the test expected."
        return self.replies.pop(0)


@pytest.fixture(autouse=True)
def llm(monkeypatch):
    """Replace the function that contacts the LLM. The JSON parsing stays real.

    Retries are off, so that each test sees the error of the one reply it sets.
    test_prompt_retry.py turns them on again.
    """
    fake = FakeLLM()
    monkeypatch.setattr(llm_client, "MAX_RETRIES", 0)
    monkeypatch.setattr(llm_client, "_send", fake.send)
    return fake
