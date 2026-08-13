"""Runtime accelerator selection for x86/NVIDIA systems."""
from __future__ import annotations

import os
import platform
from dataclasses import dataclass


@dataclass(frozen=True)
class AcceleratorConfig:
    device: str
    dtype: str
    x86_optimized: bool
    nvidia_optimized: bool
    notes: tuple[str, ...]


def detect_accelerator() -> AcceleratorConfig:
    notes: list[str] = []
    machine = platform.machine().lower()
    x86_optimized = machine in {"x86_64", "amd64", "i386", "i686"}
    if x86_optimized:
        notes.append("x86 CPU detected; optimized in-process BM25 scoring path enabled")

    requested = os.getenv("POWER_RAG_DEVICE", "auto").lower()
    device = "cpu"
    dtype = "float32"
    nvidia_optimized = False
    try:
        import torch
        if requested in {"cuda", "auto"} and torch.cuda.is_available():
            device = "cuda"
            dtype = "float16"
            nvidia_optimized = True
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True
            notes.append("NVIDIA CUDA detected; enabled FP16/TF32-friendly settings")
        elif requested == "cuda":
            notes.append("POWER_RAG_DEVICE=cuda requested but CUDA is unavailable; falling back to CPU")
    except ImportError:
        notes.append("torch is not installed; using CPU retrieval backend")

    return AcceleratorConfig(device, dtype, x86_optimized, nvidia_optimized, tuple(notes))
