"""AI tutor backend: Claude (Anthropic) or OpenAI, chosen by the API key found in .env.

Every feature goes through `complete()` / `complete_json()`, so tests can swap the
provider with `set_provider(FakeProvider(...))`.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Protocol

import httpx

from deutsch_hub import config


class AIError(Exception):
    pass


class Provider(Protocol):
    name: str

    def chat(self, system: str, messages: list[dict], max_tokens: int = 1500) -> str: ...


@dataclass
class AnthropicProvider:
    api_key: str
    model: str
    name: str = "Claude"

    def chat(self, system: str, messages: list[dict], max_tokens: int = 1500) -> str:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": self.model, "max_tokens": max_tokens, "system": system, "messages": messages},
            timeout=120,
        )
        if r.status_code != 200:
            raise AIError(f"Claude respondió {r.status_code}: {r.text[:300]}")
        return "".join(b.get("text", "") for b in r.json().get("content", []))


@dataclass
class OpenAIProvider:
    api_key: str
    model: str
    name: str = "OpenAI"

    def chat(self, system: str, messages: list[dict], max_tokens: int = 1500) -> str:
        r = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "max_tokens": max_tokens, "messages": [{"role": "system", "content": system}, *messages]},
            timeout=120,
        )
        if r.status_code != 200:
            raise AIError(f"OpenAI respondió {r.status_code}: {r.text[:300]}")
        return r.json()["choices"][0]["message"]["content"]


_override: Provider | None = None


def set_provider(p: Provider | None) -> None:
    global _override
    _override = p


def get_provider() -> Provider | None:
    if _override is not None:
        return _override
    config.load_dotenv()
    if os.environ.get("ANTHROPIC_API_KEY"):
        return AnthropicProvider(os.environ["ANTHROPIC_API_KEY"], os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"))
    if os.environ.get("OPENAI_API_KEY"):
        return OpenAIProvider(os.environ["OPENAI_API_KEY"], os.environ.get("OPENAI_MODEL", "gpt-4o-mini"))
    return None


def status() -> dict:
    p = get_provider()
    return {"available": p is not None, "provider": p.name if p else None}


def _require() -> Provider:
    p = get_provider()
    if p is None:
        raise AIError("No hay API key. Añade ANTHROPIC_API_KEY u OPENAI_API_KEY en el archivo .env y reinicia la app.")
    return p


def complete(system: str, messages: list[dict], max_tokens: int = 1500) -> str:
    return _require().chat(system, messages, max_tokens)


def extract_json(text: str):
    """Models sometimes wrap JSON in ```json fences or add a sentence; take the first JSON value."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise AIError("La IA no devolvió JSON")
    depth, in_str, esc = 0, False, False
    opener = text[start]
    closer = "}" if opener == "{" else "]"
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            esc = (c == "\\") and not esc
            if c == '"' and not esc:
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == opener:
            depth += 1
        elif c == closer:
            depth -= 1
            if depth == 0:
                return json.loads(text[start : i + 1])
    raise AIError("JSON incompleto en la respuesta de la IA")


def complete_json(system: str, user: str, max_tokens: int = 3000):
    return extract_json(complete(system, [{"role": "user", "content": user}], max_tokens))


LEARNER = (
    "El estudiante es hispanohablante, vive y trabaja en Alemania (técnico de fibra óptica), "
    "está pasando de A2 a C1 y aprende mejor con explicaciones desde la base y ejemplos concretos."
)
