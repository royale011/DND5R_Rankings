"""Keep the exact one-hour pause. Change only optional first expenditures."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_lamps as light
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f, c = light.f, light.c
CHOICES = ("hd", "slot", "both")


def binding(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for choice in CHOICES:
        for k, h in load(root, "links").items():
            if choice != "hd" and not k.endswith("main"):
                continue
            before = root / "programs" / h
            verify_bundle(before, h)
            files = opened(before)
            f.change(
                files,
                "runtime/standard/tier-adventure-days/trial/actors.mjs",
                [
                    ("  rest(long,dice) {", "  rest(long,dice,saveAtBend='') {"),
                    (
                        "if(this.p.cls==='Wizard'&&!this.used.has('recovery')){",
                        "if(!['slot','both'].includes(saveAtBend)&&this.p.cls==='Wizard'&&!this.used.has('recovery')){",
                    ),
                    (
                        "while(this.hp>0&&this.hd>0&&this.hp<this.p.hp-2)",
                        "while(!['hd','both'].includes(saveAtBend)&&this.hp>0&&this.hd>0&&this.hp<this.p.hp-2)",
                    ),
                ],
            )
            f.change(
                files,
                "adventure/native_payments.mjs",
                [
                    (
                        "a.rest(r.kind==='long',labelled(dice,scope,0,id,r.kind));",
                        "a.rest(r.kind==='long',labelled(dice,scope,0,id,r.kind),place==='trail-camp'?'"
                        + choice
                        + "':'');",
                    )
                ],
            )
            codes[choice + "-" + k] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different stock")
    return codes


def eligible(x, choice):
    if not x["bend"]["value"]:
        return False
    b = x["bend"]
    hd = any(u["hd"] != v["hd"] for u, v in zip(b["before"], b["after"], strict=True))
    slot = b["before"][0]["slots"] != b["after"][0]["slots"]
    return hd if choice == "hd" else slot if choice == "slot" else hd and slot


def verify(x, y, choice):
    before = x["bend"]
    after = y["bend"]
    require(
        all(x[k] == y[k] for k in ("q", "exit", "contact", "meeting", "cargo", "look", "obstacles"))
        and {k: v for k, v in before.items() if k != "after"}
        == {k: v for k, v in after.items() if k != "after"}
        and y["west"]["at"] >= after["finish"]
        and (y.get("firstWest") or y["west"])["at"] == (x.get("firstWest") or x["west"])["at"],
        "decision altered before pause",
    )
    for p, z in enumerate(before["before"]):
        expected = before["after"][p].copy()
        if choice != "slot":
            expected.update(hp=z["hp"], hd=z["hd"])
        if p == 0 and choice != "hd":
            expected.update(slots=z["slots"], recovery=z["recovery"])
        require(expected == after["after"][p], "changed a compulsory resource")
    light.inspect({k: v for k, v in y.items() if k != "lamps"}, y)


def tasks(home):
    for side in f.SIDES:
        for level in (1, 2):
            for group in ("aid", "faces"):
                t = f"together-scout-{side}-{level}-{group}"
                prior = load(home / "rest", t)
                key = group + "-" + ("main" if side == "full" else str(level))
                for choice in CHOICES:
                    if side == "ref" and choice != "hd":
                        continue
                    yield (
                        t + "-" + choice,
                        side,
                        level,
                        choice,
                        choice + "-" + key,
                        [x for x in prior if eligible(x, choice)],
                    )


def run(home, n):
    require(1 <= n <= 16, "workers")
    dest = home / "spend"
    versions = binding(home / "lamps", dest)
    for t, s, l, choice, key, prior in tasks(home):
        rows = c.launch(dest, t, versions[key], [x["q"] for x in prior], n)
        for x, y in zip(prior, rows, strict=True):
            verify(x, y, choice)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
