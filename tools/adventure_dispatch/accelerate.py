"""Second vault comparison. Isolate route length, snapshot comparison and log replay."""

import json
import sys
from pathlib import Path

import cases

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode

HERE = Path(__file__).resolve().parent


def session(path, root):
    data = opened(path)
    src = path.parent / json.loads(data["doomvault.json"])["native"]
    if not (root / src.name).exists():
        require(seal(root, opened(src)).name == src.name, "native drift")
    data["history.mjs"] = (HERE / "history.mjs").read_bytes()
    key = "session.mjs"
    module = data[key].decode()
    module = cases.edit(
        module,
        "    this.#events.push(event);",
        "    emitted.add(event);this.#events.push(event);",
    )
    module = cases.edit(module, "&&exact(prior,live)", "&&sameData(prior,live)")
    module = cases.edit(
        module,
        "  if(vetted.has(x))return x;",
        "  if(x===null||typeof x==='string'||typeof x==='boolean'||Number.isFinite(x)||vetted.has(x))return x;",
    )
    data[key] = (
        """import {sameData} from './history.mjs';
const emitted=new WeakSet();
export const acceptedEvent=event=>emitted.has(event);
"""
        + module
    ).encode()
    return seal(root, data)


def driver(text):
    start = text.index("const records = new WeakMap();")
    end = text.index("const carries=", start)
    digest = text[
        text.index("const digestRef = ", start) : text.index("const hash =", start)
    ]
    return (
        text[:start]
        + digest
        + """
const {prefixAudit}=await load('history');
const {acceptedEvent}=await load('session');
const principal=prefixAudit(acceptedEvent,actual,digestRef);
const hash=principal.digest;
"""
        + text[end:]
    )


def build(src, out):
    cases.restrict(out)
    root = out / "programs"
    root.mkdir(parents=True)
    data = cases.play.read(src / "index.json")
    index = {}
    for k, h in data.items():
        if k.startswith("cases/2A"):
            continue
        index[k] = session(src / "programs" / h, root).name
    for day in ("doors", "2E"):
        text = driver((src / (day + ".mjs")).read_text())
        (out / (day + ".mjs")).write_text(
            text + "\nconsole.log(JSON.stringify({queries:principal.stats()}));\n"
        )
    (out / "index.json").write_bytes(encode(index))


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
