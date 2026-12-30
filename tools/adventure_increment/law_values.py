"""Closed output contract for finite distributions. No engine dependency."""

from dataclasses import dataclass
from math import isfinite, sqrt


@dataclass(frozen=True, slots=True)
class Law:
    raw: float
    effective: float
    kill: float
    total_variance: float
    rounds: int
    steps: int
    cells: int
    additions: int
    width: int
    buffer: int
    peak: int
    solve_ns: int
    build_ns: int
    mass_residual: float

    @property
    def variance(self):
        return self.total_variance / (self.rounds * self.rounds)

    @property
    def sampling_se(self):
        return None  # no sample mean was used to estimate this expectation

    @property
    def numeric_error_bound(self):
        return None  # mass residual is a diagnostic, not a certified error bound

    def reference_width(self, n):
        if type(n) is not int or n < 1:
            raise ValueError("expected a positive reference size")
        return sqrt(self.total_variance / n) / self.rounds

    def moments(self):
        return self.raw, self.effective, self.kill, self.total_variance, self.rounds

    def compatibility(self, n):
        # Four components for comparison to archived v1 trials only.
        return [self.raw, self.effective, self.kill, self.reference_width(n)]

    def observation(self):
        # Use a typed tag. Passing this to an unmodified numeric threshold
        # must fail rather than treating volatility as estimator noise.
        return [self.raw, self.effective, self.kill, self]


def parse(payload):
    result = []
    for s in payload.splitlines():
        parts = s.split()
        if len(parts) != 15 or parts[0] != b"LAW2":
            raise ValueError("expected LAW2 stream")
        row = Law(*map(float, parts[1:5]), *map(int, parts[5:-1]), float(parts[-1]))
        if (
            not all(isfinite(v) for v in row.moments())
            or not 0 <= row.kill <= 1
            or row.total_variance < 0
            or not 0 < row.rounds <= 3
            or not 0 <= row.effective <= row.raw + 1e-8
            or not 0 <= row.mass_residual < 1e-10
        ):
            raise ValueError("invalid distribution")
        result.append(row)
    return result
