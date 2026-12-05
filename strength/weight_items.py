"""Partition every measured term once. Subitem shares are conditional on their parent group."""

from __future__ import annotations
import ast
import math
from .contracts import GROUP_WEIGHTS
from .damage.store import CN, LANES
from .function.core import AXES
from .reviews.adventure_days import cards_by_tier
from .storage import ROOT

FIELD_NAMES = (
    "护持不中断",
    "到时恢复一名伤者",
    "护送两项交付",
    "三人先攻",
    "三人豁免",
    "指定一人豁免",
    AXES[0],
    AXES[2],
    AXES[3],
    AXES[4],
    AXES[5],
    AXES[1],
    *AXES[6:],
)
CONTROL_NAMES = (*AXES, "五轮守闸", "三人先攻", "三人豁免", "指定一人豁免", "抄签与口令", "连续签收")


def windows():
    file = ROOT / "docs/work-notes/tier-adventure-days/field-trial/reference.py"
    expr = next(
        x.value
        for x in ast.parse(file.read_text("utf8")).body
        if isinstance(x, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "LANES" for t in x.targets)
    )
    result = ast.literal_eval(expr)
    if [len(x) for x in result] != [8] * 4:
        raise ValueError("Expected eight regional windows per tier")
    return result


def slot(t, term, sites):
    prefix, key, *parts = term.split(".")
    if prefix == "day":
        return "days", int(key) - 5 * (t - 1)
    if prefix == "damage":
        if key == "tier":
            if int(parts[0]) != t:
                raise ValueError(term)
            lane = CN[sites[t - 1][int(parts[1])][0]]
        elif key == "common":
            lane = parts[0]
        else:
            raise ValueError(term)
        return "damage", LANES.index(lane)
    if prefix == "field":
        return "field", int(key)
    if prefix == "control":
        return "control", int(key)
    if prefix == "ward":
        return "control", 11
    if prefix == "alarm":
        return "control", 12 + int(key) // 8
    if prefix == "civil":
        return "control", 15 + int(int(key) >= 2)
    raise ValueError(("Unmapped task", term))


class Subitems:
    def __init__(self, bank):
        sites = windows()
        self.slots = {}
        self.metadata = {}
        self.bank = bank
        for lid, layout in bank.layouts.items():
            (t,) = set(int(k.split(".")[1]) // 5 + 1 for k, g, _ in layout if g == "days")
            names = [
                [str(t) + x["id"] + " " + x["name"] for x in cards_by_tier()[t]],
                [next(name for name, key in CN.items() if key == lane) for lane in LANES],
                list(FIELD_NAMES),
                list(CONTROL_NAMES),
            ]
            weights = [[0.0] * len(x) for x in names]
            slots = []
            for term, group, weight in layout:
                kind, j = slot(t, term, sites)
                g = bank.group_pos[group]
                if kind != group or not 0 <= j < len(weights[g]):
                    raise ValueError((t, term))
                slots.append((g, j, weight))
                weights[g][j] += weight
            self.slots[lid] = slots
            if len(slots) != 129 or len({k for k, _, _ in layout}) != 129:
                raise ValueError("Unexpected task coverage")
            for g, local in enumerate(weights):
                if min(local) <= 0 or not math.isclose(
                    math.fsum(local), GROUP_WEIGHTS[bank.groups[g]], abs_tol=1e-12, rel_tol=0
                ):
                    raise ValueError(("Group mass", t, g))
            meta = [
                dict(names=labels, defaults=[w / math.fsum(ww) for w in ww])
                for labels, ww in zip(names, weights, strict=True)
            ]
            if self.metadata.setdefault(t, meta) != meta:
                raise ValueError("Multiple subitem rules at one tier")

    def values(self, sid, t, e, j):
        bins = [[0.0] * len(g["names"]) for g in self.metadata[t]]
        for lid, values in self.bank.tier_vectors[sid, t, e, j]:
            for (g, i, weight), value in zip(self.slots[lid], values, strict=True):
                bins[g][i] += weight * value
        for orig, group in zip(self.bank.base_points[sid, t, e, j], bins, strict=True):
            if abs(math.fsum(group) - orig) > 1e-9:
                raise ValueError("Subitems do not reproduce their group")
        return bins

    def policy_terms(self, t, groups, custom):
        """Expand nested shares into the absolute weights used by Python Policy. None keeps defaults."""
        terms = {}
        for lid, layout in self.bank.layouts.items():
            if not any(k == f"day.{5 * (t - 1)}" for k, _, _ in layout):
                continue
            for (k, _, _), (g, i, w) in zip(layout, self.slots[lid], strict=True):
                if custom[g] is None:
                    continue
                ratio = custom[g][i] / self.metadata[t][g]["defaults"][i]
                terms[k] = w * (groups[g] / GROUP_WEIGHTS[self.bank.groups[g]]) * ratio
        return terms
