"""The one way Jana talks to a language model.

Every provider is reached through its OpenAI-compatible endpoint with the `openai`
SDK: Ollama on this machine, DeepSeek, OpenRouter and Anthropic. A provider is a
row in `PROVIDERS`, not a module, so adding one is a line, and the eval harness can
run the same task on any of them.

Routing follows who can detect the error. German the learner learns *from* goes to
the strongest configured remote model first, because a beginner cannot audit it;
the local model is the fallback. English explanations can run locally.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import anthropic
import openai

Messages = list[dict[str, str]]

LOCAL_TIMEOUT_S = 90
REMOTE_TIMEOUT_S = 60


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    key_env: str | None
    model_env: str
    default_model: str
    # Ollama and OpenRouter accept a JSON schema; DeepSeek accepts only "some JSON",
    # so there the schema goes in the prompt and Pydantic does the checking.
    json_schema: bool
    timeout_s: int
    # Extra request fields. Ollama's OpenAI endpoint lets gemma think by default,
    # and the hidden reasoning spent an 800-token budget and cut the JSON off
    # mid-object; `reasoning_effort: none` turns it off and is 8x faster.
    request: tuple[tuple[str, str], ...] = ()


PROVIDERS: dict[str, Provider] = {
    "ollama": Provider(
        "ollama",
        os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/v1",
        None,
        "JANA_LOCAL_MODEL",
        "gemma4:12b-mlx",
        True,
        LOCAL_TIMEOUT_S,
        (("reasoning_effort", "none"),),
    ),
    "deepseek": Provider(
        "deepseek",
        "https://api.deepseek.com",
        "DEEPSEEK_API_KEY",
        "JANA_DEEPSEEK_MODEL",
        "deepseek-chat",
        False,
        REMOTE_TIMEOUT_S,
    ),
    "openrouter": Provider(
        "openrouter",
        "https://openrouter.ai/api/v1",
        "OPENROUTER_API_KEY",
        "JANA_OPENROUTER_MODEL",
        "openrouter/auto",
        True,
        REMOTE_TIMEOUT_S,
    ),
}

# Claude is reached through Anthropic's own SDK, not an OpenAI-compatible shim, so
# it has its own client below rather than a row above.
ANTHROPIC_KEY_ENV = "ANTHROPIC_API_KEY"
ANTHROPIC_MODEL_ENV = "JANA_ANTHROPIC_MODEL"
ANTHROPIC_DEFAULT_MODEL = "claude-opus-5-5"

# Remote providers in preference order for German the learner learns from.
REMOTE_PREFERENCE = ("anthropic", "openrouter", "deepseek")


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
    api_key: str = "ollama"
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
                **dict(self.provider.request),  # type: ignore[arg-type]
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
        text = (response.choices[0].message.content or "").strip() if response.choices else ""
        return Generation(
            text,
            self.model,
            self.provider.name,
            _ms(started),
            usage.prompt_tokens if usage else 0,
            usage.completion_tokens if usage else 0,
            None if text else "empty reply",
        )

    def _response_format(self, json_schema: dict[str, Any] | None) -> dict[str, Any]:
        if json_schema is None:
            return {"type": "text"}
        if self.provider.json_schema:
            return {"type": "json_schema", "json_schema": {"name": "reply", "schema": json_schema}}
        return {"type": "json_object"}


@dataclass
class AnthropicClient:
    """Claude through the official SDK, with structured output from `output_config`."""

    model: str
    api_key: str
    name: str = field(init=False)

    def __post_init__(self) -> None:
        self.name = f"anthropic:{self.model}"
        self._client = anthropic.Anthropic(
            api_key=self.api_key, timeout=REMOTE_TIMEOUT_S, max_retries=1
        )

    def complete(
        self,
        messages: Messages,
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.4,
        max_tokens: int = 600,
    ) -> Generation:
        # Current Claude models reject sampling parameters, so `temperature` is
        # accepted for the protocol and not sent.
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        turns = [m for m in messages if m["role"] != "system"]
        # One sentence of correction or dialogue is not hard reasoning; low effort
        # keeps a learner's turn fast. The eval harness measures whether it holds.
        output_config: dict[str, Any] = {"effort": "low"}
        if json_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": json_schema}
        started = time.perf_counter()
        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=max(max_tokens, 2000),
                system=system,
                messages=turns,  # type: ignore[arg-type]
                output_config=output_config,  # type: ignore[arg-type]
            )
        except anthropic.APIError as exc:
            return Generation(
                "", self.model, "anthropic", _ms(started), error=f"{type(exc).__name__}: {exc}"
            )
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        error = None
        if response.stop_reason == "refusal":
            error = "refusal"
        elif response.stop_reason == "max_tokens":
            error = "cut off at max_tokens"
        elif not text:
            error = "empty reply"
        return Generation(
            text,
            self.model,
            "anthropic",
            _ms(started),
            response.usage.input_tokens,
            response.usage.output_tokens,
            error,
        )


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
    if provider_name == "anthropic":
        key = os.environ.get(ANTHROPIC_KEY_ENV, "")
        if not key:
            raise RuntimeError(f"{ANTHROPIC_KEY_ENV} is not set")
        return AnthropicClient(
            model or os.environ.get(ANTHROPIC_MODEL_ENV, ANTHROPIC_DEFAULT_MODEL), key
        )
    provider = PROVIDERS[provider_name]
    key = os.environ.get(provider.key_env, "") if provider.key_env else "ollama"
    if not key:
        raise RuntimeError(f"{provider.key_env} is not set")
    return OpenAICompatible(
        provider, model or os.environ.get(provider.model_env, provider.default_model), key
    )


def configured_remotes() -> list[str]:
    keys = {
        "anthropic": ANTHROPIC_KEY_ENV,
        **{name: p.key_env or "" for name, p in PROVIDERS.items()},
    }
    return [name for name in REMOTE_PREFERENCE if os.environ.get(keys[name])]


def authoring_client() -> ModelClient:
    """For German the learner learns from: strongest remote first, local last."""
    return Fallback([client_for(name) for name in configured_remotes()] + [client_for("ollama")])


def local_client() -> ModelClient:
    """For English explanation and offline jobs, where a local model is enough."""
    return client_for("ollama")


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def ollama_up() -> bool:
    provider = PROVIDERS["ollama"]
    try:
        openai.OpenAI(
            base_url=provider.base_url, api_key="ollama", timeout=2, max_retries=0
        ).models.list()
    except openai.OpenAIError:
        return False
    return True
