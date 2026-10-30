# What the 110 GB actually contains

19 courses, 1,641 videos (~202 h of video, of which roughly 25–40 h is dense German
speech — the rest is English instruction), 386 PDFs, 712 HTML files, 718 subtitle files.

## Unusable

- **All 718 subtitle files.** English machine-ASR run over German audio.
  *Und wo ist das Badezimmer?* becomes "And surely going war is this bothered simmer?"
  This finding deleted a planned subsystem and is the reason whisper exists here.
- **Most large PDFs** are image-only slide decks. Check `txtops` before parsing; OCR is
  a real reserve if the sentence bank ever runs thin, but measure the shortfall first.

## The good material

- **`German Course 1 — The Easy Way to Learn German`**: 31 `Lesson-NN-Translation-and-
  Grammar.pdf`, 29 of which parse cleanly. ~0.49 M chars, human-authored, A1-progressive,
  sentence-aligned German↔English with gender and plural annotated inline. This is the
  sentence and gender source. The 2 known-bad files are expected failures — assert on the
  count so a parser regression is visible.
- **~55 `Hausaufgaben-NN.pdf`** text-based German exercise sheets.
- **Two Goethe vocabulary HTML files** with answer keys (A1 + A2).
- **Eight German-dense courses** — listed in `audio.GERMAN_DENSE` — that produced the
  aligned clip library. "Dense" is not "pure": the instructor still explains in English.

## Licensing

This corpus is purchased course material. It was fine for a single-user tool and is
**not redistributable**. Nothing derived from it — including the cut clips — can ship in
a public product. `source` provenance on every ingested row is what will make that audit
possible rather than guesswork.
