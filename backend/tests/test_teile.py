"""The exam formats, and the validator bug that hid inside them."""

from __future__ import annotations

import inspect
import unittest

from backend import agent_service, modules, teile


class TestCoverage(unittest.TestCase):
    """All fifteen Teile must be reachable, or the exam has blind spots."""

    OFFICIAL = {"lesen": 5, "hoeren": 4, "schreiben": 3, "sprechen": 3}

    def test_every_teil_has_a_builder_or_a_fallback(self) -> None:
        for modul, count in self.OFFICIAL.items():
            for teil in range(1, count + 1):
                built = (modul, teil) in teile.BUILDERS
                legacy = (
                    hasattr(modules, f"{modul}_teil")
                    or hasattr(modules, f"{modul}_prompt")
                    or hasattr(modules, f"{modul}_task")
                )
                assert built or legacy, f"{modul} Teil {teil} unreachable"

    def test_the_seven_that_were_missing_are_present(self) -> None:
        for key in (
            ("lesen", 3),
            ("lesen", 4),
            ("lesen", 5),
            ("hoeren", 2),
            ("hoeren", 4),
            ("schreiben", 3),
            ("sprechen", 3),
        ):
            assert key in teile.BUILDERS


class TestStructuralFieldsAreNotGerman(unittest.TestCase):
    """Option labels are not vocabulary, and validating them rejects good work.

    Lesen Teil 3 labels its ads a–f. Those single letters were being checked
    against the Wortliste, found absent, and the whole exercise regenerated —
    every time, until it gave up and served a template. The exercise was fine;
    the validator was reading its scaffolding as prose.
    """

    def test_answer_keys_are_skipped(self) -> None:
        payload = {
            "ads": [{"key": "a", "text": "Zimmer frei."}],
            "situations": [{"text": "Anna sucht ein Zimmer.", "answer": "a"}],
        }
        german = agent_service.german_strings(payload)
        # Check the extracted list, not a joined string: "a" occurs inside
        # "Anna" and a substring assertion would pass for the wrong reason.
        assert "a" not in german
        assert "Zimmer frei." in german

    def test_stance_and_speaker_labels_are_skipped(self) -> None:
        payload = {
            "opinions": [{"name": "Lena", "text": "Gute Idee.", "stance": "dafür"}],
            "turns": [{"speaker": "a", "text": "Ich fahre gern."}],
        }
        german = agent_service.german_strings(payload)
        assert "dafür" not in german
        assert "a" not in german

    def test_short_tokens_are_not_treated_as_words(self) -> None:
        assert agent_service.german_strings({"x": "ab"}) == []

    def test_real_german_still_reaches_the_validator(self) -> None:
        payload = {"text": "Der Zug fährt nach Berlin.", "en": "The train goes to Berlin."}
        german = agent_service.german_strings(payload)
        assert german == ["Der Zug fährt nach Berlin."]


class TestFormatShapes(unittest.TestCase):
    def test_matching_teil_offers_a_none_of_these_option(self) -> None:
        """Ruling out is the skill Teil 3 tests; without x it is pure matching."""
        source = inspect.getsource(teile.lesen_teil3)
        assert '"x"' in source

    def test_single_listen_is_stated_in_the_instruction(self) -> None:
        source = inspect.getsource(teile.hoeren_teil2)
        assert "EINMAL" in source

    def test_formal_register_is_required_in_schreiben_teil3(self) -> None:
        source = inspect.getsource(teile.schreiben_teil3)
        assert "'Sie'" in source


if __name__ == "__main__":
    unittest.main()
