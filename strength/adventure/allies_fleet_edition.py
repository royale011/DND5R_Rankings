"""Install 3C fleet as a child of the immutable AUD transit episode."""
import json
from pathlib import Path
import shutil
import tempfile

from . import allies_edition, allies_fleet_rules, party_edition
from .live_pilot import HERE, ROOT, encode, sha, tree, write
from .native_edition import once

TRANSIT = '038a59c42cb92a5fc30134a1a18654e55686cdf01ac98c0a063b8681bfc84cc9'
MECHANISMS = 'f3a617d28200ecdb86c3cff749ff6d4a101b6e0acc2379e2b3e3c1c0f2b30b41'
CONTRACT = '8ef177b843319433c9ba6a93e0fb8f846a2d1c9c7f06d78562dbb0a401ad76d7'
OBJECTIVES = 'ad9dfbf7d4bf3e1ac97d71eaf17505e999392afa2362c9750c83f7103c21abcd'


def hook(raw):
    """Opt-in bindings in the installed child only; keep the parent default API."""
    if sha(raw) != TRANSIT:
        raise ValueError('unreviewed transit parent')
    for old, new in (
        (b"...(id==='warlock'?", b"...(extension&&id==='wizard'?{scribing:{bookId:'wizard-book',workZone:V4,sourceRef:setting}}:{}),...(id==='warlock'?"),
        (b'unreadable=[]}={}', b'unreadable=[], extension=null}={}'),
        (b'noteInformation({clock,at,able,aware,pcs})', b"noteInformation({clock,at,able,aware,pcs,senses:extension?['sight','hearing']:undefined})"),
        (b'const ritual=ritualBinding', b'const fleet=extension?.({party,pcs,clock,at,able,aware,member,inventory,dice,knowledge,host:()=>session});\n  const ritual=ritualBinding'),
        (b'...ritual.adapters,...notes.adapters,...objects,walk', b'''...[...ritual.adapters,...notes.adapters,walk].map(a=>{
    if(!fleet)return a;
    if(a.id==='request-ritual')return {...a,resolve:ctx=>fleet.mageConsent()?a.resolve(ctx):{ok:false,reason:'no accepted Yev audience'}};
    if(!['mage-work','follow-notes','walk'].includes(a.id))return a;
    return {...a,observes:['passage'],resolve:ctx=>fleet.transitEffects(a.resolve(ctx))};
  }),...objects'''),
        (b'world,saves];', b'world,saves,...(fleet?.adapters??[])];'),
        (b'})),...magi];', b'})),...magi,...(fleet?.actors??[])];'),
        (b"ref(id===MOUTH?'ritual':'tower')})),", b"ref(id===MOUTH?'ritual':'tower')})).concat(fleet?.zones??[]),"),
        (b"sourceRef:ref('tower')})),\n    sourceSnapshot", b"sourceRef:ref('tower')})).concat(fleet?.edges??[]),\n    entities:fleet?.entities??[],finishRest:fleet?.finishRest??null,\n    sourceSnapshot"),
        (b'verification:{sourceRef:setting}', b'verification:{sourceRef:setting,...fleet?.verification}'),
        (b'const zone=at(actorId);return', b'const zone=at(actorId);if(fleet&&pcs.includes(actorId)){const local=fleet.visible(actorId);if(local)return local;}return'),
        (b"adapterId:saves.id,sourceRef:saves.sourceRef})):[])]", b"adapterId:saves.id,sourceRef:saves.sourceRef})):[]),...(fleet?.events??[])]"),
        (b"knowledge.identities('entry');", b'''knowledge.identities('entry');
  if(fleet)fleet.attach();'''),
        (b"check(live||to<=42,'gap: beyond authored notes encounter');", b"check(live||to<=42||fleet?.safeBeyondNotes(),'gap: beyond authored notes encounter');"),
        (b'view:()=>session.view(id).observation,', b'''view:()=>fleet?.sleeping(id)?fleet.asleepView(id):session.view(id).observation,
    ...(fleet?{prepare:spells=>fleet.prepare(id,spells),openTurn(){
      if(session.currentTurn(id))return;
      check(able(id)&&!fleet.sleeping(id),'actor cannot start an exploration turn');
      check(session.nextOwnTurnAt(id)===clock(),'wait for next own turn');
      session.scheduleOwnTurn({actorId:id,at:clock(),sourceRef:edition.turns.rules.yourTurn.sourceId});
      advance(clock());
    }}:{}),'''),
        (b'candidates(){const out=[]', b'candidates(){if(fleet?.sleeping(id))return [];const out=[]'),
        (b'check(entry.place===contact(id)', b"check(!fleet?.sleeping(id),'actor is asleep');\n      check(entry.place===contact(id)"),
        (b'notes:notes.history}', b'notes:notes.history,...fleet?.authority}'),
    ):
        raw = once(raw, old, new)
    return raw


def build(work):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('need an external workspace')
    rules = allies_fleet_rules.sources()
    base = allies_edition.build(work)
    before = tree(base)
    if (before['adventure/allies_transit.mjs'] != MECHANISMS
            or sha((HERE/'card_contracts.mjs').read_bytes()) != CONTRACT
            or sha((HERE/'objectives.mjs').read_bytes()) != OBJECTIVES):
        raise ValueError('unreviewed mechanisms or card contract')
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        patched = hook((adv/'allies.mjs').read_bytes())
        (adv/'allies.mjs').write_bytes(patched)
        mechanisms = adv/'allies_transit.mjs'
        raw = once(mechanisms.read_bytes(), b'noteInformation({clock,at,able,aware,pcs})',
                   b"noteInformation({clock,at,able,aware,pcs,senses=['sight']})")
        raw = once(raw, b"scope:at(actor),senses:['sight']", b'scope:at(actor),senses')
        mechanisms.write_bytes(raw)
        packet = json.loads((dest/'packet.json').read_bytes())
        refs = {r['sourceId']: r for r in packet['sources']}
        for row in rules.values():
            ref = row['ref']
            if not party_edition.same(refs.setdefault(ref['sourceId'], ref), ref):
                raise ValueError('fleet source alias conflict')
        packet['sources'] = list(refs.values())
        (dest/'packet.json').write_bytes(encode(packet))
        for name in ('allies_fleet.mjs', 'allies_fleet_policy.mjs', 'card_contracts.mjs', 'objectives.mjs'):
            shutil.copyfile(HERE/name, adv/name)
        write(adv/'allies-fleet.json', encode(dict(parent=base.name, sourceCommit=allies_edition.SOURCE,
              rules=rules, transitBefore=TRANSIT, transitAfter=sha(patched), mechanismsBefore=MECHANISMS,
              mechanismsAfter=sha(raw), rankEligible=False)))
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        if out.exists():
            if tree(dest) != tree(out):
                raise ValueError('changed addressed fleet episode')
        else:
            dest.rename(out)
    if tree(base) != before:
        raise ValueError('transit parent changed')
    return out
