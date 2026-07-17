"""TTS runtime configuration optimized for NVIDIA T4 GPUs (Lightning Studio).

Auto-detects CUDA/T4 at runtime and selects device, dtype, and batch size
accordingly. Falls back to CPU when no GPU is attached (e.g. studio idle).
"""
from __future__ import annotations

import torch


def detect_device() -> dict:
    """Inspect the environment and return a TTS-friendly runtime config."""
    info: dict = {
        "cuda_available": False,
        "gpu_name": None,
        "gpu_memory_gb": None,
        "device": "cpu",
        "dtype": torch.float32,
        "batch_size": 1,
        "num_workers": 2,
        "use_fp16": False,
    }

    if torch.cuda.is_available():
        idx = torch.cuda.current_device()
        props = torch.cuda.get_device_properties(idx)
        name = props.name
        mem_gb = props.total_memory / (1024 ** 3)

        info["cuda_available"] = True
        info["gpu_name"] = name
        info["gpu_memory_gb"] = round(mem_gb, 1)
        info["device"] = f"cuda:{idx}"

        # T4 class GPUs (15GB) run comfortably with fp16 and larger batches.
        is_t4_class = "T4" in name or mem_gb <= 16
        if is_t4_class:
            info["dtype"] = torch.float16
            info["use_fp16"] = True
            info["batch_size"] = 8
            info["num_workers"] = 4
        else:
            info["dtype"] = torch.float32
            info["batch_size"] = 4
    else:
        # CPU fallback: conservative settings.
        info["device"] = "cpu"
        info["dtype"] = torch.float32
        info["batch_size"] = 1
        info["num_workers"] = 0

    return info


def get_tts_config() -> dict:
    """Return a ready-to-use TTS configuration dict."""
    cfg = detect_device()
    cfg.update(
        {
            "sample_rate": 22050,
            "chunk_size": 256,
            "use_gpu": cfg["cuda_available"],
        }
    )
    return cfg


if __name__ == "__main__":
    cfg = get_tts_config()
    print("TTS runtime configuration:")
    for key, value in cfg.items():
        print(f"  {key}: {value}")
