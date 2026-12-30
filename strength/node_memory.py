"""One node's admission budget for independent or suspended 5R tasks.

This is an admission controller, not an OS limit. It can drain a 5R queue
but never alters other programs, swap, power settings or kernel limits.
"""

from __future__ import annotations
import ctypes as C
import json
import os
from pathlib import Path
import re, sys
from dataclasses import dataclass, asdict, replace
import gc
import time
from threading import RLock
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

MiB = 1 << 20
GiB = 1 << 30


def config_path():
    if "DND5R_COMPUTE_CONFIG" in os.environ:
        p = Path(os.environ["DND5R_COMPUTE_CONFIG"]).expanduser()
        if not p.is_absolute():
            raise ValueError("absolute compute configuration required")
        return p
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "dnd5r" / "compute.json"
    return (
        Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        / "dnd5r"
        / "compute.json"
    )


def amount(text, total, *, ceiling=False):
    if not isinstance(text, str):
        raise ValueError("include units")
    match = re.fullmatch(r"([0-9]+(?:[.][0-9]+)?)\s*(%|MiB|GiB)", text.strip())
    if not match:
        raise ValueError("use GiB, MiB, or %")
    value = Decimal(match[1])
    unit = match[2]
    if unit == "%" and value > 100:
        raise ValueError("invalid percentage")
    bytes_ = value * ({"%": Decimal(total) / 100, "MiB": MiB, "GiB": GiB}[unit])
    return int(
        bytes_.to_integral_value(rounding=ROUND_FLOOR if ceiling else ROUND_CEILING)
    )


@dataclass(frozen=True)
class Limits:
    expected_available: str | None = None
    reserve: str | None = None
    maximum_used: str | None = None

    def __post_init__(self):
        if self.maximum_used is not None and (
            self.reserve is not None or self.expected_available is not None
        ):
            raise ValueError("a whole-system cap replaces the default budget")
        for s in (self.expected_available, self.reserve, self.maximum_used):
            if s is not None:
                amount(s, 16 * GiB)

    def keep(self, total):
        if self.maximum_used is not None:
            return max(0, total - amount(self.maximum_used, total, ceiling=True))
        if self.reserve is not None:
            return amount(self.reserve, total)
        return max(2 * GiB, amount("10%", total))

    def expected(self, total):
        if self.maximum_used is not None:
            return None
        if self.expected_available is not None:
            return min(total, amount(self.expected_available, total, ceiling=True))
        return min(total, max(6 * GiB, amount("30%", total, ceiling=True)))

    def project(self, total):
        free = self.expected(total)
        return max(0, free - self.keep(total)) if free is not None else None


def load(path=None):
    p = config_path() if path is None else Path(path)
    try:
        settings = json.loads(p.read_bytes())
    except FileNotFoundError:
        if path is not None or "DND5R_COMPUTE_CONFIG" in os.environ:
            raise
        return Limits()
    if not isinstance(settings, dict) or not isinstance(settings.get("memory"), dict):
        raise ValueError("missing memory settings")
    args = settings["memory"]
    if any(
        k not in ("expected_available", "reserve", "maximum_used")
        or not isinstance(v, str)
        for k, v in args.items()
    ):
        raise ValueError("bad memory option")
    return Limits(**args)


@dataclass(frozen=True)
class State:
    total: int
    available: int
    other: tuple[tuple[str, int], ...] = ()
    levels: int = 0

    def __post_init__(self):
        if not (0 < self.total and 0 <= self.available <= self.total) or any(
            v < 0 for _, v in self.other
        ):
            raise ValueError("bad memory reading")


def read_kib(path):
    result = {}
    for line in path.read_text().splitlines():
        cols = line.split()
        if len(cols) == 3 and cols[2] == "kB" and cols[1].isdigit():
            result[cols[0].rstrip(":")] = int(cols[1]) * 1024
    return result


def cgroups(entry, mount):
    # The tightest ancestor may be above the current service. Do not
    # subtract the same process's charge from each margin a second time.
    root = mount.resolve()
    leaf = entry.resolve(strict=True)
    if not leaf.is_relative_to(root):
        raise ValueError("cgroup path outside mount")
    limits = []
    levels = 0
    for p in (leaf, *leaf.parents):
        high = p / "memory.high"
        hard = p / "memory.max"
        usage = p / "memory.current"
        if usage.exists() or high.exists() or hard.exists():
            current = int(usage.read_text())
            if current < 0:
                raise ValueError("cgroup usage")
            for kind, f in [("max", hard), ("high", high)]:
                s = f.read_text().strip()
                if s != "max":
                    limits.append(
                        (f"cgroup.{kind}[{levels}]", max(0, int(s) - current))
                    )
            levels += 1
        if p == root:
            break
    return tuple(limits), levels


