"""The sixty-day story as the app reads it: the spine, and the plan in Chroma.

Two layers, and the line between them is deliberate.

**The spine is written by hand, here.** Six acts, and for each of the sixty days a
Goethe B1 topic and one beat (day 1 he lands, day 60 the wedding). It is what keeps
the curriculum under human control: every exam topic is covered, the relationship
moves at a believable pace, and no model decides what the learner studies. Mahi
reviews it like any other judgement file.

**The story is written by DeepSeek** (`backend/storyline.py`) inside that spine:
the cast, the places, each day's scene, missions and cliffhanger. It lives in
Chroma's `story` collection, one record per day holding the best version so far,
and every draft and verdict in `story_runs`.

This module only reads. When a day has not been written yet, `scene` falls back to
the spine, so the app works before the first story run, and in tests.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from backend import store

DAYS = 60
CHECKPOINT_EVERY = 5
CITY = "Berlin"

ACTS: list[dict[str, Any]] = [
    {"id": 1, "name": "Arrival", "name_de": "Ankunft", "from_day": 1, "to_day": 10},
    {"id": 2, "name": "First dates", "name_de": "Erste Dates", "from_day": 11, "to_day": 20},
    {"id": 3, "name": "Together", "name_de": "Zusammen", "from_day": 21, "to_day": 30},
    {"id": 4, "name": "Family", "name_de": "Familie", "from_day": 31, "to_day": 40},
    {"id": 5, "name": "Decisions", "name_de": "Entscheidungen", "from_day": 41, "to_day": 50},
    {"id": 6, "name": "The wedding", "name_de": "Hochzeit", "from_day": 51, "to_day": 60},
]

# (Goethe B1 topic, the beat). Draft by Claude, 4 December 2026: for Mahi's review.
SPINE: list[tuple[str, str]] = [
    ("Reisen", "he lands at BER, gets through passport control and onto the train"),
    ("Wohnen", "he finds his furnished room and meets the landlord and a flatmate"),
    ("Einkaufen", "chaos at the supermarket checkout; he meets her for the first time"),
    ("Ämter und Behörden", "the Anmeldung at the Bürgeramt, where he needs help"),
    ("Kennenlernen", "he runs into her again by chance and they talk"),
    ("Arbeit und Beruf", "his first day at the new job"),
    ("Essen und Trinken", "lunch with colleagues; he learns something about her"),
    ("Bank und Geld", "opening a bank account, and a problem with it"),
    ("Freizeit und Hobbys", "a weekend invitation from a colleague; she is there"),
    ("Kommunikation", "he asks for her number"),
    ("Kommunikation", "messages back and forth; he asks her out"),
    ("Essen und Trinken", "the first date, at a café"),
    ("Kultur", "a museum or a concert together"),
    ("Wetter und Natur", "a long walk in the park that ends in rain"),
    ("Gesundheit", "he falls ill; the pharmacy and the doctor, and she checks on him"),
    ("Sport", "her hobby: he tries it and is bad at it"),
    ("Verkehr", "a cancelled train makes him late; he must apologise"),
    ("Feste und Feiern", "a party with her friends, who test him"),
    ("Gefühle", "the first kiss"),
    ("Beziehungen", "they decide they are together"),
    ("Wohnen", "trouble with the landlord; she helps him fight it"),
    ("Arbeit und Beruf", "a deadline at work collides with a plan with her"),
    ("Einkaufen", "the market and cooking for her"),
    ("Medien", "a message misread, and a misunderstanding grows"),
    ("Konflikte", "their first real argument"),
    ("Gefühle", "making up: he apologises properly, in German"),
    ("Reisen", "a weekend trip together"),
    ("Kultur", "a German tradition with her friends"),
    ("Freundschaft", "his friend and her friend clash; a rival appears"),
    ("Zukunft", "they talk about the future"),
    ("Familie", "she invites him to meet her parents"),
    ("Essen und Trinken", "Sunday dinner with her family"),
    ("Kultur", "cultural differences; her father is sceptical"),
    ("Familie", "a video call with his family in India; she joins"),
    ("Arbeit und Beruf", "a job offer in another city, and a problem with his visa"),
    ("Ämter und Behörden", "the Ausländerbehörde and his residence permit"),
    ("Gefühle", "doubt and distance between them"),
    ("Freizeit und Hobbys", "her sibling helps them find each other again"),
    ("Feste und Feiern", "a family birthday"),
    ("Beziehungen", "her father accepts him"),
    ("Wohnen", "flat hunting together"),
    ("Wohnen", "the rental contract and the move"),
    ("Bank und Geld", "a shared budget and an honest talk about money"),
    ("Arbeit und Beruf", "a career decision that affects them both"),
    ("Gesundheit", "an accident and a scare at the hospital"),
    ("Konflikte", "the crisis: the rival, the job and the doubt come to a head"),
    ("Gefühle", "the crisis resolved"),
    ("Einkaufen", "buying a ring in secret"),
    ("Freizeit und Hobbys", "planning the proposal with friends"),
    ("Feste und Feiern", "the proposal"),
    ("Familie", "telling both families"),
    ("Ämter und Behörden", "the Standesamt: which papers a marriage needs"),
    (
        "Ämter und Behörden",
        "documents from India, translations and the certificate of no impediment",
    ),
    ("Kommunikation", "calls and emails with the embassy"),
    ("Planung", "the venue, the guests and the budget"),
    ("Einkaufen", "the suit, the dress and the rings"),
    ("Familie", "his family arrives in Germany"),
    ("Feste und Feiern", "the Polterabend"),
    ("Gefühle", "the night before; he writes his vows in German"),
    ("Feste und Feiern", "the wedding at the Standesamt, and the party"),
]


@dataclass(frozen=True)
class Scene:
    """What a day needs to be played, from the plan or, failing that, the spine."""

    day: int
    title: str
    setting: str
    npc: str
    theme: str
    planned: bool
    plan: dict[str, Any] | None = None


def act_for(day: int) -> dict[str, Any]:
    for act in ACTS:
        if act["from_day"] <= day <= act["to_day"]:
            return act
    raise ValueError(f"day {day} is not in any act")


def spine_text() -> str:
    lines = []
    for act in ACTS:
        lines.append(f"Act {act['id']}, {act['name']} (days {act['from_day']}-{act['to_day']}):")
        for day in range(act["from_day"], act["to_day"] + 1):
            topic, beat = SPINE[day - 1]
            lines.append(f"  day {day} [{topic}]: {beat}")
    return "\n".join(lines)


def _decoded(record: dict[str, Any]) -> dict[str, Any]:
    return json.loads(str(record["metadata"]["json"]))


def bible() -> dict[str, Any] | None:
    if not store.exists():
        return None
    got = store.get("story", ids=["bible"])
    return _decoded(got[0]) if got else None


def day_plan(day: int) -> dict[str, Any] | None:
    """The best version of a day so far, with its scores, or None."""
    if not store.exists():
        return None
    got = store.get("story", ids=[f"day:{day}"])
    if not got:
        return None
    meta = got[0]["metadata"]
    return {**_decoded(got[0]), "_score": meta.get("score"), "_version": meta.get("version")}


def all_days() -> dict[int, dict[str, Any]]:
    if not store.exists():
        return {}
    return {
        int(r["metadata"]["day"]): {
            **_decoded(r),
            "_score": r["metadata"].get("score"),
            "_version": r["metadata"].get("version"),
        }
        for r in store.get("story", where={"kind": "day"})
    }


def cast() -> dict[str, dict[str, Any]]:
    book = bible()
    return {c["id"]: c for c in book["cast"]} if book else {}


def places() -> dict[str, dict[str, Any]]:
    book = bible()
    return {p["id"]: p for p in book["places"]} if book else {}


def first_days() -> dict[str, int]:
    """The day each person and place first appears, by the written days.

    The bible's `first_day` is DeepSeek's intention; the days it then wrote are
    what the learner meets, and they win: the bible put Frau Schulz on day 2,
    and day 1's opening is her line. A written scene that comes later wins too:
    an earlier bible day that never contains them is not a meeting. Anyone not
    yet written keeps the bible's day.
    """
    seen = {c["id"]: c["first_day"] for c in cast().values()}
    seen |= {p["id"]: p["first_day"] for p in places().values()}
    # Days are walked in order, so the first hit is the earliest written appearance.
    appeared: dict[str, int] = {}
    for number, plan in sorted(all_days().items()):
        present = {*plan.get("cast_ids", []), plan.get("npc_id", ""), plan.get("place_id", "")}
        present |= {line["speaker"] for line in plan.get("opening", [])}
        for entity in present & seen.keys():
            if entity not in appeared:
                appeared[entity] = number
    for entity, day in appeared.items():
        seen[entity] = day
    return seen


def names() -> set[str]:
    """Every cast and place name, which the German check must accept as names."""
    out: set[str] = set()
    for person in cast().values():
        out.update(person["name"].split())
    for place in places().values():
        out.update(place["name_de"].split())
    return out


def scene(day: int, plans: dict[int, dict[str, Any]] | None = None) -> Scene:
    """Today's title, place, partner and topic: the plan's when written."""
    if not 1 <= day <= DAYS:
        raise ValueError(f"day {day} is outside the story")
    topic, beat = SPINE[day - 1]
    plan = (plans or {}).get(day) if plans is not None else day_plan(day)
    if plan is None:
        return Scene(day, f"Tag {day}", CITY, "jemand Neues", topic, planned=False)
    people, spots = cast(), places()
    npc = people.get(plan["npc_id"], {}).get("name", plan["npc_id"])
    place = spots.get(plan["place_id"], {}).get("name_de", CITY)
    return Scene(day, plan["title_de"], place, npc, plan["goethe_topic"] or topic, True, plan)
