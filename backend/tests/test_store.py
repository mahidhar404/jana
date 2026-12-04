"""The Chroma workspace: history is append-only, content is replaceable, recall works."""

from __future__ import annotations

import pytest

from backend import store
from backend.store import AppendOnlyError, ModelCall, Record


def test_events_are_appended_in_order_and_read_back_decoded() -> None:
    store.append_event("attempt", {"item": "word:1", "correct": False}, "missed der Flughafen")
    store.append_event("attempt", {"item": "word:1", "correct": True}, "got der Flughafen")
    log = store.events()
    assert [e["seq"] for e in log] == [1, 2]
    assert [e["payload"]["correct"] for e in log] == [False, True]
    assert [e["kind"] for e in store.events(["attempt"])] == ["attempt", "attempt"]


def test_history_refuses_replacement_and_duplicate_ids() -> None:
    record = Record("old:event:1", "met der Pass")
    store.append("memory", [record])
    with pytest.raises(AppendOnlyError):
        store.put("memory", [record])
    with pytest.raises(AppendOnlyError):
        store.append("memory", [record])
    assert store.append("memory", [record], skip_existing=True) == 0
    assert store.counts()["memory"] == 1


def test_content_is_replaced_by_id() -> None:
    store.put("words", [Record("word:1", "Pass — passport", {"lemma": "Pass"})])
    store.put("words", [Record("word:1", "Pass — passport", {"lemma": "Pass", "cefr": "A1"})])
    got = store.collection("words").get(ids=["word:1"], include=["metadatas"])
    assert got["metadatas"] == [{"lemma": "Pass", "cefr": "A1"}]
    with pytest.raises(ValueError, match="content"):
        store.append("words", [Record("word:2", "x")])


def test_metadata_is_cleaned_for_chroma() -> None:
    cleaned = store.clean({"a": None, "b": 1, "c": [1, 2], "d": {"x": "ä"}, "e": True})
    assert cleaned == {"b": 1, "c": "[1, 2]", "d": '{"x": "ä"}', "e": True}


def test_search_finds_the_same_text_first() -> None:
    store.put("clips", [Record(f"clip:{i}", text) for i, text in enumerate(["Hallo", "Tschüss"])])
    best = store.search("clips", "Tschüss", n=1)[0]
    assert best["id"] == "clip:1"
    assert best["similarity"] == pytest.approx(1.0, abs=1e-5)


def test_an_unknown_collection_is_refused() -> None:
    with pytest.raises(KeyError):
        store.collection("progress")


def test_model_calls_are_appended_and_never_replaced() -> None:
    call_id = store.append_model_call(
        ModelCall(
            task="CorrectionResult",
            model="stub",
            provider="test",
            prompt="correct this",
            output='{"has_error": false}',
            passed=True,
            latency_ms=12,
            input_tokens=10,
            output_tokens=4,
        )
    )
    assert call_id.startswith("call:")
    assert store.counts()["model_calls"] == 1
    with pytest.raises(AppendOnlyError):
        store.put("model_calls", [Record(call_id, "rewrite")])
    with pytest.raises(AppendOnlyError):
        store.remove("model_calls", [call_id])
    with pytest.raises(AppendOnlyError):
        store.update_metadata("model_calls", call_id, {"passed": False})
    assert store.counts()["model_calls"] == 1


def test_a_model_call_keeps_a_long_prompt_and_caps_a_runaway() -> None:
    prompt = "ä" * 9000
    output = "ö" * 9000
    call_id = store.append_model_call(
        ModelCall(task="StoryVerdict", model="stub", provider="test", prompt=prompt, output=output)
    )
    meta = store.collection("model_calls").get(ids=[call_id], include=["metadatas"])["metadatas"]
    assert meta is not None
    assert meta[0] is not None
    assert meta[0]["prompt"] == prompt
    assert meta[0]["output"] == output
    huge = "x" * (store.MODEL_CALL_TEXT_LIMIT + 25)
    capped = store.append_model_call(
        ModelCall(task="StoryVerdict", model="stub", provider="test", prompt=huge, output=huge)
    )
    stored = store.collection("model_calls").get(ids=[capped], include=["metadatas"])["metadatas"]
    assert stored is not None
    assert stored[0] is not None
    kept_prompt, kept_output = stored[0]["prompt"], stored[0]["output"]
    assert isinstance(kept_prompt, str)
    assert isinstance(kept_output, str)
    assert len(kept_prompt) == store.MODEL_CALL_TEXT_LIMIT
    assert len(kept_output) == store.MODEL_CALL_TEXT_LIMIT
