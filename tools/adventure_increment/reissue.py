"""Replay already signed DPR queries to reconstruct physical inputs. No speed claims."""

from pathlib import Path
import hashlib, json, os, sys
from unittest.mock import patch
from strength.damage import rebuild_worker as worker, sampler
from strength.damage.rebuild import verify
from strength.adventure.chain_catalog import require
from totals import rolls


def physical(job):
    from dpr.resource_matrix.subclasses.measure import dice_event
    from strength.damage import state_kernel

    obj = {**job, "turns": [[dice_event(e) for e in t] for t in job["turns"]]}
    require(not state_kernel.has(obj["turns"]), "separate state kernel")
    return obj


def stamp(job, n, seed):
    return hashlib.blake2b(
        f"{n}/{seed}/".encode()
        + json.dumps(job, sort_keys=True, separators=(",", ":")).encode(),
        digest_size=16,
    ).digest()


def run(shared, origin, dest):
    require(not dest.exists() and dest.resolve().is_relative_to("/tmp"), "scratch")
    dest.mkdir()
    manifest = json.loads((origin / "timed.json").read_bytes())
    require(
        manifest["certificate"] is None
        and manifest["identity"] == "Fighter/Champion/XPHB",
        "unexpected role",
    )
    os.environ.update(DND5R_DPR_SHARED=str(shared), DND5R_RESOURCE_ARCHIVES="0")
    raw = rolls(origin)
    lookup = {k: json.loads(v) for k, v in raw.items()}
    entries = {}
    batches = []

    def capture(self, jobs, samples, seed):
        keys = []
        for query in jobs:
            obj = physical(query)
            h = stamp(obj, samples, seed)
            keys.append(h)
            require(h in lookup, "new physical key")
            if h not in entries:
                entries[h] = (h.hex(), samples, seed, obj)
            else:
                require(entries[h][-1] == obj, "inconsistent key")
        batches.append(
            [
                self.context_label["profile"],
                self.context_label["lane"],
                samples,
                [h.hex() for h in keys],
            ]
        )
        return [lookup[k] for k in keys]

    with patch.object(sampler.Sampler, "numeric", capture):
        measured = worker.run(
            dest / "evidence",
            shared,
            identity=[manifest["identity"]],
            levels=[13],
            source_revision="v2.41.4",
        )
    receipt = verify(dest / "evidence", measured["edition"])
    require(
        receipt == manifest["verified"] and entries.keys() == lookup.keys(),
        "changed choices or address set",
    )
    with (dest / "work.jsonl").open("x", encoding="utf-8") as f:
        for item in entries.values():
            f.write(json.dumps(item, separators=(",", ":")) + "\n")
    (dest / "requests.json").write_text(json.dumps(batches))
    print(receipt["scope_values_sha256"], len(entries))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
