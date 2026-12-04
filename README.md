# Jana

A German instructor for the Goethe-Zertifikat B1, built to make what is learned stick,
with its AI measured: every model task has a schema, an eval suite and a baseline.

A daily story episode carries the vocabulary. FSRS schedules the drills, grammar and
exam practice around it. Every sentence a model writes is checked against the syllabus
before the learner sees it.

## Run it

Needs [uv](https://docs.astral.sh/uv/), Node 22 and [Ollama](https://ollama.com) with
`gemma4:12b-mlx` and `nomic-embed-text` pulled.

```bash
uv sync && npm install
cp .env.example .env      # optional: a remote model key, for authored German
npm run dev               # http://127.0.0.1:8420
npm run check             # lint, types, tests with coverage, web build
uv run -m evals run --model gemma --k 5      # or --model deepseek
```

## Read next

- [`intent/intent.md`](intent/intent.md): what Jana is for, and how choices are made
- [`docs/STRUCTURE.md`](docs/STRUCTURE.md): where the code and the data live
- [`docs/README.md`](docs/README.md): the index of the docs
- [`docs/SPEC.md`](docs/SPEC.md): what it does
- [`docs/STATUS.md`](docs/STATUS.md): what is built, the eval baseline, rebuilding the data
- [`docs/TECH_STACK.md`](docs/TECH_STACK.md) and [`docs/DECISIONS.md`](docs/DECISIONS.md): how and why
- [`data/README.md`](data/README.md): what under `data/` stays on this machine
- [`AGENTS.md`](AGENTS.md): for anyone, human or agent, working on the code

## License

[MIT](LICENSE), for the code in this repository. It does not cover what the ingest
pipeline reads: the Goethe-Institut Wortliste and Modellsätze, and the course video the
audio clips are cut from, remain under their own terms. None of that is distributed
here. Git tracks `data/README.md` and `data/raw/.gitkeep` and nothing else
under `data/`. Learner history, Chroma, model weights, clips, and the corpus
stay on the machine that built them.
