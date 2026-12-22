"""Causal bridge for the alternate reference seat. The existing edition stays immutable."""

import sys
from pathlib import Path

from . import return_reserve as triggers
from . import town_bend as camp
from . import town_dice as dice
from . import town_later as policies
from . import town_runs as town
from .chain_catalog import require
from .ritual_trials import load


def could_spend(row):
    if not row["won"]:
        return False
    who = row["pre"]["members"][0]
    return who["hp"] > 0 and who["hd"] > 0 and who["hp"] + 2 < who["max"]


def first(home, work, n, observe):
    c = work / "comparison"
    inputs = load(work / "starts", "ref")

    def roadside(files):
        dice.patch(files)
        # The historical probe ends at the very first rest. It predates
        # site names; its only short rest is at the junction.
        if "adventure/ordinary_seat.mjs" in files:
            town.change(
                files,
                "adventure/martial_resources.mjs",
                [
                    (
                        "      const where=req.period.site;",
                        "      const where='junction';",
                    )
                ],
            )

    codes = town.edition(home / "day" / "probe", c, roadside)
    changed = {}
    for lv in (1, 2):
        tag = str(lv)
        qs = [r["q"] for r in inputs if r["q"]["level"] == lv and could_spend(r)]
        label = "probe-" + tag
        ys = (
            town.launch(c, c, label, codes[tag], qs, n)
            if not observe
            else observe(c, c, label, codes[tag], qs, True)
        )
        changed.update(
            {(r["q"]["level"], r["q"]["grid"], r["q"]["seed"]): r for r in ys}
        )
    data = town.start.choices(home, work / "starts")
    for tag in ("1", "2"):
        updated = []
        lv = int(tag)
        sheet = town.start.intel.sheet(home / "clock", lv, "ref")
        for x, _, oldq in data[tag]:
            q = x["q"]
            address = (lv, q["grid"], q["seed"])
            y = changed.pop(address, x)
            require((y is not x) == could_spend(x), "incorrect control trigger")
            if y is not x:
                require(
                    all(
                        y[t] == x[t]
                        for t in (
                            "q",
                            "pre",
                            "clock",
                            "won",
                            "escort",
                            "location",
                            "tracks",
                        )
                    )
                    and y["rested"]["members"][1:] == x["rested"]["members"][1:]
                    and y["refDice"],
                    "changed early state",
                )
            role, _ = town.start.intel.decisions(y, sheet)["regular"]
            new = town.start.request("ref", lv, q["grid"], q["seed"], role)
            require(
                (oldq["route"] == "deliver") == (new["route"] == "deliver"),
                "post-rest decision travelled back in time",
            )
            updated.append(
                (
                    y,
                    new,
                    {i: policies.decide(y, new["route"], i) for i in policies.PROFILES},
                )
            )
        data[tag] = updated
    require(not changed, "extra controls")
    return {k: data[k] for k in ("1", "2")}


def delta(x):
    # No target in the ledger is observed to decide which suffix to rerun.
    # Both legal short-rest sites in the fixed village-first arm occur after H2.
    if x.get("bend"):
        a = x["bend"]["pre"][0]
        if a["hd"] and a["hp"] + 2 < a["max"]:
            return "bend"
    maximum = 8 if x["q"]["level"] == 1 else 14
    for e in x["trace"]:
        if e["type"] == "short-rest":
            hp, dead, hd, *_ = e["before"][0]
            if not dead and hd and 0 < hp < maximum - 2:
                return "den"
    return None


def ordinary(q):
    return dict(
        town.sentry.ridge.ask({"q": q}, "standard"),
        edge=24,
        pursuit="relief",
        assist=True,
        report="relay",
    )


def outputs(home, work, n=1, observe=None):
    groups = first(home, work, n, observe)
    root = work / "equal"
    actual = town.edition(work / "together", root, dice.patch)

    # Second-visit d4 intervention uses the same program (including relief
    # and flood), changing only the die after the second contact.
    def second_face(files):
        if b"relief.asked=dice(4,'H3','investigators');" not in files[town.TURNS]:
            return
        town.change(
            files,
            town.TURNS,
            [
                (
                    "relief.asked=dice(4,'H3','investigators');",
                    """relief.rolled=dice(4,'H3','investigators');
      need(nextVisit&&deal.face!==relief.rolled&&[1,2,3,4].includes(deal.face),'invalid complement');
      relief.asked=deal.face;""",
                )
            ],
        )

    def send(key, addr, keycode, qs):
        if not qs:
            return []
        return (
            town.launch(root, addr, key, keycode, qs, n)
            if not observe
            else observe(root, addr, key, keycode, qs, False)
        )

    for tag, group in groups.items():
        requests = [
            ordinary(q) for x, q, _ in group if x["won"] and q["route"] != "deliver"
        ]
        name = "aid-" + tag
        results = send(name, root, actual[name], requests)
        change = [q for x in results for q in triggers.variants(x)]
        a = send(
            "faces-" + tag,
            root,
            actual["faces-" + tag],
            [q for q in change if "d4" in q],
        )
        folder = root / "more"
        more = town.edition(root, folder, second_face)
        b = send("next-" + tag, folder, more[name], [q for q in change if "face" in q])
        yield "early", tag, results, a, b, group
    for tag, group in groups.items():
        delayed = town.edition(work / "later", root / "later", dice.patch)
        name = "aid-" + tag
        x = send(
            "later-" + name, root / "later", delayed[name], policies.select(tag, group)
        )
        y = send(
            "later-faces-" + tag, root / "later", delayed["faces-" + tag], town.extra(x)
        )
        yield "later", tag, x, y, [], group
    for prefix in ("together", "bend0"):
        folder = root if prefix == "together" else root / "bend"
        codes = (
            actual
            if prefix == "together"
            else town.edition(work / prefix, folder, dice.patch)
        )
        for label, rows in camp.parts(work, prefix):
            if label.endswith("main"):
                continue
            original = [x for x in rows if delta(x)]
            data = send(
                prefix + "-" + label, folder, codes[label], [x["q"] for x in original]
            )
            yield prefix, label.split("-")[-1], data, original, [], None


if __name__ == "__main__":
    for name, tag, x, y, z, _ in outputs(
        Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
    ):
        print("checked", name, tag, len(x), len(y), len(z), flush=True)
