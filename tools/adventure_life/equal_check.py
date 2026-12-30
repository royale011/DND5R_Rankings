"""Compare visited and all eligible same-team follow-ups. Never award cave control twice."""

import sys

from again_check import verify as evidence
from meet_check import verify as arrival
from post_verify import (
    Counter,
    base,
    defaultdict,
    digest,
    encode,
    read,
    require,
    roster,
    rows,
    stamp,
    target,
)


def compare(label):
    actors = roster()
    groups = defaultdict(Counter)
    ties = defaultdict(Counter)
    fixed = {}
    for flavor, src in [
        ("ranged", base),
        ("close", base / "history-first" / "near-travel"),
    ]:
        old = []
        parts = []
        for j in range(572):
            initial = rows(src, "road-2", j)["rows"]
            route = rows(src, "to-entrance-3", j)
            bill = rows(src, "intake-2", j)
            early = rows(target / "expiry", flavor, j)
            post = rows(target / "travel", flavor, j)
            meets = rows(target / "return-one", flavor, j)
            second = rows(target / "revisit", flavor, j)
            extra = rows(target / label, flavor, j)
            old.append([j, digest(second)])
            parts.append([j, digest(extra)])
            lanes = {}
            for i, (r, t, s, o, last, meeting, prior, z) in enumerate(
                zip(
                    initial, route, bill, early, post, meets, second, extra, strict=True
                )
            ):
                require(
                    z["key"] == meeting["key"] == prior["key"] == last["key"]
                    and prior["prior"] == stamp(meeting),
                    "first result missing",
                )
                a = Counter(starts=1)
                if z["same"]:
                    require(
                        z["stop"] == prior["stop"]
                        and set(z) == {"key", "same", "stop"},
                        "duplicate visit",
                    )
                    visit = prior
                    require(
                        not (
                            meeting["status"] in ("team-at-post", "returned-cargo")
                            and meeting["post"] in ("back-with-report", "out-of-sight")
                            and all(v[1] > 0 and not v[2] for v in meeting["after"])
                        ),
                        "qualified party omitted",
                    )
                else:
                    m = z["meeting"]
                    visit = z["visit"]
                    require(
                        prior["stop"] == "no-full-meeting"
                        and visit["stop"] == z["stop"]
                        and s["q"]["mode"] != "split",
                        "double visit",
                    )
                    if m["status"] == "four-returned":
                        require(
                            meeting["status"] == "team-at-post"
                            and meeting["before"] == m["before"],
                            "wrong parent",
                        )
                        arrival(m, r, t, s, last)
                    else:
                        require(
                            m["status"] == "village-return"
                            and meeting["status"] == "returned-cargo"
                            and m["wagon"] == meeting["wagon"]
                            and m["steps"] == meeting["steps"],
                            "different wagon",
                        )
                        lodging = m["lodging"]
                        prev_end = next(
                            (e[1] for e in meeting["steps"] if e[2] == "completed"),
                            None,
                        )
                        if prev_end is None:
                            prev_end = max(u[0] for u in t["memo"] if u[1] == "rest")
                        require(
                            lodging["from"] >= max(prev_end + 57600, meeting["at"])
                            and m["at"] - 14400
                            == lodging["to"]
                            == lodging["from"] + 28800,
                            "early departure",
                        )
                        require(len(lodging["events"]) == 4, "lost companion")
                        for st, ed, (_, before, after, k) in zip(
                            meeting["after"], m["after"], lodging["events"], strict=True
                        ):
                            require(
                                st == before
                                and ed == after
                                and after[5:7] == before[5:7]
                                and after[3] == 1,
                                "unearned items",
                            )
                    trace = evidence(r, i, o, last, m, visit, actors)
                    a["newVisit"] = 1
                    a["newFight"] = trace["secondBattle"]
                    a["newWarning"] = trace["newReport"]
                    a["newHold"] = int(z["stop"] == "post-held")
                    a["noEntryAgain"] = int(z["stop"] == "back-with-report")
                    a["extraDead"] = trace["dead"]
                    a[t["mode"] + "Again"] = 1
                earlier = int(last["stop"] == "post-held")
                subsequent = int(visit["stop"] == "post-held")
                require(earlier + subsequent <= 1, "second credit")
                a["visited"] = int(
                    visit["stop"]
                    not in ("no-full-meeting", "kennel-out-of-view", "return-blocked")
                )
                a["priorHold"] = earlier
                a["rejoinedHold"] = int(prior["stop"] == "post-held")
                a["post"] = earlier + subsequent
                require(
                    a["post"] == a["priorHold"] + a["rejoinedHold"] + a["newHold"],
                    "bias from repeated accounting",
                )
                a["firstClear"] = int(last["stop"] in ("post-held", "tending"))
                a["firstLegal"] = int("entry" in o["result"])
                a["threatPassed"] = int(
                    a["firstClear"]
                    or subsequent
                    or visit["stop"] in ("cleared-return", "tending")
                )
                a["firstReady"] = int(
                    last["stop"] == "post-held"
                    and all(e["hp"] and not e["dead"] for e in last["final"])
                    and len(last["final"]) == 4
                )
                if visit["stop"] == "post-held" and all(
                    e["hp"] and not e["dead"] for e in visit["next"]["final"]
                ):
                    a["readyAgain"] += 1
                a["guardCount"] = int(len(t["crew"]) == 4)
                site = r["edition"], r["ruler"], r["role"]
                lanes[site] = a
                for wave in ("all", 1 + j // 286):
                    groups[flavor, *site, wave].update(a)
            for (v, g, k), c in lanes.items():
                if k != "Cleric":
                    continue
                other = lanes[v, g, "Ref"]
                for field in ("priorHold", "post", "threatPassed", "newHold"):
                    key = flavor, v, g, field
                    ties[key][str(c[field]) + str(other[field])] += 1
        require(
            digest(parts)
            == read(target / label / flavor / "complete.json")["signature"]
            and digest(old)
            == read(target / "revisit" / flavor / "complete.json")["signature"],
            "coverage change",
        )
        fixed[flavor] = digest(parts)
    result = dict(
        eligible=False,
        receipts=fixed,
        parent=digest(read(target / "revisit-report.json")),
        summary=[[*k, v] for k, v in groups.items()],
        pairs=[[*k, v] for k, v in ties.items()],
    )
    print(digest(result))
    for k, v in groups.items():
        if k[1:3] == ("XMM", "square") and k[-1] == "all":
            print(k, dict(v))
    (target / (label + "-report.json")).write_bytes(encode(result))


if __name__ == "__main__":
    compare(sys.argv[1])
