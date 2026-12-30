"""Ordinary mixed substitute, stopping at the first sapphire. No invented courier."""

import argparse
from pathlib import Path

from . import tabletop_cases as cases
from . import tabletop_edition as edition
from . import tabletop_run as run
from .aid_edition import seal
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .tabletop_source import inputs
from .validation import digest, encode, verify_bundle


def files(raw):
    edition.assemble(raw, "bard")
    key = "cove_west_run.mjs"
    text = raw[key].decode()
    require(text.count("  const released=team(s);") == 1, "missing gate")
    raw[key] = (
        text[: text.index("  const released=team(s);")]
        + """
  const released=team(s);
  console.log(JSON.stringify({seed:world.seed,first,released,final:released,route:null,escape:null}));
}
"""
    ).encode()
    return raw


def fingerprint():
    return {
        "phase": "mixed-ordinary-first",
        "upstream": digest(cases.fingerprint("bard")),
        "file": sha(Path(__file__).read_bytes()),
    }


def manifest(before):
    return {**before, **{k: sha(v) for k, v in files(inputs("bard")).items()}}


def schedule():
    for (m, _, native, g), h in zip(
        cases.trials.crew.schedule(), cases.parent()["plan"][1], strict=True
    ):
        require(h[0] == m and h[2] == native, "wrong cohort")
        keys = ("mixed", "Ref", "plain")
        tasks = [
            (
                "Ref",
                "plain",
                "standard",
                "mixed",
                "gate",
                cases.template("scout", g[0][-1], *keys, seed, "standard"),
            )
            for seed in cases.seeds()
        ]
        yield m, h[3], native, tasks


def collect(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not out.exists(),
        "fresh external destination required",
    )
    out.mkdir()
    write(out / "plan.json", encode(fingerprint()))
    results = []
    for m, uid, native, group in schedule():
        run.clone(src, out, native)
        before = verify_bundle(src / uid, uid)
        engine = seal(out, files({k: (src / uid / k).read_bytes() for k in before}))
        require(engine.name == digest(manifest(before)), "mismatched control")
        pairs = []
        for i in range(0, len(group), run.STRIDE):
            q = [j[-1] for j in group[i : i + run.STRIDE]]
            r = run.jobs(engine, q, workers)
            pairs.append([digest(q), digest(r)])
            write(out / f"{engine.name}-{i}.json", encode([*pairs[-1], r]))
            print(m, i + len(q), len(group), flush=True)
        results.append([m, uid, native, engine.name, pairs])
    write(out / "complete.json", encode([digest(fingerprint()), results]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    arg = p.parse_args()
    collect(arg.src.resolve(), arg.out.resolve(), arg.workers)
