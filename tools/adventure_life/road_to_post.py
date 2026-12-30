"""Keep a single departure denominator through cart delivery, H2 and the second handoff."""

import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.grid_policy import MODES, choose

from meet_check import verify
from post_verify import digest, encode, read, require, rows, stamp
from road_care_check import signed, visit


def facts(r, d, prior, s, post, case, meeting, policy):
    c = visit(r, policy)
    q = s["q"]
    t = prior
    h = c["cleared"]
    require(
        (q["index"], q["role"], q["grid"], q["book"])
        == (r["index"], r["role"], r["ruler"], r["edition"])
        and case["key"][:3] == [r["index"], case["key"][1], r["seed"]]
        and case["key"][-1] == stamp(post)
        and case["key"][3:6] == [r["role"], r["ruler"], r["edition"]],
        "mixed departure",
    )
    first = signed(r, s, d)
    proof = verify(meeting, r, t, s, case)
    paid = proof["signed"]
    mode = q["mode"]
    c.update(
        {
            mode: 1,
            "first": int(first),
            "signed": paid,
            "later": int(proof["returned-cargo"]),
            "missingCargo": 1 - paid,
            "tetheredOpen": int(h and not paid),
            "crew3": int(len(t["crew"]) == 3),
            "metAgain": int(meeting["status"] == "whole-reunion"),
            "wholeReturn": int(
                meeting["status"] == "returned-cargo"
                and len(meeting["wagon"]["team"]) == 4
            ),
        }
    )
    require(paid == int(first) + c["later"] <= 1 and paid <= h, "duplicate cart")
    held = case["stop"]
    c["endpoint-" + held] += 1
    c["missing-" + mode + "-" + held] += int(not paid)
    active = post["result"]["stop"] == "turn-two"
    c["engaged"] += int(active)
    if not active:
        require(
            "history" not in case
            and held
            in (
                "back-with-report",
                "cord-not-certified",
                "cord-still-taut",
                "pit-death",
                "after-drop",
                "needs-pit-care",
            ),
            "unknown non-contact",
        )
        return c
    hero = f"seat{r['slot']}"
    crew = set(t["crew"])
    require(
        {x["id"] for x in case["initial"]} == crew and t["driver"] not in crew,
        "missing helper",
    )
    c["atScene"] += int(hero in crew)
    fallen = set()
    healed = []
    for _, who, act, a in post["result"].get("logs", []):
        if act == "attack" and a[0] in crew and a[9] > 0 and a[10] == 0:
            fallen.add(a[0])
        elif act == "healed":
            healed.append((who, a[0]))
    for _, _, who, act, *args in case["history"]:
        if act == "incoming" and args[12] > 0 and args[13] == 0:
            fallen.add(args[0])
        if act == "heal":
            healed.append((who, args[0]))
    require(
        fallen <= crew and all(by in crew and target in crew for by, target in healed),
        "external healer",
    )
    c["downAtPost"] += int(bool(fallen))
    c["partnerAtPost"] += int(any(f != hero for f in fallen))
    c["heroAtPost"] += int(hero in fallen)
    c["exposedNoFall"] += int(not fallen)
    c["downAndDelivered"] += int(bool(fallen) and bool(paid))
    c["healedAtPost"] += len(healed)
    c["heroHealed"] += sum(by == hero for by, z in healed)
    c["healedOnlyByOthers"] += int(bool(healed) and all(by != hero for by, z in healed))
    c["deadHere"] += sum(f["dead"] for f in case["final"])
    c["lossHere"] += int(any(f["dead"] for f in case["final"]))
    return c


