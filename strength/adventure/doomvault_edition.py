"""Source-bound 2E glyph keys and gates, with conditional rooms 33/31 approaches.

python -m strength.adventure.doomvault_edition --work /tmp/doomvault
No published result or shared source module is edited.
"""
import argparse
import json
from pathlib import Path
import tempfile

from . import party_edition, turn_rules, relocation_edition
from .live_pilot import ROOT, HERE, encode, sha, tree
from .native_edition import once

PICKS = [f'{c}:{level}:0:0:0:0' for level in (9,10) for c in ('Wizard','Cleric','Warlock','Rogue')]
PINS = {'Dash': ['actions.json','/action/6','321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc'],
'Commoner': ['bestiary/bestiary-mm.json',
              '/monster/86',
              'e4e875a5bb8ce4a55b9ecf24a58513041846c1dd2cb9e4e6fc7dd74dc3486a96'],
 'Detect Magic': ['spells/spells-xphb.json',
                  '/spell/96',
                  '8d2dc342103b5a1ff9feca40a7cd54b09b5e7985cd17330c5b1701330b237415'],
 'Dimension Door': ['spells/spells-xphb.json',
                    '/spell/99',
                    '15b4889caf4d9360e662431bfd36698fec60222841fa7048c153fe62e309eb8a'],
 'Dispel Magic': ['spells/spells-xphb.json',
                  '/spell/103',
                  '124d48b815d7ae1acdbdd52f7c3d1159b92f9f86dcacba89b9f6f40895741837'],
 'Dread Warrior': ['bestiary/bestiary-tftyp.json',
                   '/monster/13',
                   '59cfb3685bcc2e3bf01b403368ed6a3d850f4ebd3a0f79949a317f7147b22128'],
 'Gnoll': ['bestiary/bestiary-mm.json',
           '/monster/192',
           '5c72c95e7e42a2f3964d82dd86f3f45782d367a82b0228ca44bb6217eda48e76'],
 'Half-Elf': ['bestiary/template.json',
              '/monsterTemplate/23',
              'c088999c83a0ba6f56683e4125afd1bd29d47de7e6f8ee0d129582042e7d9a79'],
 'Healing Word': ['spells/spells-xphb.json',
                  '/spell/180',
                  '741ab26ef073d5ff4c029f5ecf6797ae9735fa5a784dc81e7786358799b9c6c7'],
 'Help': ['actions.json', '/action/21', 'de4ece3fff7adf4f0b08a4ee6f16168d3c563c1344c17e76ca622567e82e5c88'],
 'Kelson Darktreader': ['bestiary/bestiary-tftyp.json',
                        '/monster/54',
                        'edde26700a5c62e06049d345a39db6344ff4c87a9f9c6dcf0b03cf11a16c2302'],
 'Long Rest': ['variantrules.json',
               '/variantrule/147',
               '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'],
 'Necromancer': ['bestiary/bestiary-vgm.json',
                 '/monster/86',
                 'd9fbf6766daa32c7014abadb8d8d6a8ae3898a5044d687454b9742f17e6fb623'],
 'Orc': ['bestiary/bestiary-mm.json',
         '/monster/297',
         'd720d044b0dc652c14ae4c16d3235ffa0efff9a62c65c16920107b7e80cf5502'],
 'Passwall': ['spells/spells-xphb.json',
              '/spell/255',
              '642832a0034bea98f089283849fad536ba0a2dd5bde715cf971035f829f92a07'],
 'Phaia': ['bestiary/bestiary-tftyp.json',
           '/monster/74',
           '03884602d903193342e3b344cd64286ea068da2e909d620db32d3a5a52281856'],
 'Prone': ['conditionsdiseases.json',
           '/condition/23',
           '0a991aba5476f5d5cea8df2d924673346311a9492a7d92cb981d9e25eff68137'],
 'Short Rest': ['variantrules.json',
                '/variantrule/195',
                '3d5bd4a9cef1c5f5969b0678efc54ee84ec456d4865da3eb2b0a764ea4a824cd'],
 'Study': ['actions.json', '/action/41', 'f69ae7f360444c6f383aa9bc2e8994eb9ffe01c205eb22bd654e9d70b761bb1a'],
 'Thayan Warrior': ['bestiary/bestiary-tftyp.json',
                    '/monster/116',
                    'f61103922d1faf354a9630f9f39589331f63988861190fe5772f634fac4fa884'],
 'Unconscious': ['conditionsdiseases.json',
                 '/condition/29',
                 'd5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'],
 'Utilize': ['actions.json', '/action/46', 'a4d0209a477e9044bc3687badd5af090f100ab754eafb14d2a7cdcbec7962bbe'],
 'area101': ['adventure/adventure-tftyp-dit.json',
             '/adventureData/0/data/1/entries/15/entries/5/entries/1',
             '964414ed359e95e127b9beabfef6d9b3d5f42a4ec3727f34f0a08b8c456cc1f0'],
 'area31': ['adventure/adventure-tftyp-dit.json',
            '/adventureData/0/data/1/entries/9/entries/5/entries/1',
            'bee33eef7cd2337130cddc4cbdd7343a15d46bbdf7b387ea82ffc51269b3bdf6'],
 'area32': ['adventure/adventure-tftyp-dit.json',
            '/adventureData/0/data/1/entries/9/entries/5/entries/2',
            '3ceb1bad7b1bf0c302b11870fdff1e7f98a4879c648afc76d96bb0ec002223b9'],
 'area33': ['adventure/adventure-tftyp-dit.json',
            '/adventureData/0/data/1/entries/9/entries/6/entries/1',
            '22098111d3e8a943c828541eb2406ebf9aa9cc6378ba66ed655cfe949b3fd4a8'],
 'area34': ['adventure/adventure-tftyp-dit.json',
            '/adventureData/0/data/1/entries/9/entries/6/entries/2',
            '295445865051e998bed7a6f949aacd99bf3383ab48ba1e6e2b842f119f585bc1'],
 'area35': ['adventure/adventure-tftyp-dit.json',
            '/adventureData/0/data/1/entries/9/entries/6/entries/3',
            'cb5cae8829e6958b3041d4e16005d19840aea9152c90acfb663856f3ec57dd87'],
 'barriers': ['adventure/adventure-tftyp-dit.json',
              '/adventureData/0/data/1/entries/5/entries/4/entries/3',
              '4f47aab11fd3212f4dfb59f4f4dc5d3b0313043dc08f0b5aba04f7698172e074'],
 'black-gates': ['adventure/adventure-tftyp-dit.json',
                 '/adventureData/0/data/1/entries/5/entries/4/entries/4/entries/3',
                 '7a3e619e692a7d0b87a5a9489b36867131b1bc1d2d0abd3658914b9a2a88edd1'],
 'character-death': ['adventure/adventure-tftyp-dit.json',
                     '/adventureData/0/data/1/entries/5/entries/8',
                     '4524385d791551a61591ecb3d3bee602c7811d8db8979ac40c93ecaefc032ca3'],
 'contact-stones': ['adventure/adventure-tftyp-dit.json',
                    '/adventureData/0/data/1/entries/5/entries/4/entries/5/entries/3',
                    '296e4f6e2ba42667d7e1bc00a734fd3a3a5fb0e52b7535980b78864f5e788951'],
 'damage': ['book/book-xphb.json',
            '/bookData/0/data/1/entries/17/entries/2',
            '818f632b060c1286a726928fe2e6364dfe004582e89204ff98b8a0e4344e2f91'],
 'entries': ['adventure/adventure-tftyp-dit.json',
             '/adventureData/0/data/1/entries/5/entries/4/entries/4/entries/5',
             '6376b09d11607450054406313d5fc353146165bc1683b557118660013609061c'],
 'extraction-keys': ['adventure/adventure-tftyp-dit.json',
                     '/adventureData/0/data/1/entries/5/entries/4/entries/4/entries/7',
                     '6388dfc888ca0df91a91a7b6e082eb35ea7b75e398a2846c39f4032c3e143dd3'],
 'extraction-stones': ['adventure/adventure-tftyp-dit.json',
                       '/adventureData/0/data/1/entries/15/entries/3/entries/0/entries/4',
                       '101bfcad75f07a1353697c689c7f653744d418067b2b35f647f8510721ba42c9'],
 'gate-features': ['adventure/adventure-tftyp-dit.json',
                   '/adventureData/0/data/1/entries/5/entries/4/entries/4/entries/1',
                   '0c9f1cab7fafb962ebc7bf84c0fcd44f23dec6767ffee3a11e290a9392489109'],
 'gatehouse': ['adventure/adventure-tftyp-dit.json',
               '/adventureData/0/data/1/entries/5/entries/4/entries/4/entries/4',
               'eb84358a8cdf2a099f60fddd62a3b33f135cffc24b373e505ec36ac31c477b19'],
 'introduction': ['adventure/adventure-tftyp-dit.json',
                  '/adventureData/0/data/1/entries/6',
                  'a658036148d3c808e2e0d4009980dc8c4f0e29eaa91aa89e79ecb5a05a03063d'],
 'keys': ['adventure/adventure-tftyp-dit.json',
          '/adventureData/0/data/1/entries/5/entries/4/entries/4/entries/6',
          '94a2b561e24c5afcc7b174c5a410b3a8dc5f851f5b215cad4280ac3e3c3db684'],
 'life': ['book/book-xphb.json',
          '/bookData/0/data/1/entries/17/entries/9',
          'cb728a1d79a4f986d12c2954d16ded420c421f558e6f3056a1b2257d0d210dcf'],
 'lore': ['adventure/adventure-tftyp-dit.json',
          '/adventureData/0/data/1/entries/5/entries/9',
          'c099451634a91dc84679f5a1133473091a1dd47af5dd1b43e19b5215a58a9cd1'],
 'resting': ['adventure/adventure-tftyp-dit.json',
             '/adventureData/0/data/1/entries/5/entries/6',
             '7ffb736d6c5111c560bc4a569b029e9ce0d309074dea8ca3b85bf067ba4a7abe'],
 'vault-final': ['adventure/adventure-tftyp-dit.json',
                 '/adventureData/0/data/1/entries/15/entries/3/entries/1/entries/7',
                 'ed9ae996636221af78138006c242415c29eedd23ba0eed7c34e4eebb41752696'],
 'white-gates': ['adventure/adventure-tftyp-dit.json',
                 '/adventureData/0/data/1/entries/5/entries/4/entries/4/entries/2',
                 'd6e23cc283a240056ddb76ea7e2e9d927ff6b2b99c97c1d426402a73e726d110']}
