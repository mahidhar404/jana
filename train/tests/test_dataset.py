"""The training set: right answers from the data, no eval leakage, the teacher cached."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend import store
from backend.store import Record
from train import dataset, gate, run


def test_a_word_teaches_article_plural_gloss_and_a_real_sentence() -> None:
    words = [{"lemma": "Flughafen", "gender": "der", "plural": "¨-", "gloss_en": "airport"}]
    index = dataset._sentence_index(["Wir treffen uns am Flughafen um acht Uhr."])
    meaning, back = dataset.word_examples(words, index)
    answer = meaning.record["messages"][-1]["content"]
    assert answer.startswith("der Flughafen (Plural: die Flughäfen): airport.")
    assert "am Flughafen um acht Uhr" in answer
    assert back.record["messages"][1]["content"] == 'Wie sagt man "airport" auf Deutsch?'


@pytest.mark.parametrize(
    ("lemma", "plural", "expected"),
    [
        ("Stift", "-e", "die Stifte"),
        ("Lehrerin", "-nen", "die Lehrerinnen"),
        ("Zimmer", "-", "die Zimmer"),
        ("Arbeitsplatz", "¨-e", "die Arbeitsplätze"),
        ("Maus", "¨-e", "die Mäuse"),
        ("Amt", "¨-er", "die Ämter"),
        ("Vogel", "¨-", "die Vögel"),
        ("Museum", "-een", "die Museen"),
        ("Eltern", "Pl.", None),
    ],
)
def test_plural_notation_becomes_the_word(lemma: str, plural: str, expected: str | None) -> None:
    assert dataset.plural_form(lemma, plural) == expected


def test_words_with_a_placeholder_gloss_are_not_taught() -> None:
    assert dataset.word_examples([{"lemma": "x", "gloss_en": "[todo]"}], {}) == []


def test_every_example_carries_janas_system_prompt() -> None:
    record = dataset.chat("Hallo?", "Hallo!")
    assert [m["role"] for m in record["messages"]] == ["system", "user", "assistant"]
    assert record["messages"][0]["content"] == dataset.SYSTEM


def test_an_example_containing_an_eval_sentence_is_a_leak() -> None:
    held_out = {"Ich habe ein Hund."}
    leak = dataset.Example("memory", dataset.chat("Ich habe ein Hund.", "Ich habe einen Hund."))
    fine = dataset.Example("memory", dataset.chat("Ich habe eine Katze.", "Gut!"))
    assert dataset.leaks(leak, held_out)
    assert not dataset.leaks(fine, held_out)


def test_the_eval_cases_are_read_as_held_out() -> None:
    held_out = dataset.eval_sentences()
    assert held_out, "the eval cases must be found, or leakage goes unchecked"


def test_only_the_learners_corrected_story_lines_become_examples() -> None:
    rows = [
        {
            "type": "story_turn",
            "speaker": "learner",
            "learner_input": "I am from India.",
            "de": "Ich komme aus Indien.",
            "correction": "Use 'komme aus'.",
        },
        {"type": "story_turn", "speaker": "npc", "de": "Guten Morgen!"},
        {"type": "event", "learner_input": "x"},
    ]
    (example,) = dataset.memory_examples(rows)
    assert example.record["messages"][-1]["content"] == (
        "Auf Deutsch: Ich komme aus Indien.\nUse 'komme aus'."
    )


def test_unusable_or_untranslated_clips_are_dropped(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(dataset, "TEACHER_DIR", tmp_path)
    dataset.save_cache(
        "clips",
        [
            {"id": "clip:1", "usable": True, "en": "Hello.", "note": "", "text": "Hallo."},
            {"id": "clip:2", "usable": False, "en": "cut off", "note": "", "text": "seiner Pause"},
            {"id": "clip:3", "usable": True, "en": "", "note": "", "text": "Ähm"},
        ],
    )
    examples = dataset.clip_examples({"clip:1": "Hallo."}, log=lambda _: None)
    assert [e.record["messages"][-1]["content"] for e in examples] == ["„Hallo.“ heißt: Hello."]


def test_the_teacher_is_not_asked_twice_for_a_cached_clip(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(dataset, "TEACHER_DIR", tmp_path)
    asked: list[list] = []
    monkeypatch.setattr(
        dataset,
        "_teach_clips",
        lambda batch: (
            asked.append(batch)
            or [{"id": cid, "usable": True, "en": "x", "note": "", "text": t} for cid, t in batch]
        ),
    )
    dataset.clip_examples({"clip:1": "Hallo."}, log=lambda _: None)
    dataset.clip_examples({"clip:1": "Hallo."}, log=lambda _: None)
    assert len(asked) == 1


def test_a_teacher_reply_that_is_not_the_schema_is_dropped(monkeypatch) -> None:
    monkeypatch.setattr(dataset, "ask_deepseek", lambda prompt, max_tokens: {"items": "nope"})
    assert dataset._teach_clips([("clip:1", "Hallo.")]) == []


def test_teacher_answers_are_matched_back_by_number(monkeypatch) -> None:
    reply = {
        "items": [
            {"n": 2, "usable": True, "en": "Bye.", "note": ""},
            {"n": 1, "usable": True, "en": "Hello.", "note": ""},
            {"n": 9, "usable": True, "en": "invented", "note": ""},
        ]
    }
    monkeypatch.setattr(dataset, "ask_deepseek", lambda prompt, max_tokens: reply)
    rows = dataset._teach_clips([("clip:7", "Hallo."), ("clip:8", "Tschüss.")])
    assert {(r["id"], r["en"]) for r in rows} == {("clip:7", "Hello."), ("clip:8", "Bye.")}


def test_the_allowed_forms_come_from_the_store() -> None:
    store.put(
        "words", [Record("word:1", "Flughafen — airport", {"lemma": "Flughafen", "cefr": "A1"})]
    )
    store.put("lexicon", [Record("form:abbiegen", "abbiegen", {"cefr": "B1"})])
    allowed = dataset.allowed_forms()
    assert {"flughafen", "abbiegen", "und"} <= allowed


@pytest.mark.parametrize("version", ["vtest"])
def test_build_writes_a_split_and_a_manifest(monkeypatch, tmp_path: Path, version: str) -> None:
    monkeypatch.setattr(dataset, "TRAIN_DIR", tmp_path)
    monkeypatch.setattr(dataset, "TEACHER_DIR", tmp_path / "teacher")
    monkeypatch.setattr(dataset, "_teach_clips", lambda batch: [])
    monkeypatch.setattr(dataset, "_teach_grammar", lambda point: None)
    store.put(
        "words",
        [
            Record(
                f"word:{i}", f"Wort{i} — word {i}", {"lemma": f"Wort{i}", "gloss_en": f"word {i}"}
            )
            for i in range(30)
        ],
    )
    manifest = dataset.build(version, log=lambda _: None)
    assert manifest["train"] + manifest["valid"] == 60
    assert manifest["by_source"]["words"] == 60
    lines = (tmp_path / version / "train.jsonl").read_text().splitlines()
    assert all("messages" in json.loads(line) for line in lines)


def test_an_adapter_is_kept_only_when_it_is_no_worse(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(run, "ADAPTERS", tmp_path)
    monkeypatch.setattr(run, "CURRENT", tmp_path / "current")
    (tmp_path / "v1").mkdir()
    base = {"pass_rate": 0.9, "schema_validity": 1.0}
    worse = {"pass_rate": 0.8, "schema_validity": 1.0}
    same = {"pass_rate": 0.9, "schema_validity": 1.0}
    assert not gate.decide(base, worse)
    assert gate.decide(base, same)
    assert not run.promote("v1", {"base": base, "adapter": worse}, keep=False)
    assert not (tmp_path / "current").exists()
    assert run.promote("v1", {"base": base, "adapter": same}, keep=True)
    assert (tmp_path / "current").resolve() == (tmp_path / "v1").resolve()
    decisions = (tmp_path / "promotions.jsonl").read_text().splitlines()
    assert [json.loads(d)["promoted"] for d in decisions] == [False, True]


def test_iterations_cover_the_set_once_per_epoch() -> None:
    assert run.iterations(7187, 1.0) == 3594
    assert run.iterations(10, 0.5) == 3
