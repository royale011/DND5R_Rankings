"""Scored work can be retained only after verification. One immutable byte buffer per key."""

from __future__ import annotations
from dataclasses import dataclass
from collections import OrderedDict
from threading import RLock
import hashlib
import sys

GiB = 1 << 30


@dataclass(frozen=True)
class Scope:
    inputs: str
    rules: str
    engine: str
    decision_policy: str
    standards: str

    def __post_init__(self):
        if not all(type(s) is str and s for s in vars(self).values()):
            raise ValueError("complete source and method identifiers required")


@dataclass(frozen=True)
class Capacity:
    # Hardware buffer size excludes driver allocations. Query available
    # VRAM again before dispatch, and separately allow for the runtime.
    host_bytes: int
    dedicated_bytes: int
    eligible: bool


def buffers(
    host_free,
    device_free,
    device_guard,
    requested,
    already_resident=0,
    *,
    unified=None,
    cap=64 << 20,
):
    values = (host_free, device_guard, requested, already_resident, cap)
    if (
        type(unified) is not bool
        or any(type(v) is not int or v < 0 for v in values)
        or not 0 < requested <= cap
    ):
        return Capacity(0, 0, False)
    delta = max(0, requested - already_resident)
    if unified:
        # The APU's shared memory is charged to host availability only once.
        return Capacity(delta, 0, delta <= host_free)
    return Capacity(
        0, delta, type(device_free) is int and device_free >= device_guard + delta
    )


def per_gib(avoided_s, delta_bytes):
    if delta_bytes <= 0:
        return None
    return avoided_s * GiB / delta_bytes


class Receipts:
    """Per-session cache of reconstructible results. The owner supplies a
    version after resolving all eligible actors, alternatives and rule changes.
    Never accept an in-flight state, a pending write or a mutable response.
    Reference digests are from a separately verified ledger.
    """

    def __init__(self, scope, limit):
        if not isinstance(scope, Scope):
            raise ValueError("unversioned")
        self._lock = RLock()
        self._scope = scope
        self.rows = OrderedDict()
        self.used = self.peak = 0
        self.resize(limit)

    def resize(self, limit):
        if type(limit) is not int or limit < 0:
            raise ValueError("bad cache size")
        with self._lock:
            self.limit = limit
            while self.used > limit:
                self._remove()

    def _remove(self):
        _, (_, charge) = self.rows.popitem(last=False)
        self.used -= charge

    def forget(self):
        with self._lock:
            self.rows.clear()
            self.used = 0

    def reset(self, scope):
        if not isinstance(scope, Scope):
            raise ValueError("unversioned")
        with self._lock:
            if scope != self._scope:
                self.forget()
                self._scope = scope

    def read(self, scope, member, expected, obtain, *, admit=True):
        if (
            type(member) is not bytes
            or not member
            or type(expected) is not bytes
            or len(expected) != 32
        ):
            raise ValueError("need a complete work key and a trusted receipt")
        token = (member, expected)
        with self._lock:
            if self._scope != scope:
                raise ValueError("invalidate first")
            row = self.rows.get(token)
            if row is not None:
                self.rows.move_to_end(token)
        raw = obtain() if row is None else row[0]
        if type(raw) is not bytes or hashlib.sha256(raw).digest() != expected:
            self.forget()
            raise ValueError("different record; rebuild from the independent source")
        with self._lock:
            if self._scope != scope:
                raise ValueError("intervening invalidation")
            if row is None and admit and token not in self.rows:
                # Conservative envelope for table nodes. Count identical
                # verified work only once, even across multiple callers.
                charge = (
                    sum(sys.getsizeof(v) for v in (token, member, expected, raw)) + 256
                )
                if charge <= self.limit:
                    while self.used + charge > self.limit:
                        self._remove()
                    self.rows[token] = (raw, charge)
                    self.used += charge
                    self.peak = max(self.used, self.peak)
        return raw, row is not None
