"""Pinned public rules and a narrow install hook for physical custody events."""
from pathlib import Path
import json
import shutil
import tempfile
from . import party_edition
from .live_pilot import ROOT,HERE,encode,sha,tree,write,refresh_runtime_manifests
from .module_loot_review import Sources,at

SOURCE='59e39dfbedd660ddaa044eed05972fe52c1b1f0c'
PINS={
 'unconscious':('conditionsdiseases.json','/condition/29','d5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'),
 'incapacitated':('conditionsdiseases.json','/condition/13','df82dcac74cf85647cb27c56180bbe7d5f3e36b4136e88717b4a1473727b1c9f'),
 'exhaustion':('conditionsdiseases.json','/condition/7','8f0c39fe8ea53634c2f6d39f47b55b05a81f1b5f0c0cb6f95dc7adc02d42a3ae'),
 'zeroHp':('book/book-xphb.json','/bookData/0/data/1/entries/17/entries/9','cb728a1d79a4f986d12c2954d16ded420c421f558e6f3056a1b2257d0d210dcf'),
 'shield':('items-base.json','/baseitem/175','06f3c5a68434728fca40671cdace8b18504d40df97c94b6d466eb7f17e9cf0df'),
 'shieldTiming':('book/book-xphb.json','/bookData/0/data/6/entries/4/entries/4/rows/15/0','e9af12003d6b2ae69bd3d16840b9b5576f77259bea64f6d9cc3f0d56ae09b538'),
 'mageArmor':('spells/spells-xphb.json','/spell/216','2f279cbeb120b134c4a29ad92ccc97a127cf933dd1cef433423d4b9503d85bab'),
 'dead':('variantrules.json','/variantrule/50','3fe028e0e0cabd3e5369a355a782b5626be291a462eaba1f4035769a21320a73'),
}


def evidence():
    source=Sources(ROOT,SOURCE);rows={}
    for name,(file,pointer,expected) in PINS.items():
        path='5etools-src/data/'+file;row=at(source.read(path),pointer)
        party_edition.require(sha(encode(row))==expected,'review changed custody source: '+name)
        rows[name]={'ref':party_edition.source_ref(path,pointer,{'source':'XPHB','name':row.get('name',name)}),'objectSha256':expected}
    return {'edition':'source-custody-events-v1','sourceCommit':SOURCE,'rules':rows,
        'scope':'Actual loose-item custody only; current body/exception/shield facts are private scene input. No full condition, armor don/doff or exact-coordinate engine.'}


def install(work,base):
    """Derive an existing Party/scene edition without changing its Actors/IO."""
    work=Path(work).resolve();base=Path(base).resolve()
    party_edition.require(not work.is_relative_to(ROOT),'external derived work required')
    work.mkdir(parents=True,exist_ok=True);before=tree(base);rules=evidence()
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest=Path(tmp)/'edition';shutil.copytree(base,dest);(dest/'manifest.json').unlink();adv=dest/'adventure'
        packet=json.loads((dest/'packet.json').read_bytes());refs={r['sourceId']:r for r in packet['sources']}
        for row in rules['rules'].values():
            ref=row['ref'];party_edition.require(ref['sourceId'] not in refs or refs[ref['sourceId']]==ref,'source alias changed')
            refs[ref['sourceId']]=ref
        packet['sources']=list(refs.values());(dest/'packet.json').write_bytes(json.dumps(packet,ensure_ascii=False,separators=(',',':')).encode())
        shutil.copyfile(HERE/'custody_events.mjs',adv/'custody_events.mjs');write(adv/'custody-event-rules.json',encode(rules))
        refresh_runtime_manifests(dest);manifest=encode(tree(dest));out=work/sha(manifest);write(dest/'manifest.json',manifest)
        if out.exists():party_edition.require(tree(out)==tree(dest),'changed derived custody edition')
        else:dest.rename(out)
    party_edition.require(tree(base)==before,'changed parent edition')
    return out
