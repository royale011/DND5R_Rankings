"""Tabulate individual, ready-only, joined and delayed queues. No production routing."""

from pathlib import Path
import sys, lzma, json, math
from statistics import median

if __package__:
    from .report import verify, table, HOSTS
    from .short_queue import select_window
else:
    from report import verify, table, HOSTS
    from short_queue import select_window


def pack(src, dst):
    data = {
        part: {
            k: json.loads((src / f"short{part}-{host}.json").read_bytes())
            for k, host in zip(HOSTS, ("flow", "pc"), strict=True)
        }
        for part in "ABC"
    }
    raw = json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))
    verify(
        all(
            v not in raw.lower()
            for v in ("/tmp/", "/home/", "users/", "homebrew", "nero-", "ssh_")
        ),
        "local content",
    )
    with (dst / "short.json.xz").open("xb") as f:
        f.write(lzma.compress(raw.encode("ascii")))


def ms(v):
    return round(v / 1e6, 5)


def both(data, group):
    a, b = [data[group][k] for k in HOSTS]
    keys = ["hashes", "kernel", dict(A="groups", B="proof", C="answers")[group]]
    verify(all(a[x] == b[x] for x in keys), "different inputs or numerical results")
    for key, r in data[group].items():
        verify(
            r["clock"] == "ns" and not r["rankEligible"] and r["chosen"] is not None,
            "invalid measurements",
        )
        verify(
            r["devices"] == data["A"][key]["devices"]
            and r["kernel"] == data["A"][key]["kernel"]
            and r["cores"] == data["A"][key]["cores"],
            "recheck device",
        )
        yield key, r


def scopes(data):
    out = []
    for host, r in both(data, "A"):
        verify(len(r["rows"]) == 560 and len(r["groups"]) == 12, "task count")
        records = [dict(zip(r["columns"], v, strict=True)) for v in r["rows"]]
        for q in r["groups"]:
            tag = q["tag"]
            for dev in ("cpu", "gpu"):
                x = [t for t in records if t["device"] == dev and t["tag"] == tag]
                by = {
                    k: [v for v in x if v["method"] == k]
                    for k in sorted({v["method"] for v in x})
                }
                decision = select_window(by) if tag.startswith("spaced") else ""
                for arm, g in by.items():
                    verify(
                        [v["round"] for v in g] == list(range(8))
                        and all(
                            0 < v["peak"] <= 64 << 20
                            and 0 < v["waves"] <= v["calls"] <= q["requestCount"]
                            and v["first"] <= v["total"]
                            and 0 < v["p50"] <= v["p95"] <= v["worst"] <= v["total"]
                            and sum(
                                v[k]
                                for k in (
                                    "pack",
                                    "compute",
                                    "verify",
                                    "control",
                                    "idle",
                                )
                            )
                            <= v["total"]
                            for v in g
                        ),
                        "time lost or missing requests",
                    )
                    if tag == "mixed":
                        verify(
                            all(
                                v["calls"]
                                == {"ready": 5, "stitched": 1, "single": 276}[arm]
                                for v in g
                            ),
                            "wrong seed groups",
                        )
                    if tag == "families" and arm != "single":
                        verify(all(v["calls"] == 3 for v in g), "mixed physics")
                    out.append(
                        dict(
                            host=host,
                            tag=tag,
                            jobs=q["jobs"],
                            requests=q["requestCount"],
                            gapUS=q["spacingUS"],
                            engine=dev,
                            policy=arm,
                            medianCalls=median(v["calls"] for v in g),
                            **{
                                k + "MS": ms(median(v[k] for v in g))
                                for k in (
                                    "total",
                                    "control",
                                    "pack",
                                    "compute",
                                    "verify",
                                    "first",
                                    "p50",
                                    "p95",
                                    "worst",
                                    "idle",
                                )
                            },
                            maxBytes=max(v["peak"] for v in g),
                            arrivalChoice=decision,
                            rankEligible=False,
                        )
                    )
    return out


