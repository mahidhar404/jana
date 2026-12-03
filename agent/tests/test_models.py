"""Model adapters with the SDK calls replaced: errors become values, never exceptions."""

from __future__ import annotations

import os
from types import SimpleNamespace

import anthropic
import httpx2
import openai
import pytest

from agent import models
from agent.models import Fallback, Generation
from agent.stub import StubModel


def test_fallback_returns_the_first_success() -> None:
    failing = StubModel([Generation("", "a", "remote", 1, error="429")], name="remote")
    working = StubModel(["{}"], name="local")
    result = Fallback([failing, working]).complete([{"role": "user", "content": "x"}])
    assert result.ok
    assert result.provider == "stub"
    assert len(failing.calls) == 1
    assert len(working.calls) == 1


def test_fallback_returns_the_last_failure_when_all_fail() -> None:
    result = Fallback([StubModel(), StubModel()]).complete([])
    assert not result.ok
    assert result.error == "no reply queued"


def openai_reply(text: str) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=3),
    )


def test_openai_compatible_sends_the_schema_and_records_usage(monkeypatch) -> None:
    client = models.OpenAICompatible(models.PROVIDERS["ollama"], "gemma")
    sent: dict = {}

    def create(**kwargs):
        sent.update(kwargs)
        return openai_reply('{"de": "Hallo"}')

    monkeypatch.setattr(client._client.chat.completions, "create", create)
    result = client.complete([{"role": "user", "content": "x"}], json_schema={"type": "object"})
    assert result.ok
    assert (result.input_tokens, result.output_tokens) == (12, 3)
    assert sent["response_format"]["type"] == "json_schema"
    assert sent["reasoning_effort"] == "none"


def test_a_provider_without_schemas_gets_json_mode(monkeypatch) -> None:
    client = models.OpenAICompatible(models.PROVIDERS["deepseek"], "deepseek-chat", "key")
    sent: dict = {}
    monkeypatch.setattr(
        client._client.chat.completions,
        "create",
        lambda **kw: sent.update(kw) or openai_reply("{}"),
    )
    client.complete([], json_schema={"type": "object"})
    assert sent["response_format"] == {"type": "json_object"}
    client.complete([])
    assert sent["response_format"] == {"type": "text"}


def test_an_sdk_error_becomes_a_failed_generation(monkeypatch) -> None:
    client = models.OpenAICompatible(models.PROVIDERS["ollama"], "gemma")

    def boom(**kwargs):
        raise openai.APIConnectionError(request=httpx2.Request("POST", "http://x"))

    monkeypatch.setattr(client._client.chat.completions, "create", boom)
    result = client.complete([])
    assert not result.ok
    assert result.error is not None
    assert "APIConnectionError" in result.error


def request_for_anthropic():
    return httpx2.Request("POST", "http://x")


def anthropic_reply(text: str, stop: str = "end_turn") -> SimpleNamespace:
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)],
        stop_reason=stop,
        usage=SimpleNamespace(input_tokens=20, output_tokens=5),
    )


def test_claude_gets_the_system_prompt_apart_and_a_low_effort_format(monkeypatch) -> None:
    client = models.AnthropicClient("claude-opus-5-5", "key")
    sent: dict = {}
    monkeypatch.setattr(
        client._client.messages,
        "create",
        lambda **kw: sent.update(kw) or anthropic_reply('{"a": 1}'),
    )
    result = client.complete(
        [{"role": "system", "content": "be brief"}, {"role": "user", "content": "hi"}],
        json_schema={"type": "object"},
    )
    assert result.ok
    assert result.provider == "anthropic"
    assert sent["system"] == "be brief"
    assert sent["messages"] == [{"role": "user", "content": "hi"}]
    assert sent["output_config"]["effort"] == "low"
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert "temperature" not in sent


@pytest.mark.parametrize(
    ("stop", "error"), [("refusal", "refusal"), ("max_tokens", "cut off at max_tokens")]
)
def test_a_claude_refusal_or_cutoff_is_a_failure(monkeypatch, stop: str, error: str) -> None:
    client = models.AnthropicClient("claude-opus-5-5", "key")
    monkeypatch.setattr(client._client.messages, "create", lambda **kw: anthropic_reply("{", stop))
    assert client.complete([]).error == error


def test_a_claude_api_error_is_a_failure(monkeypatch) -> None:
    client = models.AnthropicClient("claude-opus-5-5", "key")

    def boom(**kwargs):
        raise anthropic.APIConnectionError(request=request_for_anthropic())

    monkeypatch.setattr(client._client.messages, "create", boom)
    assert not client.complete([]).ok


def test_a_missing_key_is_refused_by_name(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        models.client_for("anthropic")
    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY"):
        models.client_for("deepseek")


def test_authoring_prefers_claude_then_falls_back_to_local(monkeypatch) -> None:
    for name in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "k")
    assert models.configured_remotes() == ["anthropic", "deepseek"]
    chain = models.authoring_client()
    assert chain.name.startswith("anthropic:claude-opus-5-5")
    assert chain.name.endswith("ollama:gemma4:12b-mlx")
    assert models.local_client().name == "ollama:gemma4:12b-mlx"


def test_dotenv_fills_only_what_the_shell_has_not_set(tmp_path, monkeypatch) -> None:
    env = tmp_path / ".env"
    env.write_text('# keys\nJANA_TEST_A="from file"\nJANA_TEST_B=file\nnot a line\n')
    monkeypatch.setenv("JANA_TEST_B", "shell")
    monkeypatch.delenv("JANA_TEST_A", raising=False)
    models.load_dotenv(env)
    assert os.environ["JANA_TEST_A"] == "from file"
    assert os.environ["JANA_TEST_B"] == "shell"
    monkeypatch.delenv("JANA_TEST_A")
    models.load_dotenv(tmp_path / "missing")
