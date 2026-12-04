"""A small story written straight into the temporary Chroma store, for tests.

Three people and two places, and day plans that the tests ask for. Real runs get
their story from DeepSeek through `backend/storyline.py`.
"""

from __future__ import annotations

import json
from typing import Any

from backend import store, storyplan

CAST = [
    {
        "id": "lena",
        "name": "Lena",
        "role_en": "the woman he will marry",
        "description_en": "A nurse.",
        "goal_en": "A life she chooses.",
        "first_day": 3,
    },
    {
        "id": "herr_krause",
        "name": "Herr Krause",
        "role_en": "his landlord",
        "description_en": "Grumpy.",
        "goal_en": "Quiet tenants.",
        "first_day": 2,
    },
    {
        "id": "tom",
        "name": "Tom",
        "role_en": "a colleague",
        "description_en": "Kind.",
        "goal_en": "A promotion.",
        "first_day": 6,
    },
]
PLACES = [
    {"id": "ber", "name_de": "Flughafen BER", "description_en": "The airport.", "first_day": 1},
    {"id": "markt", "name_de": "Supermarkt", "description_en": "Round the corner.", "first_day": 3},
]


def bible() -> dict[str, Any]:
    return {
        "premise_en": "He moves to Berlin and falls in love.",
        "protagonist_en": "An engineer from India.",
        "cast": CAST,
        "places": PLACES,
        "days": [
            {
                "day": n,
                "title_de": f"Tag {n}",
                "logline_en": f"Day {n} happens.",
                "place_id": "ber",
                "cast_ids": ["lena"],
            }
            for n in range(1, storyplan.DAYS + 1)
        ],
    }


def plan(day: int, **changes: Any) -> dict[str, Any]:
    base = {
        "day": day,
        "title_de": "Der Supermarkt",
        "title_en": "The supermarket",
        "place_id": "markt",
        "cast_ids": ["lena"],
        "summary_en": "He meets Lena at the checkout.",
        "main_mission_en": "Ask Lena where the bread is.",
        "side_missions": [{"title_en": "Pay", "task_en": "Pay at the checkout."}],
        "npc_id": "lena",
        "npc_brief_en": "Lena is in a hurry but curious.",
        "opening": [
            {
                "speaker": "lena",
                "de": "Hallo! Brauchen Sie Hilfe?",
                "en": "Hello! Do you need help?",
            },
            {"speaker": "learner", "de": "Ja, bitte.", "en": "Yes, please."},
            {"speaker": "lena", "de": "Suchen Sie Brot?", "en": "Are you looking for bread?"},
        ],
        "cliffhanger_en": "She leaves her phone behind.",
        "target_words": ["das Brot"],
        "grammar_focus": "Präsens",
        "goethe_topic": "Einkaufen",
        "_targets": [{"item_id": 1, "lemma": "das Brot", "gloss": "bread"}],
    }
    return {**base, **changes}


def write_bible() -> None:
    store.put(
        "story", [store.Record("bible", "premise", {"kind": "bible", "json": json.dumps(bible())})]
    )


def write_day(day: int, score: float = 0.5, **changes: Any) -> None:
    store.put(
        "story",
        [
            store.Record(
                f"day:{day}",
                f"Day {day}",
                {
                    "kind": "day",
                    "day": day,
                    "score": score,
                    "version": 1,
                    "json": json.dumps(plan(day, **changes)),
                },
            )
        ],
    )