def linux(proc=Path("/proc")):
    import resource

    info = read_kib(proc / "meminfo")
    own = proc / "self"
    extra = []
    levels = 0
    rows = (own / "cgroup").read_text().splitlines()
    cg = next((r[3:] for r in rows if r.startswith("0::")), None)
    if cg is not None:
        mounts = [
            line.split()
            for line in (own / "mountinfo").read_text().splitlines()
            if " - cgroup2 " in line
        ]

        def unescape(path):
            return Path(re.sub(r"\\([0-7]{3})", lambda v: chr(int(v[1], 8)), path))

        for fields in sorted(mounts, key=lambda m: len(m[3]), reverse=True):
            start = unescape(fields[3])
            mount = unescape(fields[4])
            place = Path(cg)
            if place.is_relative_to(start):
                limits, levels = cgroups(mount / place.relative_to(start), mount)
                extra.extend(limits)
                break
        else:
            raise OSError("unreadable cgroup namespace")
    if any("memory" in row.split(":", 2)[1].split(",") for row in rows):
        raise OSError("unverified v1 memory hierarchy")
    status = read_kib(own / "status")
    for resource_id, field in (
        (resource.RLIMIT_AS, "VmSize"),
        (resource.RLIMIT_DATA, "VmData"),
    ):
        soft, _ = resource.getrlimit(resource_id)
        if soft != resource.RLIM_INFINITY:
            extra.append((field, max(0, soft - status[field])))
    return State(info["MemTotal"], info["MemAvailable"], tuple(extra), levels)


def windows():
    # On Windows use total physical, available physical and available virtual
    # address space. A job cap is reduced by a conservative high-water mark.
    if C.sizeof(C.c_void_p) != 8:
        raise OSError("64-bit process required")
    k = C.WinDLL("kernel32", use_last_error=True)
    stats = (C.c_uint64 * 8)()
    stats[0] = C.sizeof(stats)
    if not k.GlobalMemoryStatusEx(C.byref(stats)):
        raise C.WinError(C.get_last_error())
    extra = [("commit", stats[4]), ("virtual", stats[6])]
    job = C.c_int()
    k.GetCurrentProcess.restype = C.c_void_p
    if not k.IsProcessInJob(C.c_void_p(k.GetCurrentProcess()), None, C.byref(job)):
        raise C.WinError(C.get_last_error())
    if job.value:

        class Extended(C.Structure):
            _fields_ = [
                ("timers", C.c_int64 * 2),
                ("flags", C.c_uint32),
                ("min", C.c_size_t),
                ("max", C.c_size_t),
                ("active", C.c_uint32),
                ("mask", C.c_size_t),
                ("priority", C.c_uint32),
                ("scheduling", C.c_uint32),
                ("io", C.c_uint64 * 6),
                ("process", C.c_size_t),
                ("job", C.c_size_t),
                ("peak_process", C.c_size_t),
                ("peak_job", C.c_size_t),
            ]

        limits = Extended()
        if C.sizeof(limits) != 144 or not k.QueryInformationJobObject(
            None, 9, C.byref(limits), C.sizeof(limits), None
        ):
            raise OSError("job limit unavailable")
        if limits.flags & 0x100:
            extra.append(("process", max(0, limits.process - limits.peak_process)))
        if limits.flags & 0x200:
            extra.append(("job", max(0, limits.job - limits.peak_job)))
    return State(stats[1], stats[2], tuple(extra), int(job.value))


def snapshot():
    try:
        if sys.platform == "linux":
            return linux()
        if os.name == "nt":
            return windows()
    except (KeyError, ValueError, IndexError, OSError, OverflowError):
        pass
    return None


@dataclass(frozen=True)
class Window:
    free: int
    used: int
    reserved: int
    expected: int | None
    project_limit: int | None
    promised: int
    allowance: int
    slots: int
    limiter: str
    state: str
    levels: int


