"""Build the isolated native item-custody edition and run its availability check."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import module_loot_review as review, party_edition, rmi_edition, turn_rules
from .live_pilot import HERE, ROOT, encode, refresh_runtime_manifests, sha, tree, write
from .native_edition import once

PICKS = {'Wizard': 'Wizard:6:0:0:0:0', 'Artificer': 'Artificer:6:0:0:0:0',
         'Rogue': 'Rogue:6:0:0:0:0', 'Wizard3': 'Wizard:3:0:0:0:0', 'Rogue3': 'Rogue:3:0:0:0:0'}
RMI_WAND = 'Wand of Magic Missiles|XDMG'


def pinned(path, digest):
    path = (ROOT / path).resolve()
    party_edition.require(path.is_relative_to(ROOT), 'loot source escapes public root')
    raw = path.read_bytes()
    party_edition.require(sha(raw) == digest, 'changed loot input: ' + path.name)
    return json.loads(raw)


def evidence():
    pins = json.loads((HERE / 'adventure_loot_sources.json').read_bytes())
    catalogue = pinned(review.CATALOGUE, pins['reviewSha256'])
    index = pinned(str(Path(review.CATALOGUE).with_name('module-loot-index.json')), pins['indexSha256'])
    review.validate_structure(catalogue)
    commit = pins['sourceCommit']
    party_edition.require(catalogue['sourceCommit'] == commit and all(c['sourceCommit'] == commit for c in index['cases']),
                           'mixed loot source editions')
    documents, refs = {}, {}
    source = review.Sources(ROOT, commit)

    def read(key, path, pointer, digest, doc_digest=None):
        if path not in documents:
            file = (ROOT / path).resolve()
            party_edition.require(file.is_relative_to(ROOT / '5etools-src' / 'data'), 'not a public loot source')
            doc = source.read(path)
            documents[path] = (source.document_hashes[path], doc)
        doc_hash, doc = documents[path]
        obj = review.at(doc, pointer)
        party_edition.require((doc_digest is None or doc_digest == doc_hash) and sha(encode(obj)) == digest,
                               'changed loot rule or module object: ' + key)
        refs[key] = dict(path=path, pointer=pointer, objectSha256=digest, documentSha256=doc_hash,
                         sourceCommit=commit, sourceId=path + '#' + pointer)
        return obj

    rows = {key: read(key, '5etools-src/data/' + path, *ref)
            for path, group in pins['objects'].items() for key, ref in group.items()}
    rows['shatter'] = read('shatter', '5etools-src/data/spells/spells-xphb.json', '/spell/303',
                           'a6a1131a6912448415bb485fc412edabce8a60ed361c4ee54e51d2a766cf4287')
    records = {r['id']: r for r in catalogue['records']}
    cases = {(c['card'], c['characterLevel']): c for c in index['cases']}

    def module(record_id):
        row = records[record_id]
        case = cases[row['card'], row['characterLevel']]
        party_edition.require(row['quantityAccountedBy'] is None and row['objects'], 'not new physical supply')
        for i, source_id in enumerate(row['sourceRefs']):
            ref = catalogue['sourceRefs'][source_id]
            read(record_id if i == 0 else f'{record_id}:{i}', ref['path'], ref['pointer'], ref['objectSha256'], ref['documentSha256'])
            party_edition.require(ref['path'] == case['sourcePath'], 'module record is outside its indexed book')
        return row['objects']

    defs = {}
    for key in ('healing', 'legacy-healing', 'wand', 'legacy-wand', 'pearl'):
        row = rows[key]
        defs[key] = dict(uid=row['name'] + '|' + row['source'], print=row['source'], rarity=row['rarity'],
                         charges=row.get('charges', 1 if key == 'pearl' else None), attune=row.get('reqAttune', False),
                         effect='wand' if key.endswith('wand') else 'pearl' if key == 'pearl' else 'healing')

    def scroll(key, spell):
        level = rows[spell]['level']
        print_ = rows[spell]['source']
        item_key = 'scroll2' if print_ == 'XPHB' else 'legacy-scroll' + str(level)
        r = rows[item_key]
        party_edition.require(r['spellScrollLevel'] == level, 'source spell and scroll rank differ')
        refs[key] = refs[item_key]
        defs[key] = dict(uid=r['name'] + '|' + r['source'], print=r['source'], rarity=r['rarity'],
                         spellUid=rows[spell]['name'] + '|' + print_, scrollLevel=level, charges=None, attune=False,
                         effect='copy-only' if print_ == 'XPHB' else 'unbound', spellRef=refs[spell])

    scroll('web-scroll', 'web')
    scroll('shatter-scroll', 'shatter')
    old_spells = {'Web': 'legacy-web', 'Spider Climb': 'legacy-spider', 'Alarm': 'legacy-alarm',
                  'Disguise Self': 'legacy-disguise', 'Enlarge/Reduce': 'legacy-enlarge', 'Shield': 'legacy-shield'}
    sites = {}
    for site, record_id in [('shrine', 'lexical:1E:0'), ('den', 'lexical:1E:1')]:
        sites[site] = []
        for obj in module(record_id):
            key = old_spells[obj['spell']] + '-scroll'
            party_edition.require(obj['kind'] == 'spell-scroll' and obj['castAtLevel'] is None, 'not ordinary legacy stock')
            scroll(key, old_spells[obj['spell']])
            sites[site].extend([key] * obj['physicalCount'])
    (completion,) = module('grant:kftgv-1c-completion')
    (opening,) = [x for x in module('grant:tofw-initial') if x['kind'] == 'magic-item-choice']
    party_edition.require(completion['per'] == 'party' and opening['per'] == 'character', 'wrong award identity')

    earned = []
    tiers = ['common', 'uncommon', 'rare', 'very rare', 'legendary']
    for levels, *counts, total in rows['earned']['rows'][:4]:
        a, b = map(int, re.match(r'(\d+)–(\d+)', levels).groups())
        party_edition.require(sum(map(int, counts)) == int(total), 'bad earned item count')
        earned.append(dict(min=a, max=b, counts=dict(zip(tiers, map(int, counts)))))
    initial = []
    for levels, _money, items in rows['initial']['rows']:
        a, b = map(int, levels.split('–'))
        initial.append(dict(min=a, max=b, counts={rarity.lower(): int(n) for n, rarity in
                           re.findall(r'(\d+) \{@filter ([A-Za-z ]+)\|items\|rarity=', items)}))
    return dict(refs=refs, earned=earned, initial=initial, defs=defs, sites=sites,
                overrides={'tofw': opening, 'vault': completion},
                inputs={'sourceCommit': commit, 'indexSha256': pins['indexSha256'], 'reviewSha256': pins['reviewSha256']},
                indexScopes=[{'card': c['card'], 'characterLevel': c['characterLevel'], 'book': c['book']} for c in index['cases']])


# Only the new generated edition gets this private insert/mutate port. Existing
# hand, book, RMI and custody rules still operate on the exact same instances.
BRIDGE = b'''  let lootHost = null;
  function bindLoot(host) {
    check(session===host&&host&&lootHost===null,'loot needs the sole actual session custody');
    lootHost=host;
    const external=id=>typeof id==='string'&&id.startsWith('external-loot:');
    const items=()=>[...stock.values()].filter(x=>external(x.id));
    const read=id=>external(id)?stock.get(id):null;
    const notReserved=id=>![...reservations.values()].some(r=>r.scrollId===id);
    return Object.freeze({
      inspect:id=>read(id)?copy(read(id)):null,
      items:()=>copy(items()),
      insertBatch(rows){
        now();
        check(new Set(rows.map(x=>x.id)).size===rows.length,'duplicate IDs in loot batch');
        for(const x of rows){
          check(external(x.id)&&!stock.has(x.id)&&!x.held&&
            (x.holder===null ? text(x.zone) : people.has(x.holder)&&x.zone===null)&&
            text(x.uid)&&text(x.sourceRef)&&x.quantity===1&&['plain','spell-scroll'].includes(x.kind),
            'invalid or replayed physical loot');
          exclusiveItem(x.id);
          if(x.kind==='spell-scroll')check(x.uid===`Spell Scroll (Level ${x.scrollLevel})|XDMG`&&text(x.spellUid)&&
            Number.isInteger(x.scrollLevel)&&x.scrollLevel>=1&&x.scrollLevel<=9,'exact native scroll needed');
        }
        for(const x of rows){insert(x);sessionCustody.get(host).set(x.id,custodyOwner);}
        for(const x of rows)notify('loot-admitted',{itemId:x.id,sourceRef:x.sourceRef});
      },
      recordTake(id,actorId,actionId){
        const at=now(),x=read(id),e=events.at(-1);
        check(x?.alive&&x.holder===actorId&&x.acquired===null&&e?.kind==='take'&&e.at===at&&
          e.itemId===id&&e.actorId===actorId&&e.actionId===actionId,'loot needs the actual first take');
        x.owner=x.provenance.subject;
        x.acquired={...x.provenance,actionId,at,holder:actorId};
        notify('loot-taken',{itemId:id,actorId,actionId,sourceRef:x.sourceRef});
      },
      change(id,{charges,attunedTo,endReason}={}){
        now();const x=read(id);
        check(x?.alive&&(endReason||notReserved(id)),'item not live or reserved for copying');exclusiveItem(id);
        if(charges!==undefined)x.charges=charges;
        if(attunedTo!==undefined)x.attunedTo=attunedTo;
        if(endReason){x.alive=false;x.holder=null;x.zone=null;x.held=false;x.attunedTo=null;x.endReason=endReason;}
        notify('loot-state',{itemId:id,sourceRef:x.sourceRef,charges,attunedTo,endReason});
      }
    });
  }
'''


def build(work):
    work = Path(work).resolve()
    party_edition.require(not work.is_relative_to(ROOT), 'loot build must be outside the repository')
    wizard_cantrips = ['Fire Bolt|XPHB', 'Light|XPHB', 'Mage Hand|XPHB', 'Ray of Frost|XPHB']
    plans = ['Alchemy Jug|XDMG', 'Cap of Water Breathing|XDMG', 'Goggles of Night|XDMG', 'Wand of Secrets|XDMG']
    history = dict(levels=[dict(level=i, learn=plans if i == 2 else [RMI_WAND] if i == 6 else [], replace=[])
                           for i in range(1, 7)], initialItems=[])
    packet = evidence()
    base = party_edition.build(work, list(PICKS.values()), rmi_choices={PICKS['Artificer']: history},
                              cantrip_choices={PICKS['Wizard']: wizard_cantrips, PICKS['Wizard3']: wizard_cantrips[:3],
                                               PICKS['Artificer']: ['Guidance|XPHB', 'Fire Bolt|XPHB']})
    before = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp) / 'edition'
        shutil.copytree(base, dest)
        (dest / 'manifest.json').unlink()
        adv = dest / 'adventure'
        native = json.loads((dest / 'packet.json').read_bytes())['nativePath']
        turn_rules.install_battle(dest, adv, native)
        # A dedicated item rest explicitly declines the optional class feature.
        # The ordinary native rest keeps its actual slot and use accounting.
        actor = dest / native
        old = b"if(this.p.cls==='Wizard'&&!this.used.has('recovery'))"
        body = once(actor.read_bytes(), old, old[:-1]+b"&&!dedicatedFocus.has(this))")
        actor.write_bytes(body + b"""
