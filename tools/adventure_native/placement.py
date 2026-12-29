"""Physical access only. Unknown L3 topology disables placement claims."""

from __future__ import annotations
import ctypes, json, hashlib, os, platform, shutil, sys
from pathlib import Path
from statistics import median
from dataclasses import dataclass

try:
    from strength import physical_workers as phys
except ModuleNotFoundError:
    import physical_workers as phys


def check(test, why):
    if not test:
        raise ValueError(why)


def caches(cpus):
    if os.name != "nt":
        root = Path("/sys/devices/system/cpu")
        groups = {}
        for i in cpus:
            entries = [
                path
                for path in (root / f"cpu{i}/cache").glob("index*")
                if int((path / "level").read_text()) == 3
            ]
            check(len(entries) == 1, "missing or ambiguous L3")
            folder = entries[0]
            key = (folder / "shared_cpu_list").read_text().strip()
            size = int((folder / "size").read_text().strip().removesuffix("K")) * 1024
            groups.setdefault(key, [size, []])[1].append(i)
        return list(groups.values())
    import ctypes
    from ctypes import wintypes as W

    api = ctypes.WinDLL("kernel32", use_last_error=True)
    query = phys._win(
        api,
        "GetLogicalProcessorInformation",
        W.BOOL,
        ctypes.c_void_p,
        ctypes.POINTER(W.DWORD),
    )
    n = W.DWORD()
    query(None, ctypes.byref(n))
    check(n.value and ctypes.get_last_error() == 122, "cache size")
    buf = ctypes.create_string_buffer(n.value)
    check(query(buf, ctypes.byref(n)), "cache descriptor")
    groups = []
    for at in range(0, n.value, ctypes.sizeof(phys._CoreInfo)):
        r = phys._CoreInfo.from_buffer_copy(buf.raw, at)
        if r.relationship == 2 and r.data[0] & 255 == 3:
            groups.append([r.data[0] >> 32, [c for c in cpus if r.mask & (1 << c)]])
    return groups


def topology(physical):
    try:
        detected = caches(physical)
        groups = [
            (size, tuple(c for c in group if c in physical))
            for size, group in detected
            if any(c in physical for c in group)
        ]
        check(
            sorted(i for _, g in groups for i in g) == sorted(physical)
            and all(size > 0 for size, _ in groups),
            "ambiguous caches",
        )
        return groups
    except (ValueError, OSError, AttributeError):
        return [(None, tuple(physical))]


def memory_available():
    if os.name == "nt":
        memory = (ctypes.c_uint64 * 8)()
        memory[0] = ctypes.sizeof(memory)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
            return None
        return int(memory[2])
    try:
        line = next(
            s
            for s in Path("/proc/meminfo").read_text().splitlines()
            if s.startswith("MemAvailable:")
        )
        room = int(line.split()[1]) * 1024
        cap = Path("/sys/fs/cgroup/memory.max")
        if cap.is_file() and cap.read_text().strip().isdigit():
            room = min(
                room,
                int(cap.read_text()) - int(cap.with_name("memory.current").read_text()),
            )
        return max(0, room)
    except (ValueError, StopIteration, OSError):
        return None


def token(config):
    return hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Candidate:
    mode: str
    cpus: tuple[int, ...]

    @property
    def name(self):
        return self.mode + "@" + ",".join(map(str, self.cpus))


def cpus_by_group(physical, groups, n):
    # Use measured masks, not model names or hard-coded logical processor IDs.
    check(
        len(set(physical)) == len(physical) and 1 <= n <= len(physical),
        "infeasible core count",
    )
    if sorted(i for _, g in groups for i in g) != sorted(physical):
        raise ValueError("invalid partition")
    local = sorted(groups, key=lambda x: -len(x[1]))
    ordered = tuple(x for _, g in local for x in g)
    striped = tuple(
        g[j]
        for j in range(max(len(g) for _, g in local))
        for _, g in local
        if j < len(g)
    )
    return tuple(dict.fromkeys(tuple(sorted(row[:n])) for row in (ordered, striped)))


def candidates(physical, groups, budget, cap, modes):
    check(0 < cap <= len(physical) and budget > 0, "no feasible resources")
    plans = []
    # Conservative envelopes for this bounded T5 writer only. The caller can
    # reduce the budget but cannot use a smaller budget to drop a scenario.
    for n in sorted(set([min(2, cap), min(cap, 4), min(cap, 8), cap])):
        for plan in cpus_by_group(physical, groups, n):
            for mode in modes:
                check(mode in ("group", "files", "background"), "unknown layout")
                estimate = 32 + 6 * n + (64 if mode == "background" else 0)
                if budget >= estimate and (mode != "background" or n >= 2):
                    plans.append(Candidate(mode, plan))
    return plans


def choose(records, default, metric, margin=0.10):
    # Records map candidate -> alternating rounds in evaluation order.
    check(default in records and 0 <= margin < 1, "missing baseline")
    import math

    n = len(records[default])
    for values in records.values():
        check(
            len(values) == n
            and all(
                math.isfinite(x[metric]) and x[metric] > 0 and x.get("verified") is True
                for x in values
            ),
            "unverified round",
        )
    if n < 6:
        return default, "short"
    at = n // 2
    pick = min(records, key=lambda key: median(r[metric] for r in records[key][:at]))
    if pick == default:
        return default, "baseline"
    for lo, hi in ((0, at), (at, n)):
        before = [v[metric] for v in records[default][lo:hi]]
        after = [v[metric] for v in records[pick][lo:hi]]
        if (
            median(after) >= (1 - margin) * median(before)
            or 2 * sum(a < b for a, b in zip(after, before, strict=True)) <= hi - lo
        ):
            return default, "inconclusive" if lo == 0 else "holdout"
    return pick, "confirmed"


def read_cache(path, scope, permitted):
    try:
        v = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    if (
        not isinstance(v, dict)
        or v.get("scope") != token(scope)
        or not isinstance(v.get("selected"), str)
        or v.get("selected") not in permitted
    ):
        return None
    import math

    if type(v.get("expectMS")) not in (int, float) or not 0 < v["expectMS"] < math.inf:
        return None
    return v


def write_cache(path, scope, selected, expect):
    import tempfile

    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        # An option cache is a hint only. A missing entry always has a safe plan.
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            name = Path(f.name)
            f.write(
                json.dumps(
                    dict(scope=token(scope), selected=selected, expectMS=expect)
                ).encode()
            )
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if name:
            name.unlink(missing_ok=True)


def profile(root, budget, cap, reserve):
    check(
        reserve >= 0 and shutil.disk_usage(root).free > reserve + (256 << 20),
        "disk reserve",
    )
    available = memory_available()
    check(available is not None, "verify available memory before starting")
    # Restrict to one quarter of current free RAM, capped by the user's limit.
    memory = min(budget, available // (4 << 20))
    cpus = phys.physical_cpus()
    if cap is None:
        cap = min(16, len(cpus))
    check(0 < cap <= min(16, len(cpus)), "requested cores unavailable")
    processor = platform.processor()
    if sys.platform == "linux":
        processor = next(
            (
                r.split(":", 1)[1].strip()
                for r in Path("/proc/cpuinfo").read_text().splitlines()
                if r.startswith("model name")
            ),
            processor,
        )
    return dict(
        physical=cpus,
        groups=topology(cpus),
        budgetMiB=memory,
        cap=cap,
        reserve=reserve,
        volume=token([str(root.resolve().anchor), root.stat().st_dev]),
        system=platform.system(),
        version=platform.release(),
        hardware=token([processor, platform.machine()]),
    )
