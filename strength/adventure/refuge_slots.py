"""Highest-cost recovery options must be real choices, not just an unused input flag."""

from . import refuge_resources as resources
from . import refuge_weight as weight
from .chain_catalog import require


def applies(v):
    return (
        v["q"].get("higher")
        and v["q"].get("variant") != "no-gate-aid"
        and any(e.get("support") is False for e in v["phases"])
    )


def adjusted(s):
    text = "rescue=q.recovery;"
    require(s.count(text) == 1, "unmatched gate policy")
    return s.replace(text, "rescue=q.higher?'higher':q.recovery;")


def driver():
    return adjusted(resources.driver())


def build(root):
    return resources.build(root)


def weight_driver():
    return adjusted(weight.driver())


def selected(name, v):
    q = v["q"]
    # Matched successful rank-3 controls also cover all three main driver uses.
    if applies(v):
        return True
    return (
        name in ("refuge", "resources")
        and q["retry"] == 19
        and q["refuge"] == "lab"
        and q.get("variant", "bed-rest") == "bed-rest"
    )
