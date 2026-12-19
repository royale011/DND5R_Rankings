"""Build or independently re-read the cast-information exhibits, without touching rankings."""

import argparse
import gzip
import json
from pathlib import Path

from . import burden_report as prior
from . import signs_contrast
from . import signs_order as order
from . import signs_workshop as shop
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = prior.PUBLIC.parent / "signs-20261217"


def programs():
    return {
        p.name: sha(p.read_bytes())
        for p in [HERE / "casting_signs.mjs", *HERE.glob("signs_*")]
        if p.suffix in (".py", ".mjs", ".inc") and p.name != "signs_preview.py"
    }


def rules():
    addresses = {
        "book/book-xphb.json": [
            "bookData/0/data/7/entries/3/entries/8/entries/1",
            "bookData/0/data/7/entries/3/entries/8/entries/4/entries/1",
            "bookData/0/data/1/entries/16/entries/2/entries/3/entries/2",
            "bookData/0/data/1/entries/13/entries/5",
            "bookData/0/data/7/entries/3/entries/6/entries/3",
            "bookData/0/data/7/entries/3/entries/4/entries/1",
        ],
        "book/book-xsac.json": [
            "bookData/0/data/0/entries/12/entries/6/entries/0/entries/7"
        ],
        "actions.json": ["action/24", "action/41"],
        "spells/spells-xphb.json": [
            f"spell/{i}" for i in (79, 103, 179, 180, 225, 304)
        ],
        "adventure/adventure-wdmm.json": [
            "adventureData/0/data/23/entries/3/entries/" + k
            for k in ("12/entries/3", "14")
        ],
    }
    pins = {}
    for key, paths in addresses.items():
        book = prior.stock.read(key)
        for ref in paths:
            node = book
            for step in ref.split("/"):
                node = node[int(step) if step.isdigit() else step]
            pins["5etools-src/data/" + key + "#/" + ref] = digest(node)
    return pins


def run(folder=PUBLIC, root=None):
    fresh = root is not None
    if fresh:
        require(
            not folder.exists()
            and not folder.resolve().is_relative_to(ROOT)
            and not root.resolve().is_relative_to(ROOT),
            "build in new external directory",
        )
        folder.mkdir(parents=True)
    else:
        index = json.loads((folder / "summary.json").read_bytes())
        require(
            index["rankEligible"] is False
            and index["programs"] == programs()
            and index["rules"] == rules(),
            "programme or rule changed",
        )
    hashes = {}

    def accept(name, raw):
        require(name not in hashes, "duplicate report")
        if fresh:
            write(folder / name, raw)
        else:
            require((folder / name).read_bytes() == raw, "incorrect " + name)
        hashes[name] = sha(raw)

    def package(label):
        name = label + ".json.gz"
        if fresh:
            src = order.collect if label in order.CONDITIONS else shop.collect
            bundle = src(root / label, label)
            accept(name, prior.compact(bundle))
            return bundle
        raw = (folder / name).read_bytes()
        hashes[name] = sha(raw)
        require(hashes[name] == index["files"][name], "changed record " + label)
        return json.loads(gzip.decompress(raw))

    stats = {}
    draws = {}
    comparisons = {}
    for kind, labels, fn in [
        ("reaction", ("paired", "extra"), shop.reactions),
        ("timing", ("hold", "runes"), shop.study_table),
        ("lead", ("lead",), shop.study_table),
        ("identity", ("id",), shop.identity_table),
    ]:
        result, files = fn({k: package(k) for k in labels}, draws)
        for file, raw in files.items():
            accept(file, raw)
            if file.endswith("-pairs.csv"):
                comparisons[file] = raw
        stats[kind] = result
        print(kind, result["episodes"], flush=True)
    require(
        stats["timing"]["matched"] == stats["identity"]["matched"],
        "explicit identification changed a known start",
    )
    accept("panels.csv", signs_contrast.contrasts(comparisons))
    crown = {}
    for label in order.CONDITIONS:
        crown[label] = order.compare(label, package(label))
        print(label, crown[label][0]["episodes"], flush=True)
    stats["4A"], files = order.tables(crown)
    for file, raw in files.items():
        accept(file, raw)
    episodes = sum(
        stats[k]["episodes"] for k in ("reaction", "timing", "lead", "identity")
    ) + sum(f[0]["episodes"] for f in crown.values())
    summary = {
        "episodes": episodes,
        "rankEligible": False,
        "formalScore": None,
        "programs": programs(),
        "rules": rules(),
        "files": hashes,
        "stats": stats,
    }
    if fresh:
        write(folder / "summary.json", encode(summary))
    else:
        require(
            index == summary
            and {p.name for p in folder.iterdir()} == {"summary.json", *hashes},
            "incomplete comparison",
        )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path)
    p.add_argument("--out", type=Path, default=PUBLIC)
    args = p.parse_args()
    print(
        run(args.out.resolve(), args.root.resolve() if args.root else None)["episodes"]
    )
