"""Explicit PyTorch accelerator selection with AMD ROCm-only GPU support."""
from __future__ import annotations

from typing import Any


def select_torch_device(torch: Any):
    """Select an available AMD ROCm accelerator, otherwise CPU.

    ROCm builds use PyTorch historical torch.cuda API and the cuda device
    string. torch.version.hip distinguishes AMD ROCm from NVIDIA CUDA.
    """
    hip_version = getattr(getattr(torch, "version", None), "hip", None)
    accelerator = getattr(torch, "cuda", None)
    if hip_version and accelerator is not None and accelerator.is_available():
        return torch.device("cuda")

    return torch.device("cpu")


def is_rocm_runtime(torch: Any) -> bool:
    """Return true only when a ROCm-enabled PyTorch runtime is available."""
    hip_version = getattr(getattr(torch, "version", None), "hip", None)
    accelerator = getattr(torch, "cuda", None)
    return bool(hip_version and accelerator is not None and accelerator.is_available())
