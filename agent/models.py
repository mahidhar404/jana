"""The one way Jana talks to a language model.

Two models (Mahi, 4 December 2026): **DeepSeek** serves every call, and **Gemma**
(`gemma4:12b`) runs on this Mac through `mlx_lm.server`, with the LoRA adapter
trained by `train/` when there is one. Both speak the OpenAI chat API, so both go
through the `openai` SDK; each is a row in `PROVIDERS`.

Every task tries DeepSeek first and falls back to Gemma, so the app keeps working
offline. The eval harness runs the same task on either one, which is how a trained
adapter earns a task: by matching DeepSeek on it.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import openai

Messages = list[dict[str, str]]

LOCAL_TIMEOUT_S = 120
REMOTE_TIMEOUT_S = 60


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    key_env: str | None
    model_env: str
    default_model: str
    # Neither DeepSeek nor mlx_lm.server enforces a JSON schema, so the schema goes in
    # the prompt and Pydantic does the checking (with a retry that names the error).
    json_schema: bool
    timeout_s: int


PROVIDERS: dict[str, Provider] = {
    "deepseek": Provider(
        "deepseek",
        "https://api.deepseek.com",
        "DEEPSEEK_API_KEY",
        "JANA_DEEPSEEK_MODEL",
        "deepseek-chat",
        False,
        REMOTE_TIMEOUT_S,
    ),
    "gemma": Provider(
        "gemma",
        os.environ.get("JANA_GEMMA_URL", "http://127.0.0.1:8081/v1"),
        None,
        "JANA_GEMMA_MODEL",
        # mlx_lm.server's name for the model (and adapter) it was started with.
        "default_model",
        False,
        LOCAL_TIMEOUT_S,
    ),
}

# Order every task tries them in.
PREFERENCE = ("deepseek", "gemma")

# Gemma 4 opens its answer with a thinking channel, empty when thinking is off:
# `<|channel>thought ... <channel|>`. It is not part of the answer.
THOUGHT = re.compile(r"^\s*<\|channel>.*?<channel\|>\s*", re.S)


@dataclass
class Generation:
    """One model call, kept whole: what came back, what it cost, and whether it failed.

    A failure is a value, not an exception, because the eval harness counts failures
    and the app falls back on them; neither may lose one.
    """

    text: str
    model: str
    provider: str
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.text)


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text, exactly as the model wrote it


@dataclass
class ToolTurn:
    """One step of a tool-using conversation: text, tool calls, or a failure."""

    message: dict[str, Any]  # the assistant message, to append to the history as is
    calls: list[ToolCall]
    generation: Generation


class ModelClient(Protocol):
    name: str

    def complete(
        self,
        messages: Messages,
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.4,
        max_tokens: int = 600,
    ) -> Generation: ...


@dataclass
class OpenAICompatible:
    """A provider reached through the OpenAI SDK."""

    provider: Provider
    model: str
    api_key: str = "local"
    name: str = field(init=False)

    def __post_init__(self) -> None:
        self.name = f"{self.provider.name}:{self.model}"
        self._client = openai.OpenAI(
            base_url=self.provider.base_url,
            api_key=self.api_key,
            timeout=self.provider.timeout_s,
            max_retries=1,
        )

    def complete(
        self,
        messages: Messages,
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.4,
        max_tokens: int = 600,
    ) -> Generation:
        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=self._response_format(json_schema),  # type: ignore[arg-type]
            )
        except openai.OpenAIError as exc:
            return Generation(
                "",
                self.model,
                self.provider.name,
                _ms(started),
                error=f"{type(exc).__name__}: {exc}",
            )
        usage = response.usage
        raw = (response.choices[0].message.content or "") if response.choices else ""
        text = THOUGHT.sub("", raw).strip()
        return Generation(
            text,
            self.model,
            self.provider.name,
            _ms(started),
            usage.prompt_tokens if usage else 0,
            usage.completion_tokens if usage else 0,
            None if text else "empty reply",
        )

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4000,
    ) -> ToolTurn:
        """One step of function calling (OpenAI's `tools`, which DeepSeek speaks)."""
        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=messages,  # type: ignore[arg-type]
                tools=tools,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except openai.OpenAIError as exc:
            failed = Generation(
                "",
                self.model,
                self.provider.name,
                _ms(started),
                error=f"{type(exc).__name__}: {exc}",
            )
            return ToolTurn({}, [], failed)
        usage = response.usage
        message = response.choices[0].message
        calls = [
            ToolCall(c.id, c.function.name, c.function.arguments or "{}")
            for c in (message.tool_calls or [])
            if c.type == "function"
        ]
        text = message.content or ""
        generation = Generation(
            text,
            self.model,
            self.provider.name,
            _ms(started),
            usage.prompt_tokens if usage else 0,
            usage.completion_tokens if usage else 0,
            None if (text or calls) else "empty reply",
        )
        record: dict[str, Any] = {"role": "assistant", "content": text}
        if calls:
            record["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.name, "arguments": c.arguments},
                }
                for c in calls
            ]
        return ToolTurn(record, calls, generation)

    def _response_format(self, json_schema: dict[str, Any] | None) -> dict[str, Any]:
        if json_schema is None:
            return {"type": "text"}
        if self.provider.json_schema:
            return {"type": "json_schema", "json_schema": {"name": "reply", "schema": json_schema}}
        return {"type": "json_object"}


@dataclass
class Fallback:
    """Try each client in order; return the first success, or the last failure."""

    clients: list[ModelClient]
    name: str = field(init=False)

    def __post_init__(self) -> None:
        self.name = " > ".join(c.name for c in self.clients)

    def complete(
        self,
        messages: Messages,
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.4,
        max_tokens: int = 600,
    ) -> Generation:
        result = Generation("", "", "none", 0, error="no model configured")
        for client in self.clients:
            result = client.complete(
                messages, json_schema=json_schema, temperature=temperature, max_tokens=max_tokens
            )
            if result.ok:
                return result
        return result


DOTENV = Path(__file__).resolve().parent.parent / ".env"


def load_dotenv(path: Path = DOTENV) -> None:
    """Read `.env` into the environment for the app. Tests never call this."""
    if not path.exists():
        return
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def client_for(provider_name: str, model: str | None = None) -> ModelClient:
    """A client for one named provider, as the eval harness asks for it."""
    provider = PROVIDERS[provider_name]
    key = os.environ.get(provider.key_env, "") if provider.key_env else "local"
    if not key:
        raise RuntimeError(f"{provider.key_env} is not set")
    return OpenAICompatible(
        provider, model or os.environ.get(provider.model_env, provider.default_model), key
    )


def configured() -> list[str]:
    """Providers that can be called: DeepSeek needs its key; Gemma needs nothing."""
    return [
        name
        for name in PREFERENCE
        if PROVIDERS[name].key_env is None or os.environ.get(PROVIDERS[name].key_env or "")
    ]


def default_client() -> ModelClient:
    """Every task: DeepSeek first, Gemma when DeepSeek fails or has no key."""
    return Fallback([client_for(name) for name in configured()])


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def reachable(provider_name: str) -> bool:
    """Whether the provider answers at all (a model list, not a generation)."""
    provider = PROVIDERS[provider_name]
    key = os.environ.get(provider.key_env or "", "") if provider.key_env else "local"
    if not key:
        return False
    try:
        openai.OpenAI(
            base_url=provider.base_url, api_key=key, timeout=3, max_retries=0
        ).models.list()
    except openai.OpenAIError:
        return False
    return True