def run(base, new, dest):
    snapshots = [base, new]
    ledger = defaultdict(Counter)
    pairs = defaultdict(Counter)
    between = defaultdict(Counter)
    causes = defaultdict(Counter)
    faults = {}
    anchors = {}
    openings = read(base / "full-queue.json")["openings"]
    checked = {}
    for root, policy in zip(snapshots, ("historical", "next"), strict=True):
        require(
            read(root / "full-queue.json")["openings"] == openings, "changed cohort"
        )
        control = read(root / "watch-results/return-one-report.json")
        require(not control["eligible"], "unexpected eligibility")
        anchors[policy] = [read(root / "road.json")["receipts"], digest(control)]
    med = read(new.parent / "road-care-next.json")
    require(
        med["old"] == anchors["historical"][0]
        and med["observed"] == anchors["next"][0]
        and med["primary"] == "square"
        and not med["quarantined"],
        "unreviewed treatment",
    )
    for style in ("ranged", "close"):
        signatures = defaultdict(list)
        source = {}
        for j, (seed, slots, partners) in enumerate(openings):
            frame = {}
            for root, name in zip(snapshots, ("historical", "next"), strict=True):
                folder = (
                    root if style == "ranged" else root / "history-first/near-travel"
                )
                posts = root / "watch-results"
                frame[name] = {
                    "r": rows(folder, "road-2", j)["rows"],
                    "d": rows(folder, "crossing-2", j),
                    "t": rows(folder, "to-entrance-3", j),
                    "s": rows(folder, "intake-2", j),
                }
                for k in ("expiry", "travel", "return-one"):
                    pack = rows(posts / k, style, j)
                    frame[name][k] = pack
                    signatures[name, k].append([j, digest(pack)])
                require(
                    all(len(p) == 8 for p in frame[name].values()), "incomplete group"
                )
                if j == 0:
                    source[name] = posts
            group = {m: {} for m in MODES}
            statistics = {}
            for i, x in enumerate(frame["historical"]["r"]):
                group[x["ruler"]][x["edition"], x["role"]] = i

            def audit(
                mode,
                key,
                i,
                frame=frame,
                slots=slots,
                j=j,
                style=style,
                statistics=statistics,
                seed=seed,
                partners=partners,
            ):
                for name, f in frame.items():
                    r = f["r"][i]
                    require(
                        r["seed"] == seed
                        and r["index"] == j
                        and slots[r["slot"]] == 0
                        and (r["edition"], r["role"]) == key
                        and r["ruler"] == mode
                        and [x.split(":")[0] for x in r["picks"]]
                        == [partners[q - 1] if q else key[1] for q in slots]
                        and f["travel"][i]["key"][1] == i,
                        "other team",
                    )
                    try:
                        v = facts(
                            *(
                                f[k][i]
                                for k in (
                                    "r",
                                    "d",
                                    "t",
                                    "s",
                                    "expiry",
                                    "travel",
                                    "return-one",
                                )
                            ),
                            name,
                        )
                    except Exception:
                        print(style, name, j, i, flush=True)
                        raise
                    statistics[name, mode, *key] = v
                    for wave in ("all", 1 + j // 286):
                        ledger[style, name, mode, *key, wave].update(v)
                old, new = (statistics[n, mode, *key] for n in ("historical", "next"))
                if not new["acted"]:
                    require(
                        old == new - Counter(considered=new["considered"]),
                        "different totals without treatment",
                    )
                for wave in ("all", 1 + j // 286):
                    lane = between[style, mode, *key, wave]
                    for k in (
                        "first",
                        "signed",
                        "cleared",
                        "downAtPost",
                        "lossHere",
                        "engaged",
                        "metAgain",
                        "endpoint-wolf-released",
                    ):
                        lane[k + "-" + str(old[k]) + str(new[k])] += 1
                    if old["first"] and not new["first"]:
                        lane[
                            "lostThenSigned"
                            if new["later"]
                            else "lostToRobbery"
                            if new["robbed"]
                            else "lostStillOpen"
                        ] += 1
                    if new["first"] and not old["first"]:
                        lane[
                            "oldLater"
                            if old["later"]
                            else "oldRobbed"
                            if old["robbed"]
                            else "oldOpen"
                        ] += 1
                    if old["downAtPost"] and not new["downAtPost"]:
                        lane[
                            "absent"
                            if not new["engaged"]
                            else "newCrew"
                            if old["crew3"] != new["crew3"]
                            else "bothPresent"
                        ] += 1

            marker = choose(group, audit)
            if marker["quarantined"]:
                faults[style + "-" + str(j)] = marker["quarantined"]
                continue
            for rule in MODES:
                for book in ("XMM", "MM"):
                    for name in frame:
                        a, b = [
                            statistics[name, rule, book, k] for k in ("Cleric", "Ref")
                        ]
                        for field in (
                            "ko",
                            "cleared",
                            "first",
                            "signed",
                            "engaged",
                            "downAtPost",
                            "endpoint-post-held",
                            "lossHere",
                            "metAgain",
                        ):
                            pairs[style, name, rule, book, field][
                                str(a[field]) + str(b[field])
                            ] += 1
                        p = causes[style, name, rule, book]
                        for personal, other, k in ((a, b, "hero"), (b, a, "peer")):
                            if personal["signed"] and not other["signed"]:
                                p[k + "Only"] += 1
                                p[
                                    k
                                    + (
                                        "OtherRobbed"
                                        if other["robbed"]
                                        else "OtherTethered"
                                    )
                                ] += 1
                            if personal["downAtPost"] and not other["downAtPost"]:
                                p[k + "OnlyDown"] += 1
                                p[
                                    k
                                    + (
                                        "NoExposure"
                                        if not other["engaged"]
                                        else "DifferentCrew"
                                        if personal["crew3"] != other["crew3"]
                                        else "SameSize"
                                    )
                                ] += 1
        for (name, k), items in signatures.items():
            report = read(
                source[name] / (k + ("" if k == "expiry" else "-report") + ".json")
            )
            proof = report[
                {"expiry": "methods", "travel": "source", "return-one": "receipts"}[k]
            ][style]
            require(digest(items) == proof, "untrusted post")
            checked[style + "-" + name + "-" + k] = proof
    for key, z in ledger.items():
        require(
            z["starts"]
            == z["cleared"] + z["robbed"]
            == z["signed"] + z["robbed"] + z["tetheredOpen"]
            and z["downAtPost"] + z["exposedNoFall"] == z["engaged"],
            "unknown population",
        )
        if key[0] == "ranged" and key[2:4] == ("square", "XMM") and key[-1] == "all":
            print(
                key,
                [
                    z[q]
                    for q in (
                        "cleared",
                        "first",
                        "later",
                        "signed",
                        "tetheredOpen",
                        "engaged",
                        "downAtPost",
                        "lossHere",
                        "metAgain",
                    )
                ],
            )
    result = dict(
        eligible=False,
        primary="alternating" if faults else "square",
        quarantined=faults,
        anchors=anchors,
        witness=checked,
        summaries=[[*k, v] for k, v in ledger.items()],
        pairs=[[*k, v] for k, v in pairs.items()],
        changes=[[*k, v] for k, v in between.items()],
        origin=[[*k, v] for k, v in causes.items()],
    )
    with dest.open("xb") as out:
        out.write(encode(result))
    print(digest(result))


if __name__ == "__main__":
    run(Path(os.environ["LIFE_ROAD_BASE"]), Path(os.environ["LC"]), Path(sys.argv[1]))