const dedicatedFocus=new WeakSet();
export function applyDedicatedRest(actor,apply){
  if(dedicatedFocus.has(actor))throw Error('recursive dedicated rest');
  dedicatedFocus.add(actor);
  try{return apply();}finally{dedicatedFocus.delete(actor);}
}
""")
        path = os.path.relpath(actor, adv).replace(os.sep, '/')
        write(adv / 'loot-rest.mjs', ('export {applyDedicatedRest} from '+json.dumps(path)+';\n').encode())
        write(adv / 'loot-session.mjs', rmi_edition.mechanism_session()[0])
        inventory = adv / 'casting_inventory.mjs'
        body = inventory.read_bytes()
        body = once(body, b'  return Object.freeze({forActor,adapters,bindSession,evidenceIdentity,',
                    BRIDGE + b'  return Object.freeze({forActor,adapters,bindSession,bindLoot,evidenceIdentity,')
        inventory.write_bytes(body)
        healing = os.path.relpath((dest / native).with_name('healing.mjs'), adv).replace(os.sep, '/')
        write(adv / 'loot-healing.mjs', ('export {healAmount} from ' + json.dumps(healing) + ';\n').encode())
        write(adv / 'loot-evidence.json', encode({**packet, 'picks': PICKS}))
        shutil.copyfile(HERE / 'adventure_loot.mjs', adv / 'adventure_loot.mjs')
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out) == tree(dest), 'changed addressed loot edition')
        else:
            dest.rename(out)
    party_edition.require(tree(base) == before, 'changed ancestor party edition')
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, required=True, help='external scratch directory')
    p.add_argument('--build-only', action='store_true')
    args = p.parse_args()
    out = build(args.work)
    if args.build_only:
        print(out)
    else:
        subprocess.run(['node', '--v8-pool-size=1', str(out / 'adventure/adventure_loot.mjs'), '--diagnostic'], check=True)


if __name__ == '__main__':
    main()
