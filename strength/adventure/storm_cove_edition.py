"""Build the opt-in 2D Cove day next to its original Storm edition."""
import argparse
import json
from pathlib import Path
import tempfile

from . import storm_edition
from .live_pilot import HERE, ROOT, encode, sha, tree

PARENT_STORM_SHA = '978ac0c77f0e472c83f2bc83cebf6ca5ca39f7947d50dbcdf74ef210f43d32ac'
CHAPTER = 'adventure/adventure-drde-bts.json'
COVE = '/adventureData/0/data/1/entries/7/entries/'
PINS = {
    'spellbook': ('class/class-wizard.json','/classFeature/16','438b1c397abb54fa138b55084c2917563fcd2aa8068775b72015dd92e1e0b5d7'),
    'memorize': ('class/class-wizard.json','/classFeature/20','756a46191499c809b9a903328ec7c7226a2a31a1f86fb594c25df84da6491ba0'),
    'map': (CHAPTER, COVE+'0/images/0', '04607395420f1669b8804444c8b0b47dcfc6aacf8bfe3b7e28e371d099214e1b'),
    'Corsairs': (CHAPTER, COVE+'4', 'b93e2a8da4c0adc7fbcbc22247d063f94e84bfcca7fba5fb97684ecd78526d4c'),
    'features': (CHAPTER, COVE+'5', '438502681ccb03015026d9733c44ce4953e3e89b4b5432a9fd8f15b8367f43cf'),
    'B1': (CHAPTER, COVE+'6/entries/1', '1765ca27d0f389c2f76a06bbe41ba1f7b7c000317b33a5bbc4930b48228b6b1b'),
    'B2': (CHAPTER, COVE+'6/entries/2', 'e0e86509020c6634bb2f9dc8a71fb1e58df52b0a414b96aa28d0bd1f3085f7ed'),
    'B4': (CHAPTER, COVE+'6/entries/4', 'bdde3ce4fca9094d36d3d1fe7afc9c1b6e7f1fd8e6bd2b796700d4cf14fc2264'),
    'B5': (CHAPTER, COVE+'6/entries/5', 'f0887597b219f3a10430fcf62845221be29660c927b5e03a874a294b97b2b1c8'),
    'B7': (CHAPTER, COVE+'6/entries/7', '26ec04caa3a00ba31101e27b86f512a0f413e6779c829d9563713ccd84ec0cd2'),
    'B8': (CHAPTER, COVE+'6/entries/8', '53584ee9c940116a3d2d4c5664b8ecafd77248217532df9c7d835d1700e34f21'),
    'B9': (CHAPTER, COVE+'6/entries/9', '60a230a65816aa10c8cb4dae9d80af8907776e4d76712eefb7d422e2bd3bdef0'),
    'B10': (CHAPTER, COVE+'6/entries/10', 'e9f7fc8eef780a1f64991b74053d178ad5ab53e5f51a6899bf090e06d87a22d7'),
    'B11': (CHAPTER, COVE+'6/entries/11', '38fb464c94809d2a6d3f4d1b091ff649f0d4dce1ca9cdcc462996bc100ac0bd0'),
    'B12': (CHAPTER, COVE+'6/entries/12', '59905e7ff00e60027b87b6b8dfc2ede4169b147eb56417539307369a6ead4c5f'),
    'Raven': ('bestiary/bestiary-xmm.json', '/monster/367', '046b885af7aaa8f0c4d1910e59663cee2b78ea93df2e495d411a07b73970c533'),
    'Pirate Captain': ('bestiary/bestiary-xmm.json', '/monster/345', '4e6113b4bbca3e838948f15e6ada73e5ad4b4ec3dd1c520c234c2e2c2b0e7ab8'),
    'Giant Crocodile': ('bestiary/bestiary-xmm.json', '/monster/178', '06a37c1953ad659beb12165e882df2eb330cb1de45f40dee050b9ee35c52620e'),
    'Dimension Door': ('spells/spells-xphb.json', '/spell/99', '15b4889caf4d9360e662431bfd36698fec60222841fa7048c153fe62e309eb8a'),
    'Elemental Gem, Blue Sapphire': ('items.json', '/item/707', '97360153d75ac30398e956f4ddbd1fb3f088dd8a5e7a833888b1807c6858de78'),
}


def sources():
    docs, result = {}, {}
    for key, (file, pointer, expected) in PINS.items():
        path = '5etools-src/data/'+file
        if path not in docs:
            docs[path] = json.loads((ROOT/path).read_bytes())
        row = docs[path]
        for token in pointer.split('/')[1:]:
            row = row[int(token)] if isinstance(row, list) else row[token]
        if sha(encode(row)) != expected:
            raise ValueError(f'unreviewed Cove source: {path}#{pointer}')
        result[key] = dict(row=row, ref=path+'#'+pointer, sha256=expected)
    return result


