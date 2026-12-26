"""An acknowledged signal continues even if the last conscious PC drops."""

import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import responder_reserve as reserve
from . import responder_verify as check
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

exact = reserve.exact


def pending(x):
    msg = check.wave(x).get("reporter") or {}
    return bool((msg.get("to") and not msg.get("water")) or (msg and not msg.get("delivered")))


def groups(root):
    cases = defaultdict(list)

    def collect(data, s, special):
        for x in data:
            if not pending(x):
                continue
            q = x["q"]
            parent = "faces" if "d4" in q else "aid"
            level = "main" if s == "full" else str(q["level"])
            cases["reserve" if special else "initial", parent, level].append(x)

    for p, b, s in exact.groups():
        if b != "report":
            continue
        for c in reserve.run.CASES:
            for r in reserve.run.RULES:
                collect(exact.prior(root, f"{b}-{p}-{c}-{s}-{r}"), s, False)
        collect(exact.results(root / "faces", p, b, s), s, False)
    for tag, s, code, qs in reserve.tasks(root):
        if tag.startswith("report-"):
            collect(load(root / "reserve", tag), s, True)
    return cases


def binding(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(exist_ok=True, parents=True)
    codes = {}
    for origin, group, level in groups(root):
        name = origin + "-" + group + "-" + level
        folder0, level0 = ("reserve", group + "-" + level) if origin == "reserve" else (group, level)
        source = root / folder0
        files = opened(source / "programs" / load(source, "links")[level0])
        reserve.run.k.p.I.trial.ed.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "      if(!up().length){\n        if(crew.every",
                    """      const message=relief.reporter;
      if(message&&(!message.delivered||message.to&&!message.water))return;
      if(!up().length){
        if(crew.every""",
                )
            ],
        )
        codes[name] = seal(folder, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed continuation")
    return codes


def compare(before, after):
    log = check.op(before)["log"]
    require(
        pending(before)
        and not pending(after)
        and before["q"] == after["q"]
        and log[-1]["reason"] == "down"
        and check.op(after)["log"][: len(log) - 1] == log[:-1]
        and before["cargo"] == after["cargo"]
        and after["cut"] > before["cut"],
        "changed before signal",
    )
    require(
        len([e for e in check.op(after)["log"] if e["type"] == "water"]) == 1, "signal must resolve only once"
    )


def play(root, n):
    out = root / "tail"
    require(1 <= n <= 16, "physical")
    codes = binding(root, out)
    for key, rows in groups(root).items():
        name = "-".join(key)
        folder = out / "programs" / codes[name]
        verify_bundle(folder, codes[name])
        if not (out / (name + ".gz")).exists():
            record(out, name, exact.run_block(folder, [x["q"] for x in rows], n))
        data = load(out, name)
        for old, new in zip(rows, data, strict=True):
            compare(old, new)
        print(name, len(data), sum(t["delivered"] for t in data), digest(data), flush=True)
        verify_bundle(folder, codes[name])


if __name__ == "__main__":
    play(Path(sys.argv[1]), int(sys.argv[2]))
