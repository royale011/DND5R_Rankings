"""No network reads or rescoring. All switches select only signed paired rows."""

import argparse
import json
from pathlib import Path

from .adventure import afterguard_report as report
from .adventure.chain_catalog import require
from .adventure.sortie_results import rows
from .lifeline_view import labels
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/afterguard.html"
UI = Path(__file__).parent / "weight-preview/afterguard.html"
FIELDS = (
    "team",
    "dead",
    "open",
    "joined",
    "personal",
    "others",
    "arrival",
    "saving",
    "changed",
    "waiting",
    "afterDeath",
    "asleep",
    "newly",
    "lost",
    "unresolved",
    *report.result.LIMITS,
    *report.result.EXACT,
    "miss1",
    "miss2",
    "miss3",
    "miss4",
)
SITE = (
    "seed",
    "clear",
    "ready",
    "action",
    "finish",
    "watch",
    "care",
    "courier",
    "speaker",
    "method",
    "nor",
    "timeline",
)
SHOP = ("n", "pillar", "exit", "defeat", "loss", "low", "high")


def route(r):
    return r["identity"] + "@" + r.get("variant", "")


def model(folder=report.PUBLIC):
    receipt = report.public(folder)
    table = {}
    events = {}
    menu = {}
    names = labels()
    for r in rows(folder / "roster.csv.gz"):
        k = route(r)
        series = table.setdefault(k, {}).setdefault(r["mode"], {})
        require(r["plan"] not in series and int(r["n"]) == 572, "incomplete roster")
        series[r["plan"]] = [int(r[v]) for v in FIELDS]
        raw = r["identity"]
        label, _, book = names[raw]
        title = label.removesuffix("总评")
        if "/" in raw and not raw.startswith("build:"):
            title += " · " + book
        if r["variant"] not in ("", "default"):
            title += " · " + r["variant"]
        menu[k] = title
    require(
        len(menu) == 548
        and all(len(m) == 2 and all(len(t) == 3 for t in m.values()) for m in table.values()),
        "missing modes",
    )
    for r in rows(folder / "events.csv.gz"):
        if r["plan"] != "actual" or r["met"] != "1":
            continue
        values = [r[x] if x == "method" else json.loads(r[x]) for x in SITE]
        events.setdefault(route(r), {}).setdefault(r["mode"], []).append(values)
    paired = {}
    for r in rows(folder / "entry.csv.gz"):
        k = r["mode"] + "/" + r["who"]
        variants = paired.setdefault(k, {}).setdefault(r["seed"], {})
        variants[r["gate"]] = [r[c] for c in ("old", "turn", "door")]
    require(
        len(paired) == 4
        and all(len(z) == 128 and all(len(v) == 3 for v in z.values()) for z in paired.values()),
        "missing paired timing",
    )
    care = {}
    for row in rows(folder / "care.csv.gz"):
        if row["identity"] == "Ref":
            continue
        m = row["mode"]
        h = int(row["hours"])
        if not h:
            continue
        v = care.setdefault("/".join([m, str(h), row["lead"]]), [0] * 5)
        deadline = 600 * h + int(row["clear"])
        cost = int(row["cast"]) >= 0
        old = int(row["without"])
        finish = int(row["handed"])
        if finish < 0:
            finish = old
        v[0] += int(0 <= finish <= deadline) - int(0 <= old <= deadline)
        v[1] += int(cost)
        v[2] += int(int(row["rank"]) > 0)
        v[3] += int(cost and finish > deadline)
        v[4] += int(cost and 0 <= old <= deadline)
    require(len(care) == 24, "missing clocks")

    stage = {}
    for row in rows(folder / "stage.csv.gz"):
        if row["identity"] == "Ref":
            continue
        m = row["mode"]
        h = int(row["hours"])
        v = stage.setdefault("/".join([m, str(h), row["lead"]]), [0] * 4)
        deadline = 600 * h + int(row["clear"])
        ok = 0 <= int(row["without"]) <= deadline
        v[0] += int(0 <= int(row["handed"]) <= deadline) - int(ok)
        v[1] += int(int(row["cast"]) >= 0)
        v[2] += int(int(row["rank"]) > 0)
        v[3] += int(0 <= int(row["natural"]) <= deadline) - int(ok)
    require(set(stage) == set(care), "missing staged treatment")
    visits = {m: [0, 0, 0] for m in ("square", "alternating")}
    for r in rows(folder / "following.csv"):
        v = visits[r["mode"]]
        v[0] += 1
        v[1] += int(r["restCast"])
        v[2] += int(r["handed"])
    shop = {}
    for r in rows(folder / "workshop.csv"):
        if r["hand"] != "current":
            continue
        k = "/".join(r[x] for x in ("mode", "plan", "cut", "who"))
        totals = shop.setdefault(k, [0] * len(SHOP))
        for j, t in enumerate(SHOP):
            totals[j] += int(r[t])
    for r in rows(folder / "schedules.csv"):
        if r["gate"] == "two":
            continue
        k = "/".join(r[x] for x in ("mode", "gate", "cut", "who"))
        totals = shop.setdefault(k, [0] * len(SHOP))
        for j, t in enumerate(SHOP):
            totals[j] += int(r[t])
    require(len(shop) == 84 and all(x[0] == 128 for x in shop.values()), "workshop")
    return {
        "menu": menu,
        "table": table,
        "events": events,
        "visits": visits,
        "care": care,
        "stage": stage,
        "paired": paired,
        "shop": shop,
        "columns": FIELDS,
        "timeline": SITE,
        "primary": receipt["grid"]["selection"]["primary"],
        "scale": report.result.SCALE,
    }


def render(folder=report.PUBLIC):
    text = UI.read_text()
    require(text.count("@@MODEL@@") == 1, "missing data")
    return text.replace(
        "@@MODEL@@",
        json.dumps(model(folder), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"),
    ).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = render()
    if args.output:
        args.output.write_bytes(data)
    else:
        require(PAGE.read_bytes() == data, "stale chart")
    print(len(data))