class Budget:
    """Use one coordinator per node. No second charge for observed resident data."""

    def __init__(self, limits, *, recover, cap=None, reader=snapshot, increment=2):
        if recover < 0 or (cap is not None and cap <= 0) or increment < 1:
            raise ValueError("bad budget")
        self.limits = limits
        self.recover = recover
        self.cap = cap
        self.reader = reader
        self.increment = increment
        self.lock = RLock()
        self.grants = {}
        self.ceiling = None
        self.reclaims = 0
        self._last_gc = None
        self._minimum = None

    def _read(self, unit, maximum):
        if type(unit) is not int or unit < 1 or type(maximum) is not int or maximum < 0:
            raise ValueError("invalid envelope")
        reading = self.reader()
        pending = sum(v[0] - v[1] for v in self.grants.values())
        if reading is None:
            self.ceiling = 0
            return Window(0, 0, 0, None, None, pending, 0, 0, "unavailable", "drain", 0)
        total = reading.total
        keep = self.limits.keep(total)
        expected = self.limits.expected(total)
        project = self.limits.project(total)
        live = sum(d[1] for d in self.grants.values())
        margins = [("system", reading.available - keep), *reading.other]
        if project is not None:
            margins.append(("pool", project - live))
        # The native per-invocation limit is distinct from the total node
        # budget. A 16 GiB node may grant four 1 GiB units with 6 GiB free,
        # but a single 4 GiB native request is not admitted at that point.
        if unit > reading.available // 4:
            margins.append(("single-allocation", 0))
        if self.cap is not None:
            margins.append(
                ("local", self.cap - sum(d[1] for d in self.grants.values()))
            )
        reason, room = min(margins, key=lambda t: t[1])
        allowance = max(0, room - pending - self.recover)
        target = min(max(0, maximum - len(self.grants)), allowance // unit)
        # Grow gradually after pressure, but shrink on the first sample.
        bound = target + len(self.grants)
        if self.ceiling is not None and bound > self.ceiling:
            bound = min(bound, max(len(self.grants), self.ceiling) + self.increment)
        self.ceiling = bound
        slots = max(0, bound - len(self.grants))
        if self._minimum is not None:
            slots = 0
        return Window(
            reading.available,
            total - reading.available,
            keep,
            expected,
            project,
            pending,
            allowance,
            slots,
            reason,
            "admit" if slots else "drain",
            reading.levels,
        )

    def poll(self, unit, maximum):
        with self.lock:
            return self._read(unit, maximum)

    def claim(self, tag, unit, maximum):
        with self.lock:
            if tag in self.grants:
                raise ValueError("duplicate")
            window = self._read(unit, maximum)
            if not window.slots:
                return False
            self.grants[tag] = (unit, 0)
            return True

    def occupied(self, tag, confirmed):
        # Only a confirmed materialized charge, never an estimate of future use.
        with self.lock:
            size, _ = self.grants[tag]
            if not 0 <= confirmed <= size:
                raise ValueError("invalid charge")
            self.grants[tag] = (size, confirmed)

    def recover_capacity(
        self, unit, maximum, *, minimum, release_cache=None, now=time.monotonic
    ):
        """On actual pressure only. Never claim GC reclaimed bytes without
        measuring them. A minimum request is one complete CPU execution,
        never a shortened simulation or new scoring rule."""
        if type(minimum) is not int or not 0 < minimum <= unit:
            raise ValueError("minimum")
        with self.lock:
            window = self._read(unit, maximum)
            if window.slots or maximum == 0 or window.limiter == "unavailable":
                return window
            moment = now()
            if self._last_gc is None or moment - self._last_gc >= 2:
                self._last_gc = moment
                if release_cache is not None:
                    release_cache()
                gc.collect()
                # The collection itself can take longer than the cooldown.
                # Keep the start guard for re-entry, then time from completion.
                self._last_gc = now()
                self.reclaims += 1
                window = self._read(unit, maximum)
                if window.slots or window.limiter == "unavailable":
                    return window
            if self.grants or self.limits.maximum_used is not None:
                return window
            # A soft running reserve can yield to one essential unit. Keep
            # the task cap, process/host constraints and the recovery buffer.
            sample = self.reader()
            if sample is None:
                return replace(
                    window, limiter="unavailable", state="drain", slots=0, allowance=0
                )
            hard = min(
                [
                    sample.available,
                    *[n for _, n in sample.other],
                    *([self.cap] if self.cap is not None else []),
                ]
            )
            if hard >= self.recover + minimum and minimum <= sample.available // 4:
                return replace(
                    window,
                    free=sample.available,
                    used=sample.total - sample.available,
                    slots=1,
                    allowance=minimum,
                    state="minimum",
                    limiter="minimum",
                )
            return window

    def claim_minimum(self, tag, minimum, *, release_cache=None):
        with self.lock:
            if self.grants:
                return False
            view = self.recover_capacity(
                minimum, 1, minimum=minimum, release_cache=release_cache
            )
            if not view.slots:
                return False
            self.grants[tag] = (minimum, 0)
            self._minimum = tag
            return True

    def release(self, tag):
        with self.lock:
            del self.grants[tag]
            if tag == self._minimum:
                self._minimum = None


if __name__ == "__main__":
    limits = load()
    state = snapshot()
    if not state:
        raise SystemExit("no safe measurement")
    guard = Budget(limits, recover=256 * MiB)
    print(
        json.dumps(
            dict(
                settings=asdict(limits),
                total=state.total,
                status=asdict(guard.poll(256 * MiB, 16)),
            ),
            indent=2,
        )
    )
