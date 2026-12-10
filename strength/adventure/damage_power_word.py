"""Pinned XPHB Power Word Kill and a deliberately small death-resolution scope."""
import json
from pathlib import Path
from .live_pilot import ROOT, encode, sha

ROWS = {
    'spell': ('5etools-src/data/spells/spells-xphb.json', '/spell/267', '557f37f423b7878c1d40cd582070b56a62e92ff08b4a17829dfac5a197da70f9'),
    'dead': ('5etools-src/data/variantrules.json', '/variantrule/50', '3fe028e0e0cabd3e5369a355a782b5626be291a462eaba1f4035769a21320a73'),
    'deathWard': ('5etools-src/data/spells/spells-xphb.json', '/spell/91', '9aba1d37a8b8c2e188e7ca0affaa2d9c64d73e78d8b8e90014dc1f300a2ea121'),
    'Fire Giant': ('5etools-src/data/bestiary/bestiary-mm.json', '/monster/140', '866eec970a56b847c878336ce0ee296bdc864bf35fe05821694b07e3dcdc3504'),
    'Iron Golem': ('5etools-src/data/bestiary/bestiary-mm.json', '/monster/238', '52667c26dce437e083fb42b4c8e17f2bdae01ff8df3b8d3b09612182eae81229'),
    'Vecna the Archlich': ('5etools-src/data/bestiary/bestiary-veor.json', '/monster/63', '4d3e55d2c92a0b1b464ef962e5af754c0c0b62105e1e714283537fb5f1ed71db'),
}


def rules(packet):
    refs, rows = {}, {}
    for name, (path, pointer, digest) in ROWS.items():
        raw = (ROOT/path).read_bytes()
        row = json.loads(raw)
        for part in pointer.split('/')[1:]:
            row = row[int(part)] if isinstance(row, list) else row[part]
        if sha(encode(row)) != digest:
            raise ValueError('unreviewed Power Word Kill source: '+name)
        rows[name] = row
        refs[name] = dict(path=path, pointer=pointer, sha256=sha(raw), rowSha256=digest,
                          sourceId=row['source']+':'+path+'#'+pointer, name=row['name'])
    spell = rows['spell']
    if not (spell['name']=='Power Word Kill' and spell['level']==9 and spell['components']=={'v':True}
            and spell['time']==[dict(number=1,unit='action')] and spell['range']['distance']==dict(type='feet',amount=60)
            and spell['duration']==[dict(type='instant')]):
        raise ValueError('changed Power Word Kill transaction')
    targets = {}
    for name in ('Fire Giant','Iron Golem','Vecna the Archlich'):
        native = packet['world']['monsters'].get(name)
        if not native or (native['name'],native['source'],native['hp'])!=(rows[name]['name'],rows[name]['source'],rows[name]['hp']['average']):
            raise ValueError('unreviewed native Power Word Kill target: '+name)
        # These exact source rows have no conditional psychic defenses. Check
        # the fields actually consumed by the native psychic damage executor;
        # the packet's ordinary source body is not an authority to invent one.
        if ('psychic' in native['immune']) != (name == 'Iron Golem') or 'psychic' in native['resist']:
            raise ValueError('native psychic defense differs from pinned source: '+name)
        targets[name] = dict(ref=refs[name], nativeTemplate=native,
            status='unbound' if name=='Vecna the Archlich' else 'plain-source-target',
            unresolved=['Dread Counterspell actual interruption','Undying death and later reformation'] if name=='Vecna the Archlich' else [])
    return dict(edition='power-word-kill-source-v1', producerSha256=sha(Path(__file__).read_bytes()),
                spell=refs['spell'], refs=refs, threshold=100, dice=[12,12], rangeFeet=60,
                nativeFormula=[9,12,12,0,0,'auto','psychic',False,1,60], targets=targets,
                scope='Current-body death or psychic damage only; no additional effects/casting interruptions without an actual authority witness. No permanent-defeat inference.',
                namedRestriction='VEoR Vecna has Dread Counterspell and Undying, not a prohibition on casting Power Word Kill. These unresolved effects become a paid execution gap, never a selection ban.',
                sourceText={name:rows[name].get('entries',rows[name].get('trait')) for name in ('spell','dead','deathWard','Vecna the Archlich')})
