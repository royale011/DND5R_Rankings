"""Rebuild the paired CPU/GPU routing measurements. Do not infer device utilization."""

from pathlib import Path
import sys, json, lzma
from statistics import median

if __package__:
    from .report import verify, table, HOSTS
    from .placement import choose
else:
    from report import verify, table, HOSTS
    from placement import choose


def pack(root, out):
    records = {
        kind: {
            host: json.loads((root / f"short{kind}-{node}.json").read_bytes())
            for host, node in zip(HOSTS, ("flow", "pc"), strict=True)
        }
        for kind in ("D", "E")
    }
    raw = json.dumps(records, allow_nan=False, sort_keys=True, separators=(",", ":"))
    verify(
        all(
            k not in raw.lower()
            for k in ("/home/", "/tmp/", "homebrew", "users/", "ssh_", "nero-")
        ),
        "unexpected local data",
    )
    with (out / "joint.json.xz").open("xb") as f:
        f.write(lzma.compress(raw.encode("ascii")))


def ms(v):
    return round(v / 1e6, 5)


def analyze(folder, dest):
    results = json.loads(lzma.decompress((folder / "joint.json.xz").read_bytes()))
    data = []
    picks = []
    for label in ("D", "E"):
        hostset = results[label]
        a, b = [hostset[h] for h in HOSTS]
        verify(
            all(
                a[k] == b[k] for k in ("tasks", "proof", "kernel", "hashes", "columns")
            ),
            "different workload",
        )
        merged = label == "E"
        for host, doc in hostset.items():
            other = results["D"][host]
            verify(
                not doc["rankEligible"]
                and doc["clock"] == "ns"
                and doc["devices"] == other["devices"]
                and doc["kernel"] == other["kernel"],
                "changed device",
            )
            records = [dict(zip(doc["columns"], x, strict=True)) for x in doc["rows"]]
            verify(len(records) == 64 * len(doc["tasks"]), "incomplete experiment")
            for task, meta in doc["tasks"].items():
                base = task[:-1] if merged else task
                verify(
                    doc["proof"][task] == other["proof"][base]
                    and meta == other["tasks"][base],
                    "different request order",
                )
                h = int(task[-1]) if merged else 1
                s = 8 if merged else 1
                matching = [x for x in records if x["job"] == task]
                arms = {}
                policy = {}
                for row in matching:
                    verify(
                        row["cpuN"] + row["gpuN"] == meta["groups"]
                        and row["cpuHeavy"] + row["gpuHeavy"] == meta["heavy"],
                        "lost task",
                    )
                    for dev in ("cpu", "gpu"):
                        verify(
                            0 <= row[dev + "Heavy"] <= row[dev + "N"]
                            and row[dev + "Heavy"] % h == 0
                            and (row[dev + "N"] - row[dev + "Heavy"]) % s == 0
                            and 0
                            <= row[dev + "Busy"]
                            <= row[dev + "Finish"]
                            <= row["wall"],
                            "wrong allocation",
                        )
                    row["verified"] = True
                    tag = row["policy"] + "-" + row["setting"]
                    policy[tag] = (row["policy"], row["setting"])
                    arms.setdefault(tag, []).append(row)
                verify(
                    len(arms) == 8
                    and all(
                        [x["round"] for x in rows] == list(range(8))
                        for rows in arms.values()
                    ),
                    "missing round",
                )

                def mid(k, part):
                    return ms(median(v["wall"] for v in arms[k][part]))

                train = slice(4)
                test = slice(4, 8)
                single = min(("cpu-all", "gpu-all"), key=lambda k: mid(k, train))
                winner = min(arms, key=lambda k: mid(k, train))
                chosen, why = choose(arms, single, "wall")
                # A different driver loop on an idle CPU is not proof that
                # simultaneous CPU+GPU computation helped.
                if chosen != single and all(
                    not r["cpuN"] or not r["gpuN"] for r in arms[chosen]
                ):
                    chosen = single
                    why = "single-lane"
                picks.append(
                    dict(
                        host=host,
                        test=task,
                        single=single,
                        candidate=winner,
                        trainingMS=mid(winner, train),
                        checkMS=mid(winner, test),
                        singleTrainingMS=mid(single, train),
                        singleCheckMS=mid(single, test),
                        pick=chosen,
                        reason=why,
                        rankEligible=False,
                    )
                )
                for k, g in sorted(arms.items()):
                    name, setting = policy[k]

                    def stat(f):
                        return ms(median(f(v) for v in g))

                    data.append(
                        dict(
                            host=host,
                            test=task,
                            queue=base,
                            heavyTogether=h,
                            smallTogether=s,
                            mode=name,
                            affinity=setting,
                            cpuThreads=doc["cores"] - int(setting == "reserve")
                            if any(v["cpuN"] for v in g)
                            else 0,
                            cpuHeavy=median(v["cpuHeavy"] for v in g),
                            cpuSmall=median(v["cpuN"] - v["cpuHeavy"] for v in g),
                            gpuHeavy=median(v["gpuHeavy"] for v in g),
                            gpuSmall=median(v["gpuN"] - v["gpuHeavy"] for v in g),
                            firstMS=stat(
                                lambda v: min(
                                    x for x in (v["cpuFirst"], v["gpuFirst"]) if x
                                )
                            ),
                            wallMS=stat(lambda v: v["wall"]),
                            cpuActiveMS=stat(lambda v: v["cpuBusy"]),
                            gpuPathMS=stat(lambda v: v["gpuBusy"]),
                            assignmentMS=stat(
                                lambda v: v["cpuAssign"] + v["gpuAssign"]
                            ),
                            finalGapMS=stat(
                                lambda v: abs(v["cpuFinish"] - v["gpuFinish"])
                            )
                            if all(v["cpuN"] and v["gpuN"] for v in g)
                            else None,
                            rankEligible=False,
                        )
                    )
    dest.mkdir(parents=True, exist_ok=True)
    table(dest / "joint.csv", data)
    table(dest / "recheck.csv", picks)


if __name__ == "__main__":
    analyze(*map(Path, sys.argv[1:3]))
