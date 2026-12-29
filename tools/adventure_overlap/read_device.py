"""Read local capacity for the known device backend, without allocating test memory."""

from pathlib import Path
import json, sys, ctypes as C
from dataclasses import asdict

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from node_memory import Budget, MiB, load, snapshot
from device_room import permitted, local
from devices import device_selection, guarded, limit, phys
from local_dice.opencl import Runtime, check


def probe(out):
    cpus = phys.physical_cpus()
    limit(cpus)
    node = Budget(load(), recover=128 * MiB)
    initial = snapshot()
    if initial is None or not node.claim("runtime", 1024 * MiB, 1):
        raise ValueError("no driver headroom")
    with guarded(cpus) as (backend, monitor):
        h = Runtime()
        choices = h.devices()
        devices = [d for _, d in choices]
        k = device_selection(devices, backend)
        if k is None:
            raise ValueError("ambiguous device")
        device = local(backend)
        flag = C.c_uint()
        check(
            h.clGetDeviceInfo(
                choices[k][0], 0x1035, C.sizeof(flag), C.byref(flag), None
            ),
            "topology",
        )
        limit_bytes = C.c_uint64()
        check(
            h.clGetDeviceInfo(
                choices[k][0], 0x101F, C.sizeof(limit_bytes), C.byref(limit_bytes), None
            ),
            "memory",
        )
        monitor()
        state = node.poll(128 * MiB, len(cpus))
        result = dict(
            cores=len(cpus),
            platform=sys.platform,
            devices=[devices[k]],
            unified=bool(flag.value),
            globalSize=limit_bytes.value,
            device=asdict(device) if device else None,
            settings=asdict(node.limits),
            host=asdict(state),
            slots=[
                d
                for d in (1, 2, 3)
                if permitted(
                    device, unified=bool(flag.value), remaining=state.allowance, slots=d
                )
            ],
        )
    with out.open("x", encoding="ascii") as f:
        json.dump(result, f, sort_keys=True)


if __name__ == "__main__":
    if sys.argv[2:] != ["--run"]:
        raise SystemExit("explicit local check required")
    probe(Path(sys.argv[1]).resolve())
