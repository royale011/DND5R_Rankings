"""Pinned ordinary arrow units and a narrow derived-edition install hook."""
from pathlib import Path
import json
import shutil
import tempfile
from . import party_edition
from .live_pilot import ROOT,HERE,encode,sha,tree,write,refresh_runtime_manifests
from .module_loot_review import Sources,at

SOURCE='59e39dfbedd660ddaa044eed05972fe52c1b1f0c'
PINS={
 'ammunition':('items-base.json','/itemProperty/3','0c8d781a9d5d1b2b2ec3f4475626a50711463bc8581d1f742cda4edab3c683ac'),
 'arrow':('items-base.json','/baseitem/5','40067eb6c2e299279ef5096de20124c0b466573b65aca198bec63425b27dad63'),
 'pack':('items-base.json','/baseitem/7','f6cc8fa608fd86b395a82e44239d6404db41786297f39879c54155984c830857'),
 'shortbow':('items-base.json','/baseitem/177','b24452deecf7c5a3da9d44e1fc16a4e6f76f749ee33ded7861871ecb3496dd4b'),
 'healerKit':('items.json','/item/1015','489345f0187531259561a1f09b66dad03a4bf2b998dd40785bc914c311d28d5b'),
}


def evidence():
    source=Sources(ROOT,SOURCE);rows={}
    for name,(file,pointer,expected) in PINS.items():
        path='5etools-src/data/'+file;row=at(source.read(path),pointer)
        party_edition.require(sha(encode(row))==expected,'review changed ammunition source: '+name)
        rows[name]={'ref':party_edition.source_ref(path,pointer,{'source':'XPHB','name':row.get('name',name)}),'objectSha256':expected}
    return {'edition':'source-ammunition-quantity-v1','sourceCommit':SOURCE,'rules':rows,
        'scope':'Actual ordinary arrow ready-stock quantity only; weapon/action/target and recovery effects are not granted.'}


def install(work,base):
    """Add source-qualified arrow payments; preserve original Party/Actor/IO."""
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
        # The caller builds its base with the matching combined inventory;
        # this hook never overwrites an older/unrelated shared implementation.
        party_edition.require((adv/'casting_inventory.mjs').read_bytes()==(HERE/'casting_inventory.mjs').read_bytes(),
            'base edition needs the current combined ordinary quantity inventory')
        shutil.copyfile(HERE/'ammunition.mjs',adv/'ammunition.mjs');write(adv/'ammunition-rules.json',encode(rules))
        refresh_runtime_manifests(dest);manifest=encode(tree(dest));out=work/sha(manifest);write(dest/'manifest.json',manifest)
        if out.exists():party_edition.require(tree(out)==tree(dest),'changed derived ammunition edition')
        else:dest.rename(out)
    party_edition.require(tree(base)==before,'changed parent edition')
    return out
