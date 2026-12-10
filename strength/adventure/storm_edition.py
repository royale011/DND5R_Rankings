"""Source-bound, conditional 2D rescue / gem transport fixture; no ranking output.

python -m strength.adventure.storm_edition --work /tmp/storm
Only a new addressed sibling is written. The printed cove map is NOT replaced
by the conditional covered corridor used in the executable local-room tests.
"""
import argparse
import ast
import json
from pathlib import Path
import tempfile

from . import party_edition, turn_rules
from .live_pilot import ROOT, HERE, encode, sha, tree

DEFAULT = [f'{c}:10:0:0:0:0' for c in ('Wizard', 'Cleric', 'Warlock', 'Rogue')]
PINS = {'Cube [Area of Effect]': ['variantrules.json', '/variantrule/39', 'b57d8945a490945dab5539f8fd81854bf2697f1193659e9a052fb7aee94f763e'],
'Area of Effect': ['variantrules.json', '/variantrule/11', 'aade7538b45ffe03e9148db25c3d43d51c08fb889f96670d94a0e382de05d466'],
'Noble': ['bestiary/bestiary-xmm.json', '/monster/321', '271d8542807407011c9546a1a1b9af9df6431da8f54e64f8c21f5b9e2dce14f8'],
'Rogue chassis': ['class/class-rogue.json', '/class/1', '7694ca88a1c2c71c9bbcb3c79b1a96d266765cb4a2229fd07aa2df6a76d5a078'],
'Long Rest': ['variantrules.json', '/variantrule/147', '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'],
'Adult Black Dragon': ['bestiary/bestiary-xmm.json',
                        '/monster/5',
                        '1f5cf64fdd0758f9a6b2d89aba35f762cb3ac6145adee51e03b492b4314c7709'],
 'Assassin': ['bestiary/bestiary-xmm.json',
              '/monster/40',
              '5d3f2f10e2eb7ed02fcabfcc71506915b53e0ae48c67212e95b5995d4114dc13'],
 'B13': ['adventure/adventure-drde-bts.json',
         '/adventureData/0/data/1/entries/7/entries/6/entries/13',
         '068e8b64132985db7d04a2f692e2bb3047daa353a1d985b68133184037622a48'],
 'B6': ['adventure/adventure-drde-bts.json',
        '/adventureData/0/data/1/entries/7/entries/6/entries/6',
        'eca571feae8d5fd1f006e84ca3c8ae3613feef99a3235f88e381af3b1e2d0964'],
 'Blindsight': ['senses.json', '/sense/1', 'ee5503e13bdec532d4203a054e722c8aee70906af498d8cb8dca058380b129f5'],
 'Bucket': ['items.json', '/item/358', '47ee5ab1603b92d40709545015527a9fc32e4a9bf3edcb6eb82f08cb6dcd5a57'],
 'Carrying Capacity': ['variantrules.json',
                       '/variantrule/24',
                       'd3ebf266863b9e2375076c3823b68c07acc589a024d41d1e9461db25840ab0f6'],
 'Climbing': ['variantrules.json',
              '/variantrule/29',
              '5b1a515f5913e4bcf24217515857a3975ac5290a020c7294b825473a35c99f10'],
 'Commoner': ['bestiary/bestiary-xmm.json',
              '/monster/101',
              '76fde1ba78627fbdc26a1118a630784b3a63e5b24d28f6762d946f3816891064'],
 'Component Pouch': ['items.json',
                     '/item/507',
                     '9c6d8c73774f1376306e00bcc29c622306fafc0eb18dc7f1c362b8ffc0cd10e3'],
 'Cover': ['variantrules.json',
           '/variantrule/32',
           '69fb343f3cbe8b9a11ad350f819a44d7b0691576789dbc3792bf498f59e0c89b'],
 'Create or Destroy Water': ['spells/spells-xphb.json',
                             '/spell/81',
                             'ede9755d9028531afa0865247f34e540c7c21174a226ec2b1c94096b8a619902'],
 'Crowbar': ['items.json', '/item/542', 'a8eb79a1f3aeb6c998d8064e19c42fbbeea00b117a2eaab5665c1a62306a21c1'],
 'Cunning Action': ['class/class-rogue.json',
                    '/classFeature/27',
                    '9ed9fe97a68894ac4a20182992407380d73a07e3ce4993fbd577431dac729576'],
 'Darkmantle': ['bestiary/bestiary-xmm.json',
                '/monster/114',
                'a5de1c2c48a3dfe57315f0cf5a69fb7778c8bb4b17afdef70aec9aa7c455ec22'],
 'Darkvision': ['senses.json', '/sense/3', '50a71623c8a3fe75e4400888787656a41bd905915999e52e0b8c8b85e107e55a'],
 'Dash': ['actions.json', '/action/6', '321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc'],
 'Grappled': ['conditionsdiseases.json',
              '/condition/11',
              '6beebaff0701336bdd4ffdd4c9c4e0ab6f90218eb294df1f032d62559236fed5'],
 'Grappling': ['variantrules.json',
               '/variantrule/117',
               '9d79cd468d7eb8a69cf04450e4948e0211f73c473f53b3c51115076780f085e4'],
 'Healing Word': ['spells/spells-xphb.json',
                  '/spell/180',
                  '741ab26ef073d5ff4c029f5ecf6797ae9735fa5a784dc81e7786358799b9c6c7'],
 'Help': ['actions.json', '/action/21', 'de4ece3fff7adf4f0b08a4ee6f16168d3c563c1344c17e76ca622567e82e5c88'],
 'Hide': ['actions.json', '/action/23', '23b43a20ca75af8a05f263a63d1926d3ae0db8abc3d740a5c3d932ecec55493b'],
 'Influence': ['actions.json', '/action/27', '46c1d269efb45157c49374b936109d538109a97bcf92619366ee2b2cb5bae033'],
 'Invisible': ['conditionsdiseases.json',
               '/condition/15',
               '606793214a58193493e801ee11386ca213b501099f2e2a8600d2d4a4553f290a'],
 'Knight': ['bestiary/bestiary-xmm.json',
            '/monster/267',
            '0bde3f5ba2791de0912e8c8c4f8023fab499ab7c5361b65b3c64bcc75de54682'],
 'Knock': ['spells/spells-xphb.json',
           '/spell/203',
           'acf13049fac445fa84085a53b7d1ba6176d28c1b321430ec8eb10ffb685f8d2a'],
 'Ladder': ['items.json', '/item/1237', '517d42bc7f5944b3b12bd83da6b8ee486fa5fbd8a48dba910a65b380a659041b'],
 'Mage': ['bestiary/bestiary-xmm.json',
          '/monster/283',
          '56463c16744a14f763c7a5081bfcdc4350a1f1f19dc93411ab164cb9e9c9775b'],
 'Misty Step': ['spells/spells-xphb.json',
                '/spell/241',
                '9c2d9b3f95c6e8276b65313a097731b5a0b4df3bde0f8294d0a838c376a383de'],
 'Passive Perception': ['variantrules.json',
                        '/variantrule/166',
                        '0a7f5b0798052f0e2fe9e5eaa09bbd95bca730b77f42cdeccbd4f0d5ef82f82e'],
 'Pirate': ['bestiary/bestiary-xmm.json',
            '/monster/343',
            '90f6ff5352276ff63dae60980c5ee746d1f30c8d8f1ba65db9bd6b0283688f6a'],
 'Prone': ['conditionsdiseases.json',
           '/condition/23',
           '0a991aba5476f5d5cea8df2d924673346311a9492a7d92cb981d9e25eff68137'],
 'Reliable Talent': ['class/class-rogue.json',
                     '/classFeature/38',
                     'e91fb3fe3b0b06ba15809c8cc7b3892085868fbb7c715fcd49abf45263cf8b1d'],
 'Short Rest': ['variantrules.json',
                '/variantrule/195',
                '3d5bd4a9cef1c5f5969b0678efc54ee84ec456d4865da3eb2b0a764ea4a824cd'],
 "Thieves' Tools": ['items.json',
                    '/item/2383',
                    'd2899167ad593ea40eeb8ce64ae7c8f1ffe08e681ec7e3d8cd8076415b96cfc5'],
 'Unarmed Strike': ['variantrules.json',
                    '/variantrule/225',
                    'ac5cc098dd8bea2f5acd3edc550e29843fe7586ceeac0ffe19d7dd3a88ddf01a'],
 'Unconscious': ['conditionsdiseases.json',
                 '/condition/29',
                 'd5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'],
 'Utilize': ['actions.json', '/action/46', 'a4d0209a477e9044bc3687badd5af090f100ab754eafb14d2a7cdcbec7962bbe'],
 'ashes': ['adventure/adventure-drde-bts.json',
           '/adventureData/0/data/1/entries/5/entries/6',
           '6ccdf181e350a7ee4f3e43af22ca57c5031f7762b605fa296263c59151b8f6ef'],
 'bartender': ['adventure/adventure-drde-bts.json',
               '/adventureData/0/data/1/entries/5/entries/4/entries/4',
               'b59e5c909e9e72cc419f4a3bc28f522daf8d3f955c6fd75d90943228bf65da07'],
 'beam': ['adventure/adventure-drde-bts.json',
          '/adventureData/0/data/1/entries/5/entries/4/entries/3',
          'a3a1ad6f6b2bec5c7c540cdf8144b2b5c3b2219d35388973ce016bb3da53f59d'],
 'conclusion': ['adventure/adventure-drde-bts.json',
                '/adventureData/0/data/1/entries/8',
                '634416eca005c45000df9ee6545eb34956bf7948f07463afdf2df756cc1cd404'],
 'cove': ['adventure/adventure-drde-bts.json',
          '/adventureData/0/data/1/entries/7',
          '15bda6aefa45b4cdcf7ed65f76e24f0a4431b7b4f276a5612f635e009cfb8867'],
 'fire': ['adventure/adventure-drde-bts.json',
          '/adventureData/0/data/1/entries/5/entries/5',
          '0dd053eba9eb5ed2c292d5e1e2321590faa4039124691710bbd6a3053196035d'],
 'initiative': ['book/book-xphb.json',
                '/bookData/0/data/1/entries/16/entries/2/entries/2',
                '588c2015e1bf5c5d8382020fbfe2b1c4c979931807f26e56e7c9175acc0b11e6'],
 'kitchen': ['adventure/adventure-drde-bts.json',
             '/adventureData/0/data/1/entries/5/entries/4/entries/5',
             '3be11a5ba35f5df707e4d2399fe1165dece3bfed9df07444680e074582152166'],
 'mayor': ['adventure/adventure-drde-bts.json',
           '/adventureData/0/data/1/entries/6',
           '334be09ef2ea8b821295912738056725a2166dc19eabb53a845ad77e14e3d537'],
 'opening': ['adventure/adventure-drde-bts.json',
             '/adventureData/0/data/1/entries/5',
             '58a5c94b37ea1b60f85132ea25c20f503ac8074a864e12759a434dcbeb3cb3ca'],
 'rescue': ['adventure/adventure-drde-bts.json',
            '/adventureData/0/data/1/entries/5/entries/4',
            '48be8ec781b1152f73b8742dc37f6330516449709696837c9edaffe6efb5ba9a'],
 'tools': ['book/book-xphb.json',
           '/bookData/0/data/6/entries/5/entries/3',
           '884fd701386d9735daafbb93eac90e25f68f8c447e81c98b2782163758625a21'],
 'travel': ['book/book-xphb.json',
            '/bookData/0/data/1/entries/15/entries/6/entries/3',
            'f22bdb03fc45241d07ef72bede98a835500222b9924329437d6ff12a72f1acef']}
