"""Converting Ollama's NVFP4 tensors keeps the weights, in mlx-lm's affine format."""

from __future__ import annotations

import mlx.core as mx

from train import base_model


def test_nvfp4_with_a_global_scale_converts_to_affine_with_the_same_weights() -> None:
    mx.random.seed(0)
    weight = mx.random.normal((64, 128)) * 0.02
    global_scale = mx.array(0.001)
    packed, scales = mx.quantize(weight / global_scale, group_size=16, bits=4, mode="nvfp4")[:2]
    out = base_model.convert(
        {
            "layer.weight": packed,
            "layer.weight.scale": scales,
            "layer.weight.global_scale": global_scale,
            "norm.weight": mx.ones((128,)),
        }
    )
    assert set(out) == {"layer.weight", "layer.scales", "layer.biases", "norm.weight"}
    restored = mx.dequantize(
        out["layer.weight"], out["layer.scales"], out["layer.biases"], group_size=32, bits=4
    )
    error = mx.mean(mx.abs(restored - weight))
    assert mx.all(error < 0.004).item()  # two 4-bit roundings of weights with std 0.02
