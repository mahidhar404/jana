# Jana: the interview guide

A study document for Mahi: the codebase at implementation depth, the plan, the honest
shortcomings, and the questions an interviewer for an AI engineering or AI architect role
is likely to ask about it. Written on 4 December 2026 from the code on `main` at `4f8bb39`
plus the uncommitted planning documents.

Everything here was checked against the code, not the docs. Where the docs and the
code disagree, this guide says so. Where a number is quoted, the file it comes from is
named, so it can be re-checked before an interview.

## How to use it

1. Read chapters 1 and 2 first. They are the story you tell in the first five minutes.
2. Read chapters 3 to 9 with the code open beside them. Each section names the file and
   function; open it and read it. An interviewer who asks "how does that work?" wants the
   function, not the slogan.
3. Read chapter 11, the shortcomings, twice. Interviewers trust a candidate who names the
   weak points of their own system before being asked. Every shortcoming has a "what I
   would say" line.
4. Practise chapter 12 out loud. Each question has three answers: Level 1 (one sentence),
   Level 2 (a paragraph, the default), Level 3 (the deep version, for a follow-up).
5. Chapter 13 is a glossary and a page of numbers to memorise.

## Contents

| Ch. | File | What it covers |
|---|---|---|
| 1 | `01_product_and_intent.md` | What Jana is, who it is for, the intent, the pitch |
| 2 | `02_architecture.md` | The shape: packages, the three kinds of write, a request end to end |
| 3 | `03_learner_model.md` | The event log, the projection, FSRS, the scheduler, the session engine, the grader |
| 4 | `04_german_safety.md` | `lexicon.check`, `ask_german`, structural keys: how generated German is kept safe |
| 5 | `05_agent_layer.md` | Providers, the fallback chain, schemas, instructions as files, the stub |
| 6 | `06_content_story_memory.md` | Generation, the exercise bank, the story, the tutor, embeddings, real audio |
| 7 | `07_evals.md` | The eval harness, the scoring, the gate, the baseline and what its numbers mean |
| 8 | `08_web_checks_process.md` | The React app, the checks, the hooks, the process |
| 9 | `09_course_review.md` | What the four course repos taught, file by file, and what was rejected |
| 10 | `10_the_plan.md` | The 14 phases, why in that order, and what "done" means for each |
| 11 | `11_shortcomings.md` | Every known weakness, ranked, with the fix and what to say |
| 12 | `12_interview_questions.md` | The nine questions and forty more, with three levels of answer |
| 13 | `13_numbers_and_glossary.md` | The numbers to know and the terms to define |

## The 30-second version

> Jana is a German tutor for one learner preparing for the Goethe B1 exam. The
> interesting part is the split of responsibility: code decides everything that has a
> right answer (what to study, when to review it, whether an answer is correct, whether
> generated German is inside the learner's vocabulary), and language models only write
> words. The learner's history is an append-only event log, and all scheduling state is
> a projection that can be thrown away and rebuilt. Every piece of generated German
> passes a deterministic vocabulary check before the learner sees it, and the one model
> task with a measurable right answer, grammar correction, has an eval harness with a
> regression gate.

## The two-minute version

Add three things to the thirty seconds:

1. **Why the event log.** The scheduler was going to be wrong at first. With an
   append-only log, replacing it costs nothing: replay the log through the new
   algorithm. That happened once already: the first scheduler was a placeholder Leitner
   ladder, and FSRS replaced it without migrating a single row, because the log recorded
   an FSRS-shaped grade from the first session.
2. **Why the vocabulary check.** A beginner cannot audit the German they are shown. A
   subtly wrong sentence taught confidently is negative retention. So German from a model
   is validated in code, retried with the failing words named, and dropped if it still
   fails. The check rejects good German sometimes; that is the safe direction.
3. **What is not done, honestly.** The eval set is ten cases drafted by me (Claude) and
   not yet verified by Mahi, so the baseline of 45 of 50 is really 9 of 10 cases with a
   95% interval of 60 to 98 percent. There is no telemetry on model calls yet. The next
   phases fix those first.

## The five-minute version

The two minutes, then walk the architecture diagram in chapter 2 and finish with the plan
in chapter 10: "stop losing work, record every call, make the evals trustworthy, then
pre-plan the sixty days, then add surfaces (CLI and MCP), and only then optimise
retrieval and latency, because only then can the optimisation be measured."

## Who wrote what

Be precise about this in an interview; it is easy to check and costly to get wrong.

- **Mahi** wrote the brief, the intent, the product direction and the decisions, and
  owns the eval cases, the scoring and the rule taxonomy.
- **Claude (this assistant)** wrote most of the code under Mahi's direction and review,
  drafted the ten eval cases and the scorer (marked as drafts), and wrote the plan and
  this guide.
- The engineering method comes from Ed Donner's courses (`production/`, `agents/`,
  `llm_engineering/`, `undercover/`), which sit beside the repo and were reviewed file by
  file on 4 December (chapter 9).

The honest framing for an interview: "I directed an AI pair-programmer, made the
architectural decisions, reviewed every change, and I can defend each line. Here is how
it works." Then prove it by walking the code.

## A note on the German in this guide

Grammar examples here are drafted by Claude. Confidence is high for the article and
preposition examples (der/die/das, `zu` + dative), and they match the eval cases. Check
anything you plan to quote in an interview against the course book.
