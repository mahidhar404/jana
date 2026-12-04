"""Turn Ollama's copy of gemma4:12b-mlx into a directory mlx-lm can load and train.

Ollama stores the model as one safetensors file per tensor, already quantized
to NVFP4 (4-bit floats, one 8-bit scale per 16 weights, one global scale per
matrix), plus the config and tokenizer as JSON blobs. Nothing is downloaded.

The installed MLX (0.32.5) cannot hold the per-matrix global scale in a quantized
layer, so each matrix is dequantized (fp4 x fp8 group scale x global scale; the
product was checked to give weight std 0.010 to 0.017, as a trained model should)
and requantized to MLX's standard affine 4-bit with groups of 32, the format
mlx-lm's LoRA training is built and tested on. Requantizing adds a small rounding
error on top of the first quantization; the evals measure whether it matters.

The speculative-decoding draft model Ollama ships alongside (`draft.*`) is left
out; mlx-lm's Gemma 4 loader drops the vision and audio towers itself.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import mlx.core as mx

OLLAMA_MODELS = Path(os.environ.get("OLLAMA_MODELS", Path.home() / ".ollama" / "models"))
MANIFEST = OLLAMA_MODELS / "manifests" / "registry.ollama.ai" / "library" / "gemma4" / "12b-mlx"
ROOT = Path(__file__).resolve().parent.parent
BASE_DIR = ROOT / "data" / "models" / "gemma4-12b-base"

SOURCE = {"group_size": 16, "bits": 4, "mode": "nvfp4"}
QUANTIZATION = {"group_size": 32, "bits": 4, "mode": "affine"}
SHARD_BYTES = 2_000_000_000
COPY_JSON = {"generation_config.json", "tokenizer.json"}

# Ollama renders Gemma 4's prompt format in Go and ships no Jinja template, so the
# training and serving side need one. Turns are `<|turn>ROLE ... <turn|>`, with the
# assistant's role called `model`.
CHAT_TEMPLATE = (
    "{{ bos_token }}{% for m in messages %}"
    "{% set role = 'model' if m['role'] == 'assistant' else m['role'] %}"
    "<|turn>{{ role }}\n{{ m['content'] | trim }}<turn|>\n"
    "{% endfor %}{% if add_generation_prompt %}<|turn>model\n{% endif %}"
)


def _blob(digest: str) -> Path:
    return OLLAMA_MODELS / "blobs" / digest.replace(":", "-")


def convert(tensors: dict[str, mx.array]) -> dict[str, mx.array]:
    """One Ollama tensor file to mlx-lm's names, requantizing NVFP4 to affine."""
    out: dict[str, mx.array] = {}
    for key, value in tensors.items():
        if key.endswith((".weight.scale", ".weight.global_scale")):
            continue
        base = key.removesuffix(".weight")
        if key.endswith(".weight") and f"{key}.scale" in tensors:
            weight = mx.dequantize(value, tensors[f"{key}.scale"], **SOURCE)
            weight = (weight * tensors[f"{key}.global_scale"]).astype(mx.bfloat16)
            q, scales, biases = mx.quantize(
                weight, group_size=QUANTIZATION["group_size"], bits=QUANTIZATION["bits"]
            )
            out[key], out[f"{base}.scales"], out[f"{base}.biases"] = q, scales, biases
        else:
            out[key] = value
    mx.eval(out)
    return out


def _write_json(name: str, path: Path, out: Path) -> None:
    """The config and tokenizer files, adjusted where mlx-lm needs it."""
    if name == "config.json":
        config = json.loads(path.read_text())
        config.pop("quantization_config", None)
        config["quantization"] = QUANTIZATION
        (out / name).write_text(json.dumps(config, indent=2))
    elif name == "tokenizer_config.json":
        tokenizer = json.loads(path.read_text())
        tokenizer["chat_template"] = CHAT_TEMPLATE
        (out / name).write_text(json.dumps(tokenizer, indent=2, ensure_ascii=False))
    elif name in COPY_JSON:
        shutil.copyfile(path, out / name)


def build(manifest: Path = MANIFEST, out: Path = BASE_DIR) -> Path:
    """Write the converted model to `out` and return it. Idempotent."""
    layers = json.loads(manifest.read_text())["layers"]
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    shard: dict[str, mx.array] = {}
    size = shards = 0

    def flush() -> None:
        nonlocal shard, size, shards
        if shard:
            mx.save_safetensors(str(out / f"model-{shards:05d}.safetensors"), shard)
            shards += 1
            shard, size = {}, 0

    for layer in layers:
        name = layer.get("name", "")
        kind = layer["mediaType"].rsplit(".", 1)[-1]
        path = _blob(layer["digest"])
        if kind == "tensor" and not name.startswith("draft."):
            tensors = mx.load(str(path), format="safetensors")
            if not isinstance(tensors, dict):
                raise TypeError(f"{name}: expected a safetensors file of named tensors")
            shard.update(convert(tensors))
            size += layer["size"]
            if size >= SHARD_BYTES:
                flush()
        elif kind == "json":
            _write_json(name, path, out)
    flush()
    if shards == 0:
        raise RuntimeError(f"no tensors found in {manifest}")
    return out


if __name__ == "__main__":
    print(build())
