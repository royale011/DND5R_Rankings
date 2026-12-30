"""Record real prepared spells and declared gaps for each party before the first order."""

import sys
import time
from pathlib import Path

import batch
import exercise as e
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs


def representatives(day, slot):
    count = 6 if day == "3A" else 4
    return [(i, i if slot >= 96 else 0, i, 0) for i in range(count)]


def run(f, src, dest, reference=None):
    batch.check(dest)
    dest.mkdir()
    index = play.read(f / "catalog.json")
    spec = play.read(src / "setup.json")
    jobs = []
    compressed = reference is not None
    for k, (day, slot) in enumerate(
        [("2A", 0), ("2A", 48), ("2A", 96), ("2A", 144), ("3A", 500)]
    ):
        row = index[slot]
        path = src / spec["units"][row["unit"]]
        verify_bundle(path, path.name)
        driver = (src / (day + ".mjs")).read_text()
        group = []
        for card in (
            representatives(day, slot) if compressed else batch.hands(day, slot)
        ):
            cfg = e.config(
                row,
                slot,
                card,
                "team" if day == "3A" else "brief",
                dest / (batch.key(slot, card) + ".gz"),
                path,
            )
            group.append([cfg] if day == "3A" else cfg)
        if day == "2A":
            driver = e.edit(
                driver,
                "  const early=playGiants(h,{until:q.until});",
                """  const {data}=await load('adventure/giants_turns');
  return [seat.witness(h.party),h.party.actors.map(m=>[m.id,JSON.stringify(m.sourceInventory.filter(g=>g.resource&&!Object.hasOwn(data.spells,g.resource)&&g.resource!=='Command').map(g=>g.resource))])];
  const early=playGiants(h,{until:q.until});""",
            )
            driver = e.edit(
                driver,
                "send(file,seat.town({q,record,journal:delta.close()},policy));",
                "send(file,record);",
            )
        else:
            driver = (
                driver[: driver.index("const decision=delta.post")]
                + """
const {executionCoverageFor}=await load('steading_turns');
send(job.file,[seat.witness(t.party),t.party.actors.map(m=>[m.id,JSON.stringify(executionCoverageFor(m).unboundPrepared.map(g=>g.resource))])]);
}
"""
            )
        runner = dest / f"probe-{k}.mjs"
        runner.write_text(driver)
        argv = ["node", "--v8-pool-size=1", str(runner), str(path)]
        if day == "2A":
            argv.append("2A")
        for j in range(0, len(group), 80):
            jobs.append(
                Job(
                    f"{k}-{j}",
                    [*argv, encode(group[j : j + 80]).decode()],
                    env={
                        "DRAW_RULE": "separate",
                        "DRAW_CHECK": "clean",
                        "CARE_SCOPE": "reach",
                        "VERIFY_TERRAIN": "no",
                        "UV_THREADPOOL_SIZE": "1",
                    },
                    timeout=300,
                )
            )
    t = time.perf_counter()
    for j in run_jobs(jobs, 2):
        require(
            not j.exitcode and not j.timed_out and not j.error,
            (j.key, j.stderr.decode()[-920:]),
        )
    elapsed = time.perf_counter() - t
    owners = {}
    entries = {}
    for slot in (0, 48, 96, 144, 500):
        day = "2A" if slot < 500 else "3A"
        for card in (
            representatives(day, slot) if compressed else batch.hands(day, slot)
        ):
            k = batch.key(slot, card)
            people, spells = play.data(dest / (k + ".gz"))
            row = []
            for a, (h, declared) in enumerate(zip(people, spells, strict=True)):
                name = digest([h[:3], declared])
                require(h[0] == declared[0], "wrong actor")
                owners[name] = [h[:3], declared]
                row.append(name)
            entries[k] = row
    if compressed:
        require(len(entries) == 22, "lost a starting selection")
        for slot in (0, 48, 96, 144, 500):
            day = "2A" if slot < 500 else "3A"
            refs = [entries[batch.key(slot, k)] for k in representatives(day, slot)]
            for hand in batch.hands(day, slot):
                entries[batch.key(slot, hand)] = [
                    refs[h][i] for i, h in enumerate(hand)
                ]
        original = play.read(reference / "manifest.json")
        require(
            original["people"] == owners and original["entries"] == entries,
            "party-dependent preparation, keep independent inputs",
        )
    require(len(entries) == 376, "incomplete hand list")
    (dest / "manifest.json").write_bytes(
        encode(
            {
                "people": owners,
                "entries": entries,
                "elapsed": elapsed,
                "rankEligible": False,
            }
        )
    )
    print("openings", len(entries), len(owners), elapsed, flush=True)


def own(manifest, i, card):
    k = batch.key((i // 48) * 48 if i < 192 else 500, card)
    return [manifest["people"][key] for key in manifest["entries"][k]]


def expand(members, people, labels):
    # Retain all personal attribution and each profile's own non-numeric notes.
    identities = []
    by = {}
    for (who, declared), prior in zip(members, people, strict=True):
        require(who[:2] == prior[:2] and who[0] == declared[0], "identity transition")
        identities.append([*who, *prior[3:]])
        by[who[0]] = declared[1]
    require(all(len(q) == 1 for _, q in labels), "changed preparations mid-scene")
    return identities, [[person, [by[person]]] for person, _ in labels]


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
