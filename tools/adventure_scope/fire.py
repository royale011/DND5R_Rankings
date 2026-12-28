"""Challenge the assumption that a new spell never changes a non-wizard turn in Triboar."""

import batch
import exercise
import play

from strength.adventure.chain_catalog import read, require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode
from strength.storage import checksum


def pin():
    feat = read("feats.json", "/feat/112")
    spell = read("spells/spells-xphb.json", "/spell/143")
    require(
        digest(feat)
        == "96fd2d1bb2e4c0142dd68c133005417131d4e250c6a91622eaf9b9988200dd99"
        and digest(spell)
        == "8248a0bdf1778b059e3d5fa625538a2dabf1c531d38731db7c9c05b31e90c0e2",
        "rule drift",
    )
    return [digest(feat), digest(spell)]


def alternative(files):
    member = "adventure/giants_turns.mjs"
    original = files[member].decode()
    edit = exercise.edit
    js = edit(
        original,
        "if(i!==0||usedArea||streetMode==='same'||streetMode==='south')return false;",
        "if(i!==1&&i!==2||usedArea)return false;",
    )
    js = edit(
        js, "const fire=streetMode==='fire',kind=fire?", "const fire=true,kind=fire?"
    )
    js = edit(
        js,
        "   if(!gear.free(pc.id)||!a.prepared.has(name))return false;",
        """   if(!gear.free(pc.id)||!a.prepared.has(name))return false;
   const known=roster[i].sourceInventory.find(g=>g.resource===name&&g.families?.includes('slot'));
   if(!known)return false;
   const auth=roster[i].io;
   const legal=auth.enumerate({actorId:pc.id,claim:{spell:name,route:'slot',grantId:known.grantId}},auth.snapshot());
   const ok=legal.some(c=>c.cost.rank===3);
   report('offer',{actor:pc.id,ok,available:a.slots[2],turnSlot:!!a.slotTurn});
   if(!ok)return false;""",
    )
    js = edit(
        js, "report('cast',{name,dc:a.p.dc,", "report('cast',{name,who:pc.id,dc:a.p.dc,"
    )
    # No free changes to the selected spell, assigned movement or heal.
    js = edit(
        js,
        "  if(choice.bonus?.name==='Healing Word'&&a.bonus){",
        """  if((i===1||i===2)&&!choice.bonus&&
       ['Dodge','Sacred Flame','Eldritch Blast'].includes(choice.main)&&!pc.burning&&
       v.foes.some(f=>f.visible&&['Orc','Orog'].includes(f.kind))&&
       areaAttack(i,v,v.foes.find(f=>f.id===choice.target)??v.foes[0])){
    if(able(a)&&choice.goal&&!gaps.size)move(pc,choice.approach??choice.goal,budget,{desired:choice.desiredRange??0,disengage:false});
    return true;
  }
  if(choice.bonus?.name==='Healing Word'&&a.bonus){""",
    )
    files[member] = js.encode()
    return files


def setup(folder, root, *, pouch=False):
    batch.check(root)
    root.mkdir()
    base = play.read(folder / "setup.json")
    table = {}
    for k, h in sorted(base["units"].items()):
        if not k.startswith("cases/2A/s5/"):
            continue
        files = opened(folder / h)
        if pouch:
            owner = "adventure/giants.mjs"
            files[owner] = exercise.edit(
                files[owner].decode(),
                "if(i<=1)k.pouch=loan(id,'Component Pouch');",
                "if(i<=2)k.pouch=loan(id,'Component Pouch');",
            ).encode()
        table[k] = seal(root, alternative(files)).name
    require(len(table) == 2, "geometry")
    runner = root / "2A.mjs"
    runner.write_bytes((folder / runner.name).read_bytes())
    (root / "setup.json").write_bytes(
        encode(
            {
                "units": table,
                "driver": {"2A": checksum(runner)},
                "grants": pin(),
                "pouch": pouch,
            }
        )
    )
