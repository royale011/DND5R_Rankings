"""Sticky per-session deactivation after a real fault or material drift.

A new signature never inherits an old measurement. External callers must
bind the signature to hardware, executable, scenario family and constraints.
"""

from __future__ import annotations
from threading import Lock

if __package__:
    from .dispatch_ready import Profile, dispatch
else:
    from dispatch_ready import Profile, dispatch


def observe(profile, record):
    if record.get("fault") or record.get("retried") or record.get("discarded"):
        return "verification"
    if record.get("mode") != "cpu":
        start = record["qualified"] - record["readyStart"]
        if start > 1.35 * profile.startup:
            return "startup"
    # A small CPU-only queue can have noisy startup. It does not supply
    # evidence of GPU performance. Do not learn from a mismatched request.
    if record["mode"] == "overlap" and record.get("skipped") == "drained":
        return "late"
    if record["mode"] in ("overlap", "only") and record["count"] >= 32:
        expected = profile.cpu * record["count"]
        if record["total"] > 1.35 * expected:
            return "wall"
    return None


class Supervisor:
    """Guard one calibrated queue. Reinstatement requires a fresh instance."""

    def __init__(self, profile):
        if not isinstance(profile, Profile) or not profile.verified:
            raise ValueError("new verified profile required")
        self.profile = profile
        self._reason = None
        self._lock = Lock()

    @property
    def invalidated(self):
        return self._reason

    def assess(self, signature, record):
        with self._lock:
            if self.profile.signature == signature and not self._reason:
                self._reason = observe(self.profile, record)
            return self._reason

    def execute(
        self, count, cpu, bootstrap, gpu, verify, *, signature, permitted, **kw
    ):
        # Only one owner can use this lease at a time. Do not reuse the
        # boot clock of another GPU or a different task revision.
        with self._lock:
            accepted = (
                permitted is True
                and self.profile.signature == signature
                and not self._reason
            )
            result, info = dispatch(
                count,
                cpu,
                bootstrap,
                gpu,
                verify,
                signature=signature,
                profile=self.profile,
                permitted=accepted,
                **kw,
            )
            if accepted:
                self._reason = observe(self.profile, info)
            info["invalidated"] = self._reason
            return result, info
