"""
llm_adapter.py
==============
Pluggable LLM adapter interface.
- DeterministicOfflineAdapter: default zero-API-key deterministic engine
- OpenAICompatibleAdapter: optional live LLM enrichment via standard REST API
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from typing import Any


class BaseLLMAdapter(ABC):
    """Protocol for pluggable LLM providers inside NIRAN TASKFORGE AI."""

    name: str = "base"

    @abstractmethod
    def complete(self, prompt: str, system: str = "") -> str:
        """Return completion text for *prompt*."""


class DeterministicOfflineAdapter(BaseLLMAdapter):
    """
    Deterministic offline adapter (no API key or network required).
    Returns structured grounding metadata rather than invoking an external API.
    """

    name = "deterministic-offline"

    def complete(self, prompt: str, system: str = "") -> str:
        return json.dumps({"mode": self.name, "prompt_chars": len(prompt)})


class OpenAICompatibleAdapter(BaseLLMAdapter):
    """
    Optional OpenAI-compatible chat completions adapter (works with OpenAI,
    OpenRouter, vLLM, Ollama, etc. via base_url + api_key).
    """

    name = "openai-compatible"

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: int = 60,
    ) -> None:
        self.model = model
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def complete(self, prompt: str, system: str = "") -> str:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured for OpenAICompatibleAdapter.")
        import requests

        messages: list[dict[str, Any]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={"model": self.model, "messages": messages, "temperature": 0.2},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
