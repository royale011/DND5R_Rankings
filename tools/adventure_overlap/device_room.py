"""Bounded buffer choices and byte attribution. Never infer free VRAM from total memory."""

from __future__ import annotations
import os, sys, shutil, subprocess
from pathlib import Path
from dataclasses import dataclass

if __package__:
    from strength.residency import buffers
    from strength.node_memory import MiB
else:
    from residency import buffers
    from node_memory import MiB


@dataclass(frozen=True)
class Device:
    kind: str
    total: int
    free: int

    def __post_init__(self):
        if (
            self.kind not in ("integrated", "discrete")
            or not 0 <= self.free <= self.total
        ):
            raise ValueError("unverified device")


def local(backend):
    """Only use a monitored, unambiguous source with known allocation semantics."""
    try:
        if backend == "amd" and sys.platform == "linux":
            [p] = list(Path("/sys/class/drm").glob("card*/device/mem_info_gtt_total"))
            # This target must be confirmed as unified by the caller.
            total = int(p.read_text())
            used = int(p.with_name("mem_info_gtt_used").read_text())
            return Device("integrated", total, total - used)
        if backend == "nvidia" and os.name == "nt":
            command = shutil.which("nvidia-smi") or str(
                Path(os.environ["SystemRoot"]) / "System32/nvidia-smi.exe"
            )
            rows = (
                subprocess.check_output(
                    [
                        command,
                        "--query-gpu=memory.total,memory.free",
                        "--format=csv,noheader,nounits",
                    ],
                    text=True,
                    timeout=6,
                )
                .strip()
                .splitlines()
            )
            [line] = rows
            a, b = map(int, line.split(","))
            return Device("discrete", a * MiB, b * MiB)
    except (ValueError, OSError, subprocess.SubprocessError):
        return None
    return None


def permitted(
    device, *, unified, remaining, slots, held=0, frame=2569968, reserve=2048 * MiB
):
    """Frame excludes context/program cost. Reserve the host session separately first."""
    if (
        not device
        or type(unified) is not bool
        or slots not in (1, 2, 3)
        or (device.kind == "integrated") != unified
    ):
        return False
    delta = max(0, slots * frame - held)
    if delta > device.free:
        return False
    return buffers(
        remaining, device.free, reserve, slots * frame, held, unified=unified
    ).eligible
