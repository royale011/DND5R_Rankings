"""One local, printed path per role. No homebrew or synthetic character swaps."""

import json

from . import wing_staff as staff
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE
from .validation import encode, verify_bundle

NEW = ("wing_watch.mjs", "wing_form.mjs", "wing_flight.mjs", "wing_memory.mjs")
CHANGED = (
    "own-turn-binding.mjs",
    "storm.json",
    "storm.mjs",
    "backup_scout.mjs",
    "contest_day.mjs",
    "cove_west_run.mjs",
)


def build(src, out, uid, native, new):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    cfg = json.loads(files["storm.json"])
    require(cfg["native"] == native, "wrong source manifest")
    cfg["native"] = new.name
    files["own-turn-binding.mjs"] = files["own-turn-binding.mjs"].replace(
        native.encode(), new.name.encode()
    )
    packet = json.loads((new / "packet.json").read_bytes())
    for role in staff.GROUP:
        key = role + staff.SUFFIX
        rec = packet["selections"][key]
        scores = [8, 14, 14, 12, 20, 10] if role != staff.AU else [8, 16, 14, 20, 12, 8]
        require(
            [(x - 10) // 2 for x in scores] == rec["profile"]["stat"],
            "changed ability growth",
        )
        cfg["subjects"].append(key)
        cfg["growth"][key] = {
            "scores": scores,
            "profileRef": rec["sourceId"],
            "toolsProficient": False,
            "sleightProficient": False,
            "sleightModifier": rec["profile"]["stat"][1],
        }
    cfg["wing"] = {
        "forms": staff.form_list(),
        "grants": {k: staff.refs(k)[1] for k in staff.GROUP},
    }
    files["storm.json"] = encode(cfg)
    files.update({k: (HERE / k).read_bytes() for k in NEW})
    install(
        files,
        "storm.mjs",
        [
            (native, new.name),
            (
                "  const speed=id=>{",
                "  const speed=id=>{if(id==='wizard'&&able(id)&&league?.wingFlight.active())return 60;",
            ),
            (
                "coords,cuts,seed,situation,rule,day,action,",
                "wing:binding.wing,coords,cuts,seed,situation,rule,day,action,",
            ),
        ],
    )
    install(
        files, "backup_scout.mjs", [("const bard='warlock'", "const bard='wizard'")]
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {alternative}",
                "import {fieldTrip}from './wing_flight.mjs';\nimport {alternative}",
            ),
            (
                "const inside=explore(h,world,recon,returning.inspect);",
                "const inside=explore(h,world,recon,returning.inspect);const wingFlight=fieldTrip(h,world,recon);",
            ),
            ("homeward:returning.run,", "wingFlight,homeward:returning.run,"),
            (
                "adapters: [...returning.adapters",
                "adapters: [...wingFlight.adapters,...returning.adapters",
            ),
        ],
    )
    k = "cove_west_run.mjs"
    top = files[k].decode().split("  if(first.stop!=='returned'){")[0]
    files[k] = (
        top
        + """  const route=first.stop==='returned'?s.league.wingFlight.run(s,first):null;
  console.log(JSON.stringify({seed:world.seed,first,route}));
}
"""
    ).encode()
    return seal(out, files)
