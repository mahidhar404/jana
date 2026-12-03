# Spec

## What Jana is

A German instructor for one learner preparing for the Goethe-Zertifikat B1, built so
that what is learned is still there months later. `intent/intent.md` is the north star:
make learning feel good enough to do daily, and make it stick; when the two conflict,
retention wins, deliberately.

What sets Jana apart is that its AI is measured. Every model task has a schema, an
eval suite and a baseline, and a change that makes the tutor worse is caught before it
ships. `docs/BRIEF.md` is the brief for that: the rule taxonomy, the case format, the
metrics and the build stages.

## Who it is for

Mahi: an Indian software engineer moving to Germany, around A1 today, sitting B1. The
story follows a character on the same journey, Hyderabad to Hamburg, over a 60-day arc.

## What the learner does

- **The story.** One episode a day, a scene with a character. Type English and the
  character says it in German; type German and it is corrected, with the rule named.
  The language typed is the difficulty setting. The story walks earlier episodes' words
  past again at expanding intervals, so it is review as well as narrative.
- **Vocabulary.** FSRS-scheduled flashcards and typed drills on the Goethe Wortliste,
  climbing rungs from recognition to production. A noun without an English gloss is
  drilled on its article; a word is never given a made-up translation.
- **Grammar.** A spine of grammar points with prerequisites enforced, each drilled in
  four shapes (cloze, transform, choose, order), scheduled on the same curve as words and
  linked to the learner's own course videos.
- **The exam.** All fifteen Teile of Lesen, Hören, Schreiben and Sprechen, each its own
  interaction. Hören plays real recorded German where a recording of the exact sentence
  exists, and synthesis only where none does.
- **The tutor.** Conversation scheduled like a drill: it is handed today's due words, and
  each one the learner produces is logged as a review.
- **Progress.** Recall forecast for exam day, per item, from the learner model. A number
  that can go down.

## What the model may and may not do

Code does everything code can: scheduling, grading against a key, the syllabus check,
the recall forecast. A model does what needs language: writing dialogue and exercises,
finding and explaining errors in free text, grading Schreiben and Sprechen.

- Every model output has a schema, and a reply that fails it is a recorded failure.
- No German reaches the learner without passing the syllabus check.
- A failure is shown as a failure. A correction that could not be checked never says
  the sentence was right; a grade that could not be produced is never a score.
- The answer to a typed question never reaches the browser.

## The evals

- The correction task has a case suite, a scorer, k runs per case, a report with
  pass rate, pass^k, detection precision and recall, false alarms, correction and rule
  accuracy, latency and tokens, broken down by rule.
- A baseline per model is committed.
- The gate fails a change whose verified-case scores drop more than the tolerance
  below the baseline.

The taxonomy, the cases and the scorer are Mahi's.

## Not in scope

Accounts, multi-user, payments, mobile apps, streaks, points, leaderboards, and any
CEFR level above B1.