def extend(raw):
    """Install local opt-in seams in the addressed child only, not in Storm v2.

    Fail closed on any parent drift. Keep initiative, actors, session, source
    payments and rest in the parent, instead of copying their implementations.
    """
    if sha(raw) != PARENT_STORM_SHA:
        raise ValueError('unreviewed Storm parent')
    text = raw.decode()

    def splice(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError('missing/ambiguous Storm hook: '+old)
        text = text.replace(old, new)

    splice("fireLayout='open-hall',acoustics='fixture'}={})", "fireLayout='open-hall',acoustics='fixture',extension=null}={})")
    splice("  const holder=id=>", """  if(extension){
    const book=extension.book==='carried'?{holder:'wizard'}:{zone:'lodging'};
    equipment.push({id:'wizard-book',kind:'item',...book});
    physical['wizard-book']={name:'personal spellbook',lb:3};
  }
  const canReadBook=id=>id==='wizard'&&(holder('wizard-book')===id||
    (at(id)==='lodging'&&at('wizard-book')==='lodging'));
  const holder=id=>""")
    splice("    read:()=>({revision:invRevision", """    readableBook:canReadBook,
    read:()=>({revision:invRevision""")
    splice("    if(prepareWater){const cleric=", """    day?.study(restReceipts.find(e=>e.actorId==='wizard'&&e.kind==='long-rest'));
    if(prepareWater){const cleric=""")
    splice('session.advanceTo(clock()+3600);return result();', """session.advanceTo(clock()+3600);
    const window=restReceipts.find(e=>e.actorId==='wizard'&&e.kind==='short-rest'&&e.at===clock());
    if(window)day?.study(window);
    return result();""")
    splice('  let session,party,turns,info,', '  let day;\n  let session,party,turns,info,')
    splice('  const links=paths.flatMap', '  extension?.map(coords,paths);\n  const links=paths.flatMap')
    splice('const load=id=>items(id).reduce((n,k)=>n+(physical[k]?.lb??0),0);',
           'const load=id=>items(id).reduce((n,k)=>n+(physical[k]?.lb??0),0)+(day?gems.filter(g=>holder(g)===id).length:0);')
    splice('exits:links.filter(e=>e.from===zone&&', 'exits:links.filter(e=>e.from===zone&&(!day||day.edge(e))&&')
    splice("cover:zone.startsWith('B6-')", "cover:day?.cover(zone)??(zone.startsWith('B6-')")
    splice('b13Cover:null,', 'b13Cover:null),\n      ...(day?{coveDay:day.view(id)}:{}),')
    splice("'give','install','open-door'].includes", "'give','install','open-door','open-passage'].includes")
    splice('    const d=detection(id,zone);if(!d.contacts.length)return;',
           '    if(day?.notice(id,zone))return;\n    const d=detection(id,zone);if(!d.contacts.length)return;')
    splice('return o.visible.exits.filter(e=>e.ft<1200',
           'return o.visible.exits.filter(e=>(!day||day.walk(id,{...e,from:at(id)}))&&e.ft<1200')
    splice("(!['B6-entry'", "(day||!['B6-entry'")
    splice('    notice(ctx.actorId,payload.to);', '    day?.moved(ctx.actorId);notice(ctx.actorId,payload.to);')
    splice('if(!m||!leaseFor(o.actorId)||alarm||sensingGap)return [];',
           'if(!m||!leaseFor(o.actorId)||alarm||sensingGap||day&&!local(o.actorId))return [];')
    splice("e.ft<=30&&e.to!=='kitchen'", "e.ft<=30&&(!day||!e.to.startsWith('house-'))&&e.to!=='kitchen'")
    splice('&&x.holder===null)', '&&x.holder===null&&(!day||day.canTake(o.actorId,x.id)))')
    splice('&&at(id)===at(o.actorId)&&able(id)&&handCount(id)<2)',
           '&&at(id)===at(o.actorId)&&able(id)&&handCount(id)<2&&(!day||day.canLoad(id)))')
    splice("at(o.actorId)==='vane'&&briefed&&", "at(o.actorId)==='vane'&&(day?day.ready():briefed)&&")
    splice('if(!pcIds.includes(o.actorId)||(!fireDone', 'if(!pcIds.includes(o.actorId)||day&&!able(o.actorId)||(!fireDone')
    gates = "(e.to!=='rest-stop'||briefed)&&(e.to!=='B6-entry'||layout==='covered-fixture')&&\n      (e.to!=='B13-entry'||layout==='covered-fixture')"
    splice(gates, f'(day?day.journey(o.actorId,e):{gates})')
    splice('  apply(ctx){if(ctx.attempt.to===\'rest-stop\'', '  apply(ctx){day?.moved(ctx.actorId);if(ctx.attempt.to===\'rest-stop\'')
    splice("&&fireOut&&able(target)", "&&(day?day.ready():fireOut)&&able(target)")
    splice("propose:o=>fireDone&&fireOut&&at(o.actorId)==='fire-safe'", "propose:o=>fireDone&&(day?day.ready():fireOut)&&at(o.actorId)==='fire-safe'")
    # Alternative geometry: only opening the actual door removes the screen.
    splice("    const cover=zone.startsWith('B6-')", """    const exposed=extension?.sideDoor==='exposed'&&doorOpen&&['B6-door','B6-room'].includes(zone);
    const cover=exposed?'none':zone.startsWith('B6-')""")
    splice("(checkDC===null&&cover!=='total'?", "((exposed||checkDC===null)&&cover!=='total'?")
    splice("  const entities=[", '''  day=extension?.bind({action,operation,observed,clean,ref,rule:k=>rules[k].row,clock,at,member,leaseFor,
    channelFree,objectChannels,physicalChecks,physical,held,load,strength,holder,able,known,hidden,pcIds,
    moveEffect,dice,flames:{all:flames.all,isOut:id=>flames.all().some(p=>p.id===id&&p.out)},
    fireState:()=>({fireDone,waterActive}),ownTurn,nightAt,contactLog,missing,arrivalNotice:notice,
    halt:()=>{alarm=true;},unbound:()=>{sensingGap=true;},
    toolSkills:id=>growth[members.find(m=>m.id===id).pick],canReadBook,sideLocked:()=>!unlocked,unlockSide:()=>{unlocked=true;},
    refreshInventory:()=>{invRevision++;},acoustics});
  const activeAssumptions=day?{...assumptions,
    book:'The Wizard owns the same 3 lb spellbook. The personal kit excludes it. Study requires access at the actual end of a rest.',
    cove:'Project Cove day route, encounters and surveyed Dimension Door; see storm_cove.md, not full map 7.2.',
    helpers:'Actual post-collapse bucket work at accessible debris and houses under project water/geometry conditions.'}:assumptions;
  const entities=[''')
    splice('transfer,mayor,talk,rest,morning,system]', 'transfer,...(day?day.adapters:[mayor]),talk,rest,morning,system]')
    splice('if(fireDone&&!fireOut)coverageGaps.push', 'if(!day&&fireDone&&!fireOut)coverageGaps.push')
    splice("    coverageGaps.push({part:'vane',sourceRef:ref('cove'),", "    if(!day)coverageGaps.push({part:'vane',sourceRef:ref('cove'),")
    splice('    const gearCp=equipment.reduce', '    if(day)coverageGaps.push(...day.gaps());\n    const gearCp=equipment.reduce')
    splice('      equipmentAllocation:', '      ...(day?{coveDay:day.report()}:{}),\n      equipmentAllocation:')
    splice("alternativeEffects:['Prepared Wizard/Warlock Dimension Door: reuse relocation target/clearPath/willing/landing and NPC Force-damage bindings; not connected here',",
           "alternativeEffects:[day?'Dimension Door: only the surveyed points and consenting player companions are bound; other arrivals, distances and NPC rescue are not.':'Prepared Wizard/Warlock Dimension Door: reuse relocation target/clearPath/willing/landing and NPC Force-damage bindings; not connected here',")
    splice("'Other spell/class effects and passive bystander hearing are not exhaustively bound'",
           "'Other spell/class effects and passive bystander hearing are not exhaustively bound',...(day?['Other Cove routes, encounter combat, and breaking an Elemental Gem are not executed']:[])")
    splice("'Knock: source eligibility remains, but unstuck/unlocked is not opened; kitchen jammed/open and B6 locked/open transitions require an effect binding'",
           "'Knock: B5 and B6 require their own paid casts. Alarm resolution and the kitchen jam are unbound.'")
    splice('execution:session.assessment()},assumptions', 'execution:session.assessment()},assumptions:activeAssumptions')
    splice('    contacts:()=>plain(contactLog),', '    ...(day?{workAftermath:()=>{day.work();return result();}}:{}),\n    contacts:()=>plain(contactLog),')
    splice('dialogues:()=>plain(dialogues),binding,assumptions', 'dialogues:()=>plain(dialogues),binding,assumptions:activeAssumptions')
    return text.encode()


def build(work):
    verified = sources()
    parent = storm_edition.build(work)
    before = tree(parent)
    files = {p.name:p.read_bytes() for p in parent.iterdir() if p.name != 'manifest.json'}
    files['storm.mjs'] = extend(files['storm.mjs'])
    files.update({name:(HERE/name).read_bytes() for name in ['storm_cove.mjs', 'storm_cove_policy.mjs', 'cove_scout.mjs']})
    files['storm_cove.json'] = encode(dict(parent=parent.name, parentStormSha256=PARENT_STORM_SHA,
                                        rules=verified, producer=sha(Path(__file__).read_bytes())))
    # storm.mjs checks the address and every member, including the new source binding.
    manifest = encode({name:sha(data) for name, data in sorted(files.items())})
    files['manifest.json'] = manifest
    dest = parent.parent/sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=parent.parent) as temp:
            stage = Path(temp)/'edition'
            stage.mkdir()
            for name, data in files.items():
                (stage/name).write_bytes(data)
            stage.rename(dest)
    if set(dest.iterdir()) != {dest/name for name in files} or any((dest/name).read_bytes()!=data for name,data in files.items()):
        raise ValueError('damaged Cove edition')
    if tree(parent) != before:
        raise ValueError('changed Storm parent edition')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    print(build(parser.parse_args().work))
