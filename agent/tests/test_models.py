"""Model adapters with the SDK calls replaced: errors become values, never exceptions."""

from __future__ import annotations

import os
from types import SimpleNamespace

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


def test_openai_compatible_records_usage_and_drops_gemmas_thought_channel(monkeypatch) -> None:
    client = models.OpenAICompatible(models.PROVIDERS["gemma"], "default_model")
    sent: dict = {}

    def create(**kwargs):
        sent.update(kwargs)
        return openai_reply('<|channel>thought\n<channel|>{"de": "Hallo"}')

    monkeypatch.setattr(client._client.chat.completions, "create", create)
    result = client.complete([{"role": "user", "content": "x"}], json_schema={"type": "object"})
    assert result.ok
    assert result.text == '{"de": "Hallo"}'
    assert (result.input_tokens, result.output_tokens) == (12, 3)
    # mlx_lm.server enforces no schema: JSON mode, and Pydantic checks the shape.
    assert sent["response_format"] == {"type": "json_object"}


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
    client = models.OpenAICompatible(models.PROVIDERS["gemma"], "default_model")

    def boom(**kwargs):
        raise openai.APIConnectionError(request=httpx2.Request("POST", "http://x"))

    monkeypatch.setattr(client._client.chat.completions, "create", boom)
    result = client.complete([])
    assert not result.ok
    assert result.error is not None
    assert "APIConnectionError" in result.error


def test_a_missing_key_is_refused_by_name(monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY"):
        models.client_for("deepseek")


def test_every_task_tries_deepseek_then_gemma(monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "k")
    assert models.configured() == ["deepseek", "gemma"]
    assert models.default_client().name == "deepseek:deepseek-chat > gemma:default_model"


def test_without_a_deepseek_key_gemma_serves_alone(monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert models.default_client().name == "gemma:default_model"
    assert not models.reachable("deepseek")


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
