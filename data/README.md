# data/

Learner history, the corpus, model weights, and clip audio. Almost nothing
here is committed. The git rules are in `.gitignore` (`data/*`, with two
exceptions) and in `.claude/hooks/guard-bash.sh`. `backend/tests/test_layout.py`
fails if a private path becomes trackable.

Tracked:

| Path | Why it is in git |
|---|---|
| `data/README.md` | this map |
| `data/raw/.gitkeep` | keeps the corpus directory in a fresh clone |

Everything else under `data/` stays on the machine that built it. Do not
delete `chroma/` or `archive/`. They are the learner's history. They are not
rebuilt from the git checkout.

## Directories

| Path | What it is | Written by |
|---|---|---|
| `chroma/` | The store. Chroma's own files, including `chroma.sqlite3`. Content collections (`words`, `lexicon`, `clips`, `grammar`, `exercises`, `story`) may be replaced. History collections (`events`, `memory`, `story_runs`, `model_calls`) are append-only in `backend/store.py`. | `backend/store.py`. Override the directory with `JANA_CHROMA_PATH`. |
| `archive/` | The SQLite database from before the 4 December 2026 move to Chroma: `jana-before-reset-2026-12-04.db`. | `backend/migrate_chroma.py` read it. Nothing writes it now. |
| `models/` | Local Gemma. `gemma4-12b-base/` is the converted base. `adapters/<version>/` is a LoRA run. `adapters/current` is the promoted adapter, when one exists. `adapters/promotions.jsonl` is the keep-or-drop log. | `train/base_model.py`, `train/run.py`. Do not start a training run unless Mahi asks. |
| `train/` | Instruction data built from Chroma. `v<date>/` is one dataset. `teacher/` caches DeepSeek's answers. Derived from the corpus and from learner history. | `train/dataset.py` |
| `raw/` | Purchased and downloaded source material: Goethe PDFs and `raw/audio/` for exam listening. Not redistributable. The 110 GB course library is not this folder; it is `JANA_CORPUS` (`backend/config.py`, default `~/Desktop/German`). | the person rebuilding the corpus |
| `clips/` | Whisper-aligned mp3s cut from that material. | `uv run python -m backend.ingest.clips` |
| `work/` | Scratch audio while clips are cut. | `backend/audio.py` |

`story_build*.log` is workshop output at the `data/` root. `jana.db` at the
`data/` root is a leftover name. The live read model is a temporary SQLite
file (`backend/db.py`), overridden by `JANA_DB` in tests. It is deleted when
the process exits.

## Rebuild, without touching history

A fresh clone has no `chroma/`. Ingest publishes content into a new workspace
(`uv run python -m backend.ingest`). That does not restore `events`. Copy
`chroma/` and `archive/` from the machine that has them, or accept an empty
learner log. `context/story.md` is the exported story text; the judged days
and the event log are in `chroma/`.
