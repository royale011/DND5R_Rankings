"""Conservative reuse inside one 2E session. Each receipt belongs to that instance."""

import hashlib
import json
from pathlib import Path

import cases

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import verify_bundle

EDIT = cases.edit
HERE = Path(__file__).parent


def modify(data, *, bulk=False):
    require(
        hashlib.sha256(data["history.mjs"]).hexdigest()
        == "8f13ae6a8b83e5731591bf881a347647ac9ebdef585a87556a9375f25aae3e33"
        and hashlib.sha256(data["session.mjs"]).hexdigest()
        in (
            "be92c500f79a489abb8b438c2f4ff07860fffc02093bd08ac69a6dd0bb166689",
            "54248c7e5c570f8fb350952050fc247d6fe31cb1d0915ae30e0bd41374dd86c0",
        ),
        "changed historical data API",
    )
    if bulk:
        original = data["history.mjs"].decode()
        start = original.index("    for(let i=keep*stride;")
        end = original.index("    const result=state.update", start)
        data["history.mjs"] = (
            original[:start] + (HERE / "chunks.inc").read_text() + "\n" + original[end:]
        ).encode()

    k = "session.mjs"
    source = data[k].decode()
    source = EDIT(
        source,
        "  #saved=new Map();",
        """  #saved=new Map();
  #recognized=new WeakMap();""",
    )
    source = EDIT(
        source,
        "    if(prior&&prior.version===live?.version&&sameData(prior,live))return prior;",
        """    if(prior&&this.#recognized.get(live)===prior){
      if(review)assertSnapshot(prior,data(live));
      return prior;
    }
    if(prior&&prior.version===live?.version&&sameData(prior,live))return prior;""",
    )
    source = EDIT(
        source,
        "    this.#saved.set(id,s);return s;",
        """    if(locked(live))this.#recognized.set(live,s);
    this.#saved.set(id,s);return s;""",
    )
    source = EDIT(
        source,
        "  #all() { return Object.fromEntries([...this.#actors.keys()].map(id => [id, this.#snapshot(id)])); }",
        """  #roster;
  #all(){
    this.#roster??=Object.freeze([...this.#actors.keys()]);
    return Object.fromEntries(this.#roster.map(id=>[id,this.#snapshot(id)]));
  }""",
    )
    data[k] = (
        "import {locked,review,assertSnapshot} from './freeze_guard.mjs';\n" + source
    ).encode()
    data["freeze_guard.mjs"] = (HERE / "freeze_guard.mjs").read_bytes()
    key = "doomvault.mjs"
    text = data[key].decode()
    i = text.index(
        "    const io=Object.freeze({snapshot:()=>({version:JSON.stringify([r.rev,r.hp"
    )
    j = text.index("    npc.set(id,r);", i)
    source = text[i:j]
    require(
        hashlib.sha256(source.encode()).hexdigest()
        == "2f315138fbb3104308924c7b3aea66b4c2eccff58f3ac834db852c959f9c53ed",
        "changed actor fields",
    )
    fn = source.split("snapshot:()=>", 1)[1].split(",enumerate:", 1)[0]
    require(fn.count("state:{hp:r.hp,maxHp:r.maxHp") == 1, "changed encounter actor")
    data[key] = (
        "import {fixedNPC} from './freeze_guard.mjs';\n"
        + text[:i]
        + """    const io=Object.freeze({snapshot:fixedNPC(r,()=>ref(profile),()=>"""
        + fn
        + """),enumerate:()=>[],commit:()=>false});
"""
        + text[j:]
    ).encode()
    return data


def build(unit, folder, *, bulk=False):
    files = opened(unit)
    body = json.loads(files["doomvault.json"])
    native = unit.parent / body["native"]
    verify_bundle(native, native.name)
    if folder.resolve() != unit.parent.resolve():
        require(
            seal(folder, opened(native)).name == native.name, "different casting rules"
        )
    return seal(folder, modify(files, bulk=bulk))
