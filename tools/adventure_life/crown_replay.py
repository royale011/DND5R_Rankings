"""Extend the previously reviewed terminal encounter without modifying its archival replay."""

import json
import os
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from strength.adventure.chain_catalog import document, require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT
from tools.adventure_exact import crown

here = Path(__file__).resolve().parent


def sub(s, a, b, n=1):
    require(s.count(a) == n, ("changed controller", a[:40], s.count(a)))
    return s.replace(a, b)


def replace(s, left, right, body):
    require(s.count(left) == s.count(right) == 1, "selector changed")
    start = s.index(left)
    end = s.index(right, start)
    return s[:start] + body + s[end:]


def generate(out):
    source = (ROOT / "tools/adventure_exact/throne.mjs").read_bytes()
    require(
        sha256(source).hexdigest()
        == "08deaf98f9ead6b846418630e7316bc47811e0861b7205f161a7e968b75e15cf",
        "unreviewed player or map",
    )
    cards, pin = crown.material()
    saved = json.loads(
        (ROOT / "docs/work-notes/exact-20261228/crown.json").read_bytes()
    )
    require(
        saved["source"] == pin and saved["cards"] == digest(cards), "sources changed"
    )
    foes = document("bestiary/bestiary-wow.json")["monster"]
    boss = next(i for i in foes if i["name"] == "Lich King Arthas")
    renderer = (ROOT / "5etools-src/js/render.js").read_text()
    require(
        "const legendaryActions = mon.legendaryActions || 3;" in renderer
        and not any(
            k in boss
            for k in ("legendaryHeader", "legendaryActions", "legendaryActionsLair")
        )
        and boss["trait"][0]["name"] == "Legendary Resistance (4/Day)",
        "review legendary budget",
    )
    require(
        boss["initiative"] == {"proficiency": 2} and (boss["dex"] - 10) // 2 + 16 == 18,
        "initiative",
    )
    (out / "hands.json").write_bytes(encode(cards))
    src = source.decode().replace(
        "../../strength/adventure/grid_geometry.mjs",
        (ROOT / "strength/adventure/grid_geometry.mjs").as_uri(),
    )
    stock = src[: src.index("function run(packet, seed, mode, fast)")]
    inv = stock.index("function play(")
    baseline = (
        stock[inv:]
        .replace(
            "function play(group, hero, seed, dist)",
            "function prior(group, hero, seed, dist, capacity, reaction)",
        )
        .replace("actions = 4", "actions = capacity")
    )
    common = stock[:inv]
    play = stock[inv:]
    play = sub(
        play,
        "function play(group, hero, seed, dist)",
        "function field(group, hero, seed, dist, entryWait, allowGrand, reaction, capacity, details)",
    )
    play = sub(play, "actions = 4", "actions = capacity", 2)
    play = replace(
        play,
        "  const remaining = hero.slots.slice();",
        "  function check(a, attr, dc, tag)",
        (here / "throne_funds.inc").read_text(),
    )
    play = replace(
        play,
        "  function magic(spell, rank)",
        "  function deathCheck(a)",
        (here / "throne_help.inc").read_text(),
    )
    play = replace(
        play,
        "    if (i === HERO && !reserve) {",
        "    let attacks = a.p.atts;",
        "    if(i===HERO&&support(true))return;\n",
    )
    play = replace(
        play,
        "          const cast =",
        "          const target = injured.find",
        """          const cast=i===HERO&&support(false);
""",
    )
    play = sub(
        play, "        defile = true;", "        defile = true; observedNewTurn=true;"
    )
    # Only the damage that exceeds temporary HP is deducted from HP. Use the
    # original incoming amount for concentration checks (XPHB).
    play = sub(
        play,
        "    const old = a.hp;",
        """    const raw=n,absorbed=Math.min(a.temp,n);
    a.temp-=absorbed;n-=absorbed;tempAbsorbed+=absorbed;
    if(absorbed)records.push(["absorb",turn,a.i,raw,absorbed]);
    const old = a.hp;""",
    )
    play = sub(
        play,
        "Math.min(30, Math.max(10, Math.floor(n / 2)))",
        "Math.min(30, Math.max(10, Math.floor(raw / 2)))",
    )
    play = sub(
        play,
        "    const n = total(BOSS, 23, 7, 6);",
        """    const n = total(BOSS, 23, 7, 6);
    storm=0;harmed=0;""",
    )
    play = sub(
        play,
        "        hurt(a, ok ? Math.floor(n / 2) : n);",
        """        const damage=ok?Math.floor(n/2):n;
        const old=a.hp;
        hurt(a,damage);
        if(old>a.hp){storm+=old-a.hp;harmed++}""",
    )
    play = sub(
        play,
        "          a.dead = true;\n          a.hp = 0;",
        """          a.dead = true;
          a.hp = 0;
          if(a.i===HERO)blessing=false;""",
    )

    play = sub(
        play,
        "  return [end, digest(records), records.length];",
        """  return {end,sequence:digest(records),n:records.length,ledger,effects,decisions,channel,cooldown,cooldownFaces,tempAbsorbed,
      temp:members.map(a=>a.temp),...(details?{records}:{})};""",
    )
    stub = "import {choose} from './divine_plan.mjs';\n"
    controller = (
        stub + common + baseline + play + (here / "throne_batch.inc").read_text()
    )
    (out / "king.mjs").write_text(controller)
    shutil.copyfile(here / "divine_plan.mjs", out / "divine_plan.mjs")
    (out / "crown-pin.json").write_bytes(
        encode(
            dict(
                print=pin,
                program=sha256(controller.encode()).hexdigest(),
                policy=sha256((out / "divine_plan.mjs").read_bytes()).hexdigest(),
                prior=saved["measure"][0]["complete"],
            )
        )
    )


if __name__ == "__main__":
    out = Path(os.environ["PHASE"])
    generate(out)
    subprocess.run(["node", out / "king.mjs", *sys.argv[1:]], check=True)
