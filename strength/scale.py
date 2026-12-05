"""Continuous calibration and optional display bands. Only the renderer chooses a band."""
from __future__ import annotations

import json
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from .storage import ROOT


@dataclass(frozen=True)
class Calibration:
    net_center: float
    index_center: float
    slope: float
    step: float = 5.0
    maximum: float = 70.0

    def project(self, net_pp: float, cap_start: float | None = None) -> tuple[float, float]:
        """Scheme E. Older callers may supply a historical gate, which has no scoring role."""
        if not isfinite(net_pp):
            raise ValueError(("invalid net pp",net_pp))
        straight=self.step*(self.index_center+self.slope*(net_pp-self.net_center))
        return straight, min(self.maximum,max(0.,straight))

    def presentation_value(self, continuous: float, cap_start: float | None = None) -> float:
        return round(continuous,3)

    def archived_project(self, net_pp: float, cap_start: float) -> tuple[float, float]:
        """Read-only comparison with archived pre-linear witnesses."""
        if not isfinite(net_pp) or not 0 <= cap_start < self.maximum:
            raise ValueError(('invalid score input', net_pp, cap_start))
        straight = self.step * (self.index_center + self.slope * (net_pp - self.net_center))
        value = straight
        if cap_start + self.step < self.maximum and straight > cap_start:
            excess = straight - cap_start
            value = cap_start + self.step * excess / (self.step + excess)
        return straight, min(self.maximum, max(0.0, value))

    def archived_presentation(self, continuous: float, cap_start: float) -> float:
        upper = self.maximum if cap_start + self.step >= self.maximum else cap_start + self.step - .001
        return min(upper, round(continuous, 3))


@dataclass(frozen=True)
class DisplayBands:
    ascending: tuple[str, ...]
    width: float = 5.0

    def label(self, score: float) -> str:
        if not isfinite(score) or score < 0:
            raise ValueError(score)
        return self.ascending[min(len(self.ascending) - 1, int(score // self.width))]

    @classmethod
    def existing(cls, path: Path | None = None) -> 'DisplayBands':
        path = path or ROOT / 'tools/legacy_rank_formats.json'
        config = json.loads(path.read_text('utf-8-sig'))
        return cls(tuple(reversed(config['orders'][config['active_overall_scale_version']])))

    def archived_cap_start(self, label: str) -> float:
        """Convert an old file's categorical cap once, during import."""
        return self.width * self.ascending.index(label)
