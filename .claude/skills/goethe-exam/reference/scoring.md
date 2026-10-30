# Scoring, and estimating readiness honestly

## Points

Each module carries **100 points; 60 is a pass**. Modules pass independently.
Lesen and Hören are objectively marked. Schreiben and Sprechen are rated by examiners
against published criteria — which is why a model grade for them is an *estimate* and
must be labelled as one in the UI.

## Schreiben criteria

Examiners rate four dimensions, roughly equally weighted:

1. **Erfüllung** — were all content points covered?
2. **Kohärenz** — does it hold together; are connectors used?
3. **Wortschatz** — range and accuracy of vocabulary.
4. **Strukturen** — grammatical range and accuracy.

Note the ordering: **coverage outranks correctness.** A grader that reports only
grammar errors is measuring the least heavily weighted dimension and will mislead a
learner into polishing the wrong thing.

## Sprechen criteria

Fulfilment of the task, pronunciation and fluency, vocabulary, and structures —
plus, in Teil 1, whether the learner genuinely *interacted* rather than talked past
the partner.

## Deriving a readiness estimate

The honest construction, and the one this project should use:

1. **Objective modules (Lesen, Hören).** Take the syllabus items the module draws on,
   compute FSRS retrievability projected to the exam date, and combine with observed
   accuracy per Teil format. This is defensible because both inputs are measured.
2. **Productive modules (Schreiben, Sprechen).** Retrievability is necessary but not
   sufficient — production is harder than recognition. Use observed scores on real
   attempts, and widen the confidence interval.
3. **Calibrate against mocks.** A prediction never checked against a timed mock is a
   guess with a decimal point. Write the prediction to `mock_exam.predicted` *before*
   the mock is sat, then compare. Systematic error is the number worth reporting.

**Report a band, not a point.** "68–79, likely pass" is honest. "73.4%" is not, and the
false precision is what destroys trust the first time the learner fails at 73.4.

**Let it fall.** Skipped days must lower the projection. A number that only rises is a
streak counter with extra steps, and learners detect that quickly.
