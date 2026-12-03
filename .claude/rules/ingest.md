---
paths:
  - "backend/ingest/**"
  - "backend/audio.py"
---

# Ingesting the corpus

## Provenance is mandatory

Every row written into `sentence`, `item` or `clip` carries a `source` tracing to a
specific human-authored file. A query that returns model-authored German in these
tables is a bug — this is what makes the D4 audit possible, and what will make the
content-licensing audit possible later.

## The corpus is 110 GB and mostly not useful

Known, and already paid for in wasted effort:

- **All 718 subtitle files are unusable.** English machine-ASR run over German audio —
  *Und wo ist das Badezimmer?* transcribes as "And surely going war is this bothered
  simmer?". Never ingest them. This is why whisper exists in this project.
- **Most large PDFs are image-only** slide decks. Check `txtops` before parsing.
- **The Wortliste is two-column** and the extractor reads emission order, so sentence
  extraction interleaves the columns into garbage. It is disabled behind
  `--with-sentences` deliberately; positional extraction is the real fix.
- **"German-dense" is not "German-only."** The instructor still explains in English,
  and an English sentence quoting German passes any contains-one-German-word test.
  `audio.looks_german()` compares marker counts for this reason.

## macOS text handling

Filenames are NFD here. `Lösungen.html` written as NFC matches nothing. Normalise both
sides with the existing `fold()` before comparing, and remember `casefold()` expands
ß → ss, so an unfolded stored form never matches a folded query.

## Long jobs must resume

Transcription runs for tens of minutes and will be interrupted. Check whether a source
is already present before processing it, and clean the work directory as you go rather
than at the end. Print progress with `flush=True` — a silent hour is indistinguishable
from a hang.

## Deriving from audio

Thresholds are measured, not guessed, and the measurement goes in the comment.
`CLIP_MATCH_THRESHOLD = 0.95` exists because exact matches score 1.000 and paraphrases
top out at 0.87; the first guess of 0.72 served a learner a recording of a *different*
sentence. When a threshold is uncertain, choose the value that degrades to the boring
correct fallback.
