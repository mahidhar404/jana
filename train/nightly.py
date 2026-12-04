"""The nightly retraining: today's data, a new adapter, the gate, Gemma back up.

    uv run python -m train.nightly

1. `train.dataset` builds `data/train/v<date>/` from everything in Chroma, so the
   day's progress is in it; DeepSeek is asked only about records it has not seen.
2. `train.run` trains a fresh adapter on it, from the base model (not from yesterday's
   adapter, so a bad day cannot compound).
3. `train.gate` scores base and adapter and moves `current` only if the adapter is no
   worse.
4. Gemma is started again on whatever `current` now is (`npm run gemma`).

Scheduling it (launchd, once a night) is a standing change to this Mac, so it is set up
only when Mahi says so.
"""

from __future__ import annotations

import subprocess
import sys
from datetime import UTC, datetime

from agent import models
from train import dataset, gate, run
from train.base_model import BASE_DIR


def main() -> None:
    models.load_dotenv()
    version = datetime.now(UTC).strftime("v%Y%m%d")
    manifest = dataset.build(version)
    print(f"dataset {version}: {manifest['train']} train, {manifest['valid']} valid")
    run.train(version, iters=None, epochs=1.0)
    base = gate.score("base", None, k=3)
    tuned = gate.score(version, run.ADAPTERS / version, k=3)
    kept = run.promote(version, {"base": base, "adapter": tuned}, gate.decide(base, tuned))
    print(f"adapter {version} {'promoted' if kept else 'not promoted'}")
    args = [sys.executable, "-m", "mlx_lm", "server", "--model", str(BASE_DIR)]
    args += ["--host", "127.0.0.1", "--port", str(gate.PORT)]
    if run.CURRENT.exists():
        args += ["--adapter-path", str(run.CURRENT)]
    subprocess.Popen(args, start_new_session=True)  # noqa: S603 - fixed arguments


if __name__ == "__main__":
    main()
