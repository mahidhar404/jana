"""Train a LoRA adapter on Gemma, score it, and keep it only if it is no worse.

    uv run python -m train.run v1                 # train on data/train/v1
    uv run python -m train.run v1 --iters 200     # a short run, to check it works

The base model stays frozen in 4 bits (QLoRA); only small low-rank matrices in the
top 16 layers are trained. mlx-lm saves them to `data/models/adapters/<version>/`.

After training, `train.gate` scores the adapter against the base model and promotes
it only if it is no worse. A small daily dataset can make a model worse; the gate
is where that is caught instead of in the learner's lesson.

Training needs the memory the server uses, so the server is stopped first; the
caller restarts it (`npm run gemma`).
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from train.base_model import BASE_DIR, ROOT

TRAIN_DIR = ROOT / "data" / "train"
ADAPTERS = ROOT / "data" / "models" / "adapters"
CURRENT = ADAPTERS / "current"

# Chosen for a 24 GB Mac: 4-bit 12B base (~7 GB) + activations for 1,024 tokens.
CONFIG: dict[str, Any] = {
    "fine_tune_type": "lora",
    "num_layers": 16,
    "batch_size": 2,
    "grad_accumulation_steps": 4,
    "learning_rate": 1e-5,
    "max_seq_length": 1024,
    "grad_checkpoint": True,
    "mask_prompt": True,  # learn Jana's answers, not the learner's questions
    "steps_per_report": 25,
    "steps_per_eval": 250,
    "val_batches": 25,
    "save_every": 250,
    "seed": 20261204,
    "lora_parameters": {"rank": 16, "dropout": 0.05, "scale": 20.0},
}


def iterations(train_rows: int, epochs: float) -> int:
    """mlx-lm counts iterations in batches; accumulation only spaces the updates."""
    return max(1, math.ceil(train_rows * epochs / CONFIG["batch_size"]))


def train(version: str, iters: int | None, epochs: float) -> Path:
    data = TRAIN_DIR / version
    manifest = json.loads((data / "manifest.json").read_text())
    out = ADAPTERS / version
    out.mkdir(parents=True, exist_ok=True)
    config = {
        **CONFIG,
        "model": str(BASE_DIR),
        "train": True,
        "data": str(data),
        "adapter_path": str(out),
        "iters": iters or iterations(manifest["train"], epochs),
    }
    (out / "train_config.json").write_text(json.dumps(config, indent=2))
    yaml = out / "train_config.yaml"
    yaml.write_text("\n".join(f"{k}: {json.dumps(v)}" for k, v in config.items()) + "\n")
    stop_server()
    # Fixed arguments, no shell: the only input is a path this function wrote.
    subprocess.run([sys.executable, "-m", "mlx_lm", "lora", "-c", str(yaml)], check=True)  # noqa: S603
    return out


def stop_server() -> None:
    subprocess.run(["/usr/bin/pkill", "-f", "mlx_lm.server"], check=False)  # noqa: S603


def promote(version: str, scores: dict[str, Any], keep: bool) -> bool:
    """Record the gate's decision; if kept, point `current` at the adapter."""
    record = {
        "version": version,
        "decided_at": datetime.now(UTC).isoformat(timespec="seconds"),
        **scores,
        "promoted": keep,
    }
    ADAPTERS.mkdir(parents=True, exist_ok=True)
    with (ADAPTERS / "promotions.jsonl").open("a") as fh:
        fh.write(json.dumps(record) + "\n")
    if keep:
        if CURRENT.is_symlink() or CURRENT.exists():
            CURRENT.unlink()
        CURRENT.symlink_to(ADAPTERS / version, target_is_directory=True)
    return keep


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a LoRA adapter on Gemma.")
    parser.add_argument("version")
    parser.add_argument("--iters", type=int, default=None)
    parser.add_argument("--epochs", type=float, default=1.0)
    args = parser.parse_args()
    print(f"adapter written to {train(args.version, args.iters, args.epochs)}")


if __name__ == "__main__":
    main()
