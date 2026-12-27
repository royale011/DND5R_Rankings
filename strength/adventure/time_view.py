"""Generate the offline time calculator from the reviewed public inputs only."""

import json
import sys
from pathlib import Path
from statistics import mean

from strength.adventure import review_budget as budget
from strength.adventure.chain_catalog import require
from strength.storage import ROOT

PAGE = Path(__file__).with_name("time_view.html")
PUBLIC = budget.PUBLIC / "estimate.html"
LABELS = (
    "奇械师",
    "野蛮人",
    "吟游诗人",
    "牧师",
    "德鲁伊",
    "战士",
    "武僧",
    "圣武士",
    "游侠",
    "游荡者",
    "术士",
    "魔契师",
    "法师",
)


def make(source):
    bank = budget.menu()
    table = budget.budget_table(source)
    decks = budget.decks()
    roles = []
    for cls, label in [("mean", "全部子职"), *zip(budget.CLASSES, LABELS, strict=True)]:
        group = [v for k, v in decks.items() if cls == "mean" or k.split("/")[0] == cls]
        roles.append(
            {
                "key": cls,
                "label": label,
                "n": len(group),
                "profiles": [0] + [mean(g[i] for g in group) for i in range(1, 21)],
            }
        )
    inputs = {
        "bank": bank,
        "plans": {k: sorted(v) for k, v in budget.plans(bank).items()},
        "classes": roles,
        "rates": {"/".join(k): v for k, v in table["rates"].items()},
        "fixed": table["station"],
        "screen": {
            k: [int(v["screenCards"]), int(v["screen"])]
            for k, v in table["screen"].items()
        },
    }
    body = PAGE.read_text()
    require(body.count("__EXPERIMENT__") == 1, "stale page")
    return body.replace(
        "__EXPERIMENT__",
        json.dumps(
            inputs, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).replace("<", "\\u003c"),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PUBLIC.read_bytes() == make(budget.PUBLIC), "stale time calculator")
    else:
        path = Path(sys.argv[1])
        require(
            not path.resolve().is_relative_to(ROOT.resolve())
            and not (path / "estimate.html").exists(),
            "external work",
        )
        (path / "estimate.html").write_bytes(make(path))
