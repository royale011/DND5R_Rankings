"""Reconstruct the extra deployment and deliberately rejected output without a GPU."""

from pathlib import Path
import sys, lzma
from strength.adventure.validation import encode
from strength.adventure.chain_catalog import require

if __package__:
    from .outcomes import table, xz, B, boot_rows, load
    from .dispatch_ready import from_record
    from .supervisor import Supervisor
else:
    from outcomes import table, xz, B, boot_rows, load
    from dispatch_ready import from_record
    from supervisor import Supervisor


def capture(root, dest):
    records = dict(
        zip(
            B,
            [load(root / (x + ".json")) for x in ("auto-flow", "vaultjob-pc")],
            strict=True,
        )
    )
    raw = encode(records)
    require(
        all(
            k not in raw.lower()
            for k in (b"/tmp/", b"nero-", b"users/", b"/home/", b"homebrew", b"ssh_")
        ),
        "local identifiers",
    )
    (dest / "active.json.xz").write_bytes(lzma.compress(raw))


def report(folder, dest):
    prior = xz(folder / "timings.json.xz")["boot"]
    _, fingerprints = boot_rows(prior)
    live = xz(folder / "active.json.xz")
    require(live[B[0]]["hashes"] == live[B[1]]["hashes"], "changed revision")
    fresh = prior["followup"]
    data = []
    rollout = []
    for host, backend in zip(B, ("amd", "nvidia"), strict=True):
        old = fresh[host]
        new = live[host]
        require(
            all(
                new[k] == old[k]
                for k in ("devices", "kernel", "compiler", "cores", "platform")
            ),
            "not the same node",
        )
        require(
            not new["rankEligible"] and len(new["rows"]) == 6, "deployment boundary"
        )
        profile = from_record(
            [dict(backend=backend, **old)], backend, new["cores"], new["kernel"]
        )
        trial = Supervisor(profile)
        tasks = new["rows"][:4]
        require([v["count"] for v in tasks] == [32, 256, 1024, 2048], "replay counts")
        for v in tasks:
            q = v["count"]
            require(
                v["mode"] == profile.choose(new["kernel"], q)
                and v["variant"] == "auto"
                and not v["fault"]
                and v["proof"] == fingerprints[q]
                and v["cpu"] + v["gpu"] == q
                and not v["discarded"]
                and not v["retried"]
                and v["first"]
                <= v["last"]
                <= v["total"]
                <= v["verified"]
                <= v["outer"],
                "unverified handoff",
            )
            # The physical run used the initial policy. This is a post-hoc
            # replay of when the shared clock should be invalidated.
            replay = "cpu" if trial.invalidated else v["mode"]
            stale = trial.assess(new["kernel"], v)
            data.append(
                dict(
                    host=host,
                    batches=q,
                    actual=v["mode"],
                    before=v["cpuBefore"],
                    remaining=v["remaining"],
                    cpu=v["cpu"],
                    gpu=v["gpu"],
                    firstMS=round(v["first"] / 1e6, 4),
                    qualifiedMS=round(v["qualified"] / 1e6, 4)
                    if v["qualified"] is not None
                    else None,
                    verifiedMS=round(v["verified"] / 1e6, 4),
                    subsequentPolicy=replay,
                    invalidated=stale,
                    rankEligible=False,
                )
            )
        a, b = new["rows"][4:]
        require(
            a["variant"] == "cpu"
            and b["variant"] == "reject"
            and a["proof"] == b["proof"]
            and b["count"] == 8
            and b["fault"] == "InvalidResult"
            and (b["cpu"], b["gpu"], b["attempted"], b["retried"], b["discarded"])
            == (8, 0, 4, 8, 3)
            and b["replayed"] == list(range(8))
            and b["first"] >= b["closed"],
            "partial device results leaked",
        )
        rollout.append(b["proof"])
    require(len(set(rollout)) == 1, "wrong fallback order")
    dest.mkdir(exist_ok=True, parents=True)
    table(dest / "active.csv", data)


if __name__ == "__main__":
    if sys.argv[1] == "capture":
        capture(*map(Path, sys.argv[2:4]))
    else:
        report(*map(Path, sys.argv[1:3]))
