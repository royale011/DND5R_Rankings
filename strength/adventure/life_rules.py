"""Reviewed transforms on *generated* PartyBattle code. Never patch the source tree."""
import json

from .live_pilot import HERE, ROOT, encode, sha
from .module_loot_review import Sources, at
from .native_edition import once

PINS = {
    'actors.mjs': '9695ea0547dac99a84d59d0fd8cc905e37c16b2c416207cf6768d22527a266f7',
    'routes.mjs': 'f20f5d8b00eea4b0117e59693bfe377e7a4b9957e059c181170c6e40015b2b6c',
    'combat.mjs': '1d92e783e6efd1f7e15da8430403cb6a52341966c5b6fb7e75e78c8147af5e7b',
    'high.mjs': '814ec4dfc615ca95738bce0460ce45c654c41dd85c4b06b8848e013fa68f15fb',
    'party_source.mjs': '874d6e4df5d92bdb143346b2a7a237e1d0ed23ada8a262a63643eea544f4582e',
    'native_payments.mjs': '494573c17ee8f9880a12f65c7530f76b413f627185d237b933a0b25d73ede5d1',
}
EDITION = 'adventure-party-battle-life-v1'
IMPORT = b"import {automaticFailure} from './life_runtime.mjs';\n"


def evidence():
    pins = json.loads((HERE/'life_rules.json').read_bytes())
    source = Sources(ROOT, pins['sourceCommit'])
    rows = {}
    for name, (file, ptr, expected) in pins['rules'].items():
        path = '5etools-src/data/' + file
        row = at(source.read(path), ptr)
        if sha(encode(row)) != expected:
            raise ValueError('changed life rule ' + name)
        rows[name] = dict(name=row['name'], path=path, pointer=ptr, sha256=source.document_hashes[path],
                          rowSha256=expected, sourceId=f'XPHB:{path}#{ptr}')
    return dict(sourceCommit=source.commit, rules=rows)


def actor(b):
    # Keep arg 3 (barrier already resisted) and the entire positive-HP path,
    # including its positive-HP massive-damage test and post-hit callbacks.
    b = once(b, b'hit(amount,dice,alreadyResisted=false) {\n    if(!amount||this.hp<=0)return;',
             b'hit(amount,dice,alreadyResisted=false,{critical=false}={}) {\n    if(this.dead||!(amount>0))return;')
    anchor = b'amount=damageAfterBarrier(this,amount,alreadyResisted);\n    if(!amount)return;'
    b = once(b, anchor, anchor + b'\n    if(this.hp===0)return injureAtZero(this,amount,critical);')
    anchor = b'this.dead=this.failures>=3;this.stable=this.successes>=3;'
    b = once(b, anchor, anchor + b'\n    if(this.stable)this.successes=this.failures=0;')
    return b"import {injureAtZero} from './life_runtime.mjs';\n" + b


def combat(b):
    # reaction receives the actual attack result after the attack reroll.
    b = once(b, b'else a.hit(amount,d,a.rageOn&&physical||grim);',
             b'else a.hit(amount,d,a.rageOn&&physical||grim,{critical});')
    anchor = b'function partySave(day,i,d,dc,modifier,attribute,ctx={}){'
    b = once(b, anchor, anchor + b'\n  if(automaticFailure(day.party[i],attribute))return false;')
    b = once(b, b"const evasion=(b.p.cls==='Rogue'||b.p.cls==='Monk')&&b.p.level>=7;",
             b"const evasion=b.hp>0&&!b.dead&&!b.incapacitated&&!b.special?.incapacitated&&(b.p.cls==='Rogue'||b.p.cls==='Monk')&&b.p.level>=7;")
    return IMPORT + b


def routes(b):
    anchor = b'export function dexHalf(d,a,damage,test){'
    return IMPORT + once(b, anchor, anchor + b'\n  if(automaticFailure(a,1))return damage;')


def high(b):
    # These two callers also have a non-routes, non-Evasion branch.
    for target, day in [(b'a', b'day'), (b'target', b'd')]:
        anchor = b':(barbsTest(' + target + b',' + day + b'.r,20,' + target + b'.p.save[1])?'
        b = once(b, anchor, b':(!automaticFailure(' + target + b',1)&&' + anchor[2:])
    return IMPORT + once(b, b'if(hit(face))a.hit(d.r.sum(face===20?6:3,8)+7,d.r);',
                         b'if(hit(face))a.hit(d.r.sum(face===20?6:3,8)+7,d.r,false,{critical:face===20});')


def install(dest, packet):
    trial = (dest/packet['nativePath']).parent
    adv = dest/'adventure'
    files = {}
    for path, transform in [(trial/'actors.mjs', actor), (trial/'combat.mjs', combat),
                            (trial/'routes.mjs', routes), (trial/'high.mjs', high),
                            (adv/'party_source.mjs', lambda b: once(b, b'adventure-party-battle-v2', EDITION.encode())),
                            (adv/'native_payments.mjs', lambda b: once(b, b'hp:a.hp,maxHp:a.p.hp,',
                             b'hp:a.hp,maxHp:a.p.hp,stable:a.stable,successes:a.successes,failures:a.failures,'))]:
        old = path.read_bytes()
        if sha(old) != PINS[path.name]:
            raise ValueError(f'unreviewed parent module {path.name}: {sha(old)}')
        new = transform(old)
        path.write_bytes(new)
        files[path.relative_to(dest).as_posix()] = dict(before=sha(old), after=sha(new))
    return files