CARD_SHA = 'abe93844731fb23543f70432b63b6e003f2e66b5a41a80a70b8304a503041f73'


def sources():
    docs, hashes, result = {}, {}, {}
    for name,(file,pointer,expected) in PINS.items():
        path='5etools-src/data/'+file
        if path not in docs:
            raw=(ROOT/path).read_bytes();docs[path]=json.loads(raw);hashes[path]=sha(raw)
        row=docs[path]
        for t in pointer.split('/')[1:]: row=row[int(t)] if isinstance(row,list) else row[t]
        if sha(encode(row))!=expected: raise ValueError('unreviewed Doomvault source: '+name)
        result[name]=dict(ref=path+'#'+pointer,sha256=expected,documentSha256=hashes[path],row=row)
    return result


def build(work):
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=True)
    rules=sources()
    native=party_edition.build(work,PICKS)
    frozen=tree(native)
    relocation=relocation_edition.build(work,PICKS)
    rb=json.loads((relocation/'relocation.json').read_bytes())
    if rb['native']!=native.name: raise ValueError('relocation created a different source party')
    packet=json.loads((native/'packet.json').read_bytes())
    turns=turn_rules.evidence(native,packet['nativePath'],parent=native.name)
    raw=(HERE/'session.mjs').read_bytes()
    session=turn_rules.session(raw,standalone=True)
    session=once(session,b'  nextEvent() {',b'  nextEventAt(){const t=this.#soon();return t===Infinity?null:t;}\n  nextEvent() {')
    card=(ROOT/'docs/work-notes/tier-adventure-days/cards.md').read_bytes()
    card=card[card.index(b'### 2E'):card.index(b'## T3')]
    if sha(card)!=CARD_SHA: raise ValueError('unreviewed 2E task card')
    files={n:(HERE/n).read_bytes() for n in ('keyed_gates.mjs','doomvault.mjs','doomvault_turns.mjs','doomvault_policy.mjs','turn_authority.mjs','objectives.mjs','card_contracts.mjs')}
    files['session.mjs']=session
    files['own-turn-binding.mjs']=turn_rules.binding(f'../{native.name}/'+packet['nativePath'],f'../{native.name}/'+turns['healing']['path'],turns)
    files['doomvault-native.mjs']=f'export {{healAmount}} from "../{native.name}/{turns["healing"]["path"]}";\n'.encode()
    files['doomvault.json']=encode(dict(native=native.name,relocation=relocation.name,picks=PICKS,rules=rules,ownTurns=turns,
       card=dict(ref='docs/work-notes/tier-adventure-days/cards.md#2E',sha256=CARD_SHA),
       derivedSession=dict(before=sha(raw),after=sha(session),transform='turn_rules.session(standalone=True) + read-only nextEventAt'),
       producer=sha(Path(__file__).read_bytes()),complete=False,rankEligible=False,
       bounds='Source gate mechanics; guarded approaches, Phaia leverage and exact lore allocation are explicit conditional fixtures/material gaps'))
    manifest=encode({n:sha(b) for n,b in sorted(files.items())});files['manifest.json']=manifest
    out=work/sha(manifest)
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage=Path(tmp)/'edition';stage.mkdir()
            for name,data in files.items():(stage/name).write_bytes(data)
            stage.rename(out)
    if set(out.iterdir())!={out/n for n in files} or any((out/n).read_bytes()!=b for n,b in files.items()):raise ValueError('changed Doomvault edition')
    if tree(native)!=frozen:raise ValueError('changed native parent')
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args();print(build(args.work))
