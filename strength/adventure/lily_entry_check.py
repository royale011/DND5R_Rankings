"""Build the corrected price and optional interview, leaving historical runs intact."""

import json
import shutil
from pathlib import Path

from strength.adventure import lily_window
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

HERE = Path(__file__).parent


def rules():
    refs = json.loads((HERE / "lily_witness.json").read_bytes())
    require(len(refs) == 13, "missing entry")
    for k, v in refs.items():
        require(digest(read(*k.split("#"))) == v, "check the source")
    return digest(refs)


def build(out):
    rules()
    f = lily_window.instrument(out)
    s = f.read_text()
    for a, b in (
        ("skill = true } = {})", "skill = true, quietOnly = false } = {})"),
        (
            "menu.push({ who: a, index: 0",
            "if (!quietOnly) menu.push({ who: a, index: 0",
        ),
        ("if (coin < 21)", "if (coin < 22)"),
        ("out.cost++;", "out.cost += 2;"),
        ("if (coin < 37 || !room)", "if (coin < 38 || !room)"),
        (
            "if (!out.heard || !out.ilmar || !distraction || !split || !daylight)",
            "if (!fresh(c,out,conditions,ask))",
        ),
        (
            "const { who, index, method, aid, value } = entrance(c.actors, conditions);",
            "const selected = entrance(c.actors, {...conditions,quietOnly:!!out.solo});if(!selected)return end('no-tool');const {who,index,method,aid,value}=selected;",
        ),
        ("    tries: intro.tries,", "    tries: intro.tries, intro,"),
    ):
        require(s.count(a) == 1, "different visit: " + a)
        s = s.replace(a, b)
    f.write_text("import {fresh} from './lily_witness.mjs';\n" + s)
    shutil.copyfile(HERE / "lily_witness.mjs", out / "lily_witness.mjs")
    return f