CARDS_SHA = '421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f'
CARD_SHA = 'd098690755c72ebe679d908c58aabe10981fede086727086c6fd1e68fb133141'


def rules():
    docs, result = {}, {}
    for key, (file, pointer, expected) in PINS.items():
        path = '5etools-src/data/' + file
        if path not in docs:
            docs[path] = json.loads((ROOT/path).read_bytes())
        row = docs[path]
        for token in pointer.split('/')[1:]:
            row = row[int(token)] if isinstance(row, list) else row[token]
        if sha(encode(row)) != expected:
            raise ValueError('unreviewed 2D source: '+path+'#'+pointer)
        result[key] = dict(row=row, ref=path+'#'+pointer, sha256=expected)
    return result


def growth(packet):
    # Recover scores and Sleight from the ORIGINAL paid construction witness,
    # never invert a modifier or change the initial selected profile.
    path = 'docs/work-notes/base-class-trial/cards.py'
    data = (ROOT/path).read_bytes()
    if sha(data) != CARDS_SHA:
        raise ValueError('unreviewed original growth witness')
    module = ast.parse(data)
    wanted = {'STATS', 'ATTR', 'SKILLS', 'MAIN'}
    pieces = []
    for node in module.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in wanted:
            pieces.append(node)
        elif isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id == '_c':
            pieces.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name == 'attributes':
            node.decorator_list = []; pieces.append(node)
    scope = {}
    exec(compile(ast.Module(body=pieces, type_ignores=[]), path, 'exec'), scope)
    out = {}
    for pick, s in packet['selections'].items():
        p = s['profile']; cls = p['cls']
        if pick not in DEFAULT or p['evocation'] or p['flags'] or p['gear'] or p.get('publication'):
            raise ValueError('unreviewed storm build')
        scores = list(scope['attributes'](cls, 10, 0))
        if [(n-10)//2 for n in scores] != p['stat']:
            raise ValueError('different actual ability growth')
        out[pick] = dict(profileRef=s['sourceId'], sourceRef=path, sha256=CARDS_SHA, scores=scores,
                         toolsProficient=cls=='Rogue', sleightProficient='Sleight' in scope['SKILLS'][cls].split(),
                         sleightModifier=p['stat'][1]+p['pb']*(2 if cls=='Rogue' else int('Sleight' in scope['SKILLS'][cls].split())))
    return out


def build(work):
    work = Path(work).resolve(); work.mkdir(parents=True, exist_ok=True)
    source = rules()
    base = party_edition.build(work, DEFAULT)
    before = tree(base)
    packet = json.loads((base/'packet.json').read_bytes())
    turns = turn_rules.evidence(base, packet['nativePath'], parent=base.name)
    raw_session = (HERE/'session.mjs').read_bytes()
    session = turn_rules.session(raw_session, standalone=True)
    card = (ROOT/'docs/work-notes/tier-adventure-days/cards.md').read_bytes()
    card = card[card.index(b'### 2D'):card.index(b'### 2E')]
    if sha(card) != CARD_SHA:
        raise ValueError('unreviewed 2D card')
    files = {n:(HERE/n).read_bytes() for n in ('storm.mjs', 'storm_fire.mjs', 'storm_policy.mjs', 'turn_authority.mjs', 'objectives.mjs', 'card_contracts.mjs')}
    files['session.mjs'] = session
    files['own-turn-binding.mjs'] = turn_rules.binding(f'../{base.name}/'+packet['nativePath'],
                                                      f'../{base.name}/'+turns['healing']['path'], turns)
    files['storm.json'] = encode(dict(native=base.name, picks=DEFAULT, rules=source, growth=growth(packet), ownTurns=turns,
        card=dict(path='docs/work-notes/tier-adventure-days/cards.md#2D', sha256=CARD_SHA),
        derivedSession=dict(originalSha256=sha(raw_session), sha256=sha(session), transform='turn_rules.session(standalone=True)'),
        producer=sha(Path(__file__).read_bytes()), scope='conditional physical local-room chain; printed whole-cove transit unbound'))
    manifest = encode({n:sha(b) for n,b in sorted(files.items())})
    files['manifest.json'] = manifest
    dest = work/sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as temp:
            stage = Path(temp)/'edition'; stage.mkdir()
            for n,b in files.items(): (stage/n).write_bytes(b)
            stage.rename(dest)
    if set(dest.iterdir()) != {dest/n for n in files} or any((dest/n).read_bytes()!=b for n,b in files.items()):
        raise ValueError('damaged storm edition')
    if tree(base) != before: raise ValueError('changed parent source edition')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args(); print(build(args.work))