def seeds(data):
    out = []
    for host, d in both(data, "B"):
        records = [dict(zip(d["columns"], a, strict=True)) for a in d["rows"]]
        verify(
            len(records) == 192 and sum(v["count"] for v in d["proof"].values()) == 150,
            "missing jobs",
        )
        for label, row in d["proof"].items():
            for engine in ("cpu", "gpu"):
                for mode in ("single", "batch"):
                    for temp in ("new", "repeat"):
                        group = [
                            x
                            for x in records
                            if (x["tag"], x["device"], x["method"], x["state"])
                            == (label, engine, mode, temp)
                        ]
                        verify(
                            [v["round"] for v in group] == list(range(8))
                            and all(
                                r["total"] == r["pack"] + r["compute"] + r["verify"]
                                for r in group
                            ),
                            "invalid seed trial",
                        )
                        out.append(
                            dict(
                                host=host,
                                tag=label,
                                jobs=row["count"],
                                trials=row["trials"],
                                engine=engine,
                                method=mode,
                                state=temp,
                                **{
                                    k + "MS": ms(median(v[k] for v in group))
                                    for k in ("total", "pack", "compute", "verify")
                                },
                                rankEligible=False,
                            )
                        )
    return out


def warm(data):
    out = []
    timeline = []
    for host, d in both(data, "C"):
        verify(
            d["negative"] == 4
            and len(d["answers"]) == 4
            and len(d["comparison"]) == 72
            and d["count"] == 73
            and d["trials"] == 8192,
            "template controls",
        )
        for who in ("cpu", "gpu"):
            for method in ("pack", "template", "lead"):
                g = [x for x in d["comparison"] if x[1:3] == [who, method]]
                verify(
                    [x[0] for x in g] == list(range(12))
                    and all(v[3] >= v[4] > 0 for v in g),
                    "bad preview",
                )
                out.append(
                    dict(
                        host=host,
                        device=who,
                        mode=method,
                        medianMS=ms(median(v[3] for v in g)),
                        firstMS=ms(median(v[4] for v in g)),
                        rankEligible=False,
                    )
                )
        ns = {}
        for who in ("cpu", "gpu"):
            vals = [x for x in d["periods"] if x[1] == who]
            verify(
                [x[0] for x in vals] == list(range(16))
                and all(x[3] >= x[4] + x[5] > 0 for x in vals),
                "missing sustained section",
            )
            ns[who] = sum(x[3] for x in vals)
        cold = d["enumerate"] + d["initialize"] + d["firstGpu"]
        diff = (ns["cpu"] - ns["gpu"]) / 1024
        timeline.append(
            dict(
                host=host,
                batches=1024,
                totalRequests=73 * 1024,
                setupCPUms=ms(d["cpuPreparation"]),
                templatesMS=ms(d["templates"]),
                startGpuMS=ms(cold),
                warmCpuMS=ms(ns["cpu"]),
                warmGpuMS=ms(ns["gpu"]),
                withGpuStartMS=ms(ns["gpu"] + cold),
                equalBatches=math.ceil(cold / diff) if diff > 0 else None,
                tenPercentBatches=math.floor(
                    cold / ((0.9 * ns["cpu"] - ns["gpu"]) / 1024)
                )
                + 1
                if 0.9 * ns["cpu"] > ns["gpu"]
                else None,
                rankEligible=False,
            )
        )
    return out, timeline


def analyze(folder, target):
    data = json.loads(lzma.decompress((folder / "short.json.xz").read_bytes()))
    target.mkdir(exist_ok=True, parents=True)
    summary, timeline = warm(data)
    for name, rows in [
        ("requests", scopes(data)),
        ("independent", seeds(data)),
        ("templates", summary),
        ("session", timeline),
    ]:
        table(target / (name + ".csv"), rows)


if __name__ == "__main__":
    analyze(*map(Path, sys.argv[1:3]))
