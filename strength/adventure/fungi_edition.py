"""Build the addressed 1B Seagrow Caves sibling of the source-party edition."""
import argparse
import json
import re
from pathlib import Path
import shutil
import tempfile

from . import party_battle_edition as party, ritual_edition as ritual
from .live_pilot import HERE, ROOT, encode, refresh_runtime_manifests, sha, tree
from .native_edition import once
from .command_rules import command_source
from .fungi_gift_rules import PROJECT_REFS

CLASSES = ('Wizard', 'Cleric', 'Warlock', 'Rogue')
CHOICES = {'Wizard': ('Ray of Frost', 'Mage Hand', 'Minor Illusion'),
           'Cleric': ('Sacred Flame', 'Guidance', 'Light'),
           'Warlock': ('Eldritch Blast', 'Minor Illusion')}
ADVENTURE = 'adventure/adventure-dosi.json'
CH = '/adventureData/0/data/2/entries'
B = CH + '/3/entries/6/entries'
RECORDS = {
    'creature-space': ('book/book-xphb.json', '/bookData/0/data/1/entries/16/entries/3/entries/9', 'a8cbeaefd7fefe4fd39c7fed56e42c2e9193db63f52a1fbddd9f3b6b5ec47b75'),
    'wizard-spellcasting': ('class/class-wizard.json', '/classFeature/16', '438b1c397abb54fa138b55084c2917563fcd2aa8068775b72015dd92e1e0b5d7'),
    'somatic-components': ('book/book-xphb.json', '/bookData/0/data/7/entries/3/entries/6/entries/3', '35d2330edaa0398cd570d110a9a1a9938cdfa1b33b3295443f75a215dda3ba74'),
    'material-components': ('book/book-xphb.json', '/bookData/0/data/7/entries/3/entries/6/entries/4', '1ce195840096fe395aa5ac6d68897eb3035522b19c40f11a3b9c394329aecebd'),
    'features': (ADVENTURE, CH+'/2', 'a9cdba2558149595b74c6726f25cffabb590e692e68a2de208375fc3bee5bf89'),
    'travel': (ADVENTURE, CH+'/3/entries/1', '0c662bff6613fa27738ccb3febc7f3ab468b7ec2cb0c4b711831f8cf372e83f3'),
    'tide': (ADVENTURE, CH+'/3/entries/4', 'fbdb1e7f3666fb02bf1d46b67aae6dcc6975eaca56c0821f2d0ac786f1894c8a'),
    'social': (ADVENTURE, CH+'/3/entries/5', 'd018c662f2d90117fbc248c59b075234710d80ca25d7718c2902bd392d62449e'),
    'B1': (ADVENTURE, B+'/2', '7c41a5062fe3b08ad1f08b7eeebdd4b94546c4a4f38d945ec4dba7a0d469cd26'),
    'B2': (ADVENTURE, B+'/3', 'fb03b8b5f707a1b67f5bd3acf32940deafdd4ced264c99b56561d0dd93df16a5'),
    'B3': (ADVENTURE, B+'/4', '4ab4f8503096fab4d50de42433dc517c050b7fffe9372ea7afd97a1e6a84d346'),
    'B5': (ADVENTURE, B+'/6', '6095fbceaff2434bda16627d6b1b7a0e59b72604fd5f767dac553967896d8272'),
    'B6': (ADVENTURE, B+'/7', 'fc3f2732445d0180198bdae29bd579df339b2fd46e071d6bc500d878b434fb38'),
    'crystal': (ADVENTURE, B+'/7/entries/4', '816bb02ff1686be31eff9366dbd212652590b4e03422ff495064b2fe83e8f541'),
    'level2': (ADVENTURE, B+'/7/entries/6', 'd519db352fc78f6cbd724a8283ec67711282cbb902119772b8d95534856346d8'),
    'ending': (ADVENTURE, CH+'/4', '8e7293276c37c49350dea0bd11fa104e61c40ad9beb13e107d835fa6b610a410'),
    'Fume Drake': ('bestiary/bestiary-dosi.json', '/monster/0', 'a82cb3d477a111784df7155cdc92dafb87961d6905aba87ed07f6374aea02665'),
    'Fire Snake': ('bestiary/bestiary-mm.json', '/monster/141', '692e4e28dfac576138fc8358b0300b0b34c73d1ff9c3c82a5bda2aab430619f2'),
    'Sinensa': ('bestiary/bestiary-dosi.json', '/monster/5', '5b0b8cf9243735c7331e82e1b1a97fd2a2a2d622685f5c94b23b5cd2c44ff8a2'),
    'Tarak': ('bestiary/bestiary-dosi.json', '/monster/7', '1b23e218dd7b4d77a676afd6d78e1ec9f5e2c4d6b9c6873ced6996a553c97f2a'),
    'adult': ('bestiary/bestiary-mm.json', '/monster/282', 'c9bab055c92b45cf5105c711a36a6acbf027a148bbc052bd14f753b471225d90'),
    'sprout': ('bestiary/bestiary-mm.json', '/monster/284', '1737a3edf9b8682ec7e39444b9f8ea220d2a337c562b1020280f5a4b8429edfa'),
    'crowbar': ('items.json', '/item/542', 'a8eb79a1f3aeb6c998d8064e19c42fbbeea00b117a2eaab5665c1a62306a21c1'),
    'Shortbow': ('items-base.json', '/baseitem/177', 'b24452deecf7c5a3da9d44e1fc16a4e6f76f749ee33ded7861871ecb3496dd4b'),
    'Rapier': ('items-base.json', '/baseitem/157', '1c0b1d5488a37ddfd620c51b0f6d8105fc1d7e35d8a52a80d40736f00970212a'),
    'Arrows (20)': ('items-base.json', '/baseitem/7', 'f6cc8fa608fd86b395a82e44239d6404db41786297f39879c54155984c830857'),
    'Component Pouch': ('items.json', '/item/507', '9c6d8c73774f1376306e00bcc29c622306fafc0eb18dc7f1c362b8ffc0cd10e3'),
    'Leather Armor': ('items-base.json', '/baseitem/106', '1a72047d2c9becd5358cb0422edc5f887f6a0bcf0a67248b1fa03ba4c7c67ebd'),
    'Breastplate': ('items-base.json', '/baseitem/24', 'ea022bbf290f58b7fa2e7318af40fd1edb5cd56b18a7378e6e0479577596c9ee'),
    'Chain Shirt': ('items-base.json', '/baseitem/36', 'c5a34860d5c0d54e0b5a5656e49645d52aace50b36feafdb4a119182dac0e594'),
    'Shield': ('items-base.json', '/baseitem/175', '06f3c5a68434728fca40671cdace8b18504d40df97c94b6d466eb7f17e9cf0df'),
    'Human': ('races.json', '/race/94', '9b724811a4e86fcdc49c0ca430a612feae1bd07cd1633bc946237b041644c2c5'),
    'Skilled': ('feats.json', '/feat/260', 'fc18290c7b89d02d0d48c33347d5c18a4fdd184dcdd020f691b64b7e4010e52a'),
    'hit points': ('variantrules.json', '/variantrule/127', '972f129895ae4f5acf82e043872164d875bb14fddab5dafcf5f99f13c5aaf165'),
    'temporary hp': ('variantrules.json', '/variantrule/221', '55cf642e4a5abd0a34b240e3ef7bea23e92a66ee9af64102ff6b1c7285bd40de'),
    'stable return': ('book/book-xphb.json', '/bookData/0/data/1/entries/17/entries/9/entries/5/entries/1', 'd19ad029a593b75e6362d685e4ee364cf67c92005e6adb6a9ddaadb92641c794'),
    'death save': ('variantrules.json', '/variantrule/51', '96ad215af82efc0897e5126ee5fa0929955979e5156a266ade6438ccbb76cc55'),
    'unconscious': ('conditionsdiseases.json', '/condition/29', 'd5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'),
    'prone': ('conditionsdiseases.json', '/condition/23', '0a991aba5476f5d5cea8df2d924673346311a9492a7d92cb981d9e25eff68137'),
    'crawl': ('variantrules.json', '/variantrule/34', '8317561f9d2ee27842c12f0599a6b258472c61a7570a72f5883e538ac639457e'),
    'sneak': ('class/class-rogue.json', '/classFeature/24', '409139985f008cc1dfc0ad9dbc8f567eb6b473742085035e8906313f54f33ff7'),
    'utilize': ('actions.json', '/action/46', 'a4d0209a477e9044bc3687badd5af090f100ab754eafb14d2a7cdcbec7962bbe'),
    'rest': ('variantrules.json', '/variantrule/147', '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'),
    'poisoned': ('conditionsdiseases.json', '/condition/21', 'f39b90c94b2bc133bec8ce415bcc24c20a8d66a5be916ca055aa506664615186'),
}
for name, index, digest in [
    ('Eldritch Blast', 117, 'e5f9e7e9d2873c06caebc5d6de2bd7ed5cfaa5468a4b792f7de9b72fae0005bc'),
    ('Healing Word', 180, '741ab26ef073d5ff4c029f5ecf6797ae9735fa5a784dc81e7786358799b9c6c7'),
    ('Magic Missile', 220, '19c86b31f5a77b3bc93232c82e4f4df9377ce76b4247654be2f4618c0fc5c81d'),
    ('Ray of Frost', 283, 'e4b8a075db14d2e94cda12c64cc0ddae4c540776a4890ff031470444416ab653'),
    ('Sacred Flame', 293, 'f8cb78506a3f35a107dbeae411962e67ba776dad1dc9ca5cc3e33590f5c88fae'),
]:
    RECORDS[name] = ('spells/spells-xphb.json', f'/spell/{index}', digest)

RECORDS.update({'interaction': ('book/book-xphb.json',
                 '/bookData/0/data/1/entries/16/entries/2/entries/3/entries/3',
                 '5c388ab354ffc39105f19f24bd1e65696a360dbb5342b0bb4345605864b5a75b'),
 'attack': ('actions.json', '/action/2', 'ecdf60c2911abc3f12a76af7977b8696cb87cedb01fcdee53a75821af4d8d58a'),
 'improvised': ('variantrules.json',
                '/variantrule/134',
                '77a0fe3660204e38315e4a829dbd1ce1a2cea5b3e5b0e22b842dc5afd25af40d'),
 'components': ('book/book-xphb.json',
                '/bookData/0/data/7/entries/3/entries/6',
                '81bb378336a9b1c43a42d1772ef457958b9ac7e201b342634fb38c82e6d3675f'),
 'Command': ('spells/spells-xphb.json',
             '/spell/56',
             'e1296abb4ec2e64e32cb80cb4527a9a61689f1263cfb71491a53ca63087b3230'),
 'Mage Hand': ('spells/spells-xphb.json',
               '/spell/217',
               '4fbd882a1a83e36c5ccfaa579f86841bf380603ee358a84d20bc2134bf313c24'),
 'Minor Illusion': ('spells/spells-xphb.json',
                    '/spell/237',
                    '02f52fb375bd42addec50e2dcdaa188adada03d3d12777489cbcb321c53caa34'),
 'Cure Wounds': ('spells/spells-xphb.json',
                 '/spell/86',
                 'd4a7307827bbabaa9a876010c59b0e07647a60c170dce2fadf7ba94ea15752ba'),
 'Guidance': ('spells/spells-xphb.json',
              '/spell/171',
              '0bc91bb41b340340221573d6cb4e76971acfc766d760e1656d161626b4d90d03'),
 'Light': ('spells/spells-xphb.json',
           '/spell/209',
           'c1afdc9f41c18e55e1d2b739bf0ce7427cc22d69012f89bbb5df7bd04c5d7060'),
 'Bless': ('spells/spells-xphb.json',
           '/spell/35',
           'a3e491b4af93c1f5e79733d5f6eb40762896e588dbc09a2a136deae2cfd3ede8'),
 'Shield of Faith': ('spells/spells-xphb.json',
                     '/spell/305',
                     '4a7b1beb467e78c29f78b4773240be280a78dbe4a630451d21eb3b1013a91f10'),
 'Armor of Agathys': ('spells/spells-xphb.json',
                      '/spell/16',
                      'cfd979c6603a4bb18951ca2db8c4513b0facdb82e088604a148bbb3a90d6bb63'),
 'Hex': ('spells/spells-xphb.json',
         '/spell/185',
         '90b1d90f709092ffa8b17c89c80c4bb412d195bd0d752d13c8e6b2836f66d063'),
 'spell:Shield': ('spells/spells-xphb.json',
                  '/spell/304',
                  '181c80566240abc9bf959575073673925771b692927c47f2617164df0c97f86f'),
 'Feather Fall': ('spells/spells-xphb.json',
                  '/spell/133',
                  '22191f595891dc1a5337cdc725c03cb5efba93a9b4bece695463b0477bee39dc'),
 'Burning Hands': ('spells/spells-xphb.json',
                   '/spell/41',
                   'e2408e4898659c008f7c0687805a01b7734734aac1f447574c6b17a2efbb78af'),
 'Detect Magic': ('spells/spells-xphb.json',
                  '/spell/96',
                  '8d2dc342103b5a1ff9feca40a7cd54b09b5e7985cd17330c5b1701330b237415'),
 'Find Familiar': ('spells/spells-xphb.json',
                  '/spell/135',
                  'f00c4664c5e37c142b404cecd085b33dcf0ec78b6a06bb29e9fbffb6b84ce3bb'),
 'Mage Armor': ('spells/spells-xphb.json',
                 '/spell/216',
                 '2f279cbeb120b134c4a29ad92ccc97a127cf933dd1cef433423d4b9503d85bab')})

RECORDS['shield-handling'] = ('book/book-xphb.json', '/bookData/0/data/6/entries/4', '4549f7770d231a454ac4c5836de02fcb742a6f0da0af9cd8fa763d1e39a33546')

# Exact reviewed runtime input profiles, including the class-cantrip choices.
PROFILES = {
    'Wizard': ('53f93b9601c51fcfe7890575d94d05c3249da2bb62417926f2da1c1b262e813b', '57325e8cd2ee0601a920ebc2604cdfef050615ac9128d9b62d9a18d748c98319'),
    'Cleric': ('ba015c640d47ec7cfdcc72d4abc4df0b856e32e018e116811d9705f4d2770803', 'd54099417ec614047d1d73611f2b20a8e419c8e76312cf720de2d99afe1d6dd6'),
    'Warlock': ('5597fd6caa03712b7599b6bf356cb175ed91692ad44c1c4ab980119d637a0477', 'ea2c44a380c139e3f91f1feef7eb03c9fbb949cfeae246ce4942bf724a086466'),
    'Rogue': ('230a45a860f3dfc88efc6835718edd91afa8f5c56057ef74c44f2d7b72080f10', '5e6002b7942a61dc4badf2a20ca46893e687bec4e18e9ac1c878e44e0c728664'),
}


def sources():
    docs, refs, monsters, gear, spells = {}, {}, {}, {}, {}
    for key, (path, pointer, digest) in RECORDS.items():
        path = '5etools-src/data/' + path
        if path not in docs:
            docs[path] = json.loads((ROOT / path).read_bytes())
        row = docs[path]
        for step in pointer.split('/')[1:]:
            row = row[int(step)] if isinstance(row, list) else row[step]
        if sha(encode(row)) != digest:
            raise ValueError(f'unreviewed Seagrow source: {path}#{pointer}')
        refs[key] = dict(ref=path+'#'+pointer, sha256=digest)
        if path.startswith('5etools-src/data/spells/'):
            spells[row['name']] = dict(level=row['level'], components=row['components'], sourceRef=refs[key]['ref'],
                range=row['range'].get('distance', {}).get('amount', 5),
                channel={'action':'main','bonus':'bonus','reaction':'reaction'}.get(row['time'][0]['unit'],'exclusive'))
        if key in {'crowbar', 'Shortbow', 'Rapier', 'Arrows (20)', 'Component Pouch',
                    'Breastplate', 'Chain Shirt', 'Leather Armor', 'Shield'}:
            gear[key] = dict(sourceRef=refs[key]['ref'], cp=row['value'], ac=row.get('ac'))
        if key in ('Fume Drake', 'Fire Snake'):
            ac = row['ac'][0]
            monsters[key] = dict(name=key, source=row['source'], sourceRef=refs[key]['ref'],
                                 hp=row['hp']['average'], ac=ac if isinstance(ac, int) else ac['ac'],
                                 save=[(row[a]-10)//2 for a in ('str', 'dex', 'con', 'int', 'wis', 'cha')],
                                 init=(row['dex']-10)//2, speed=row['speed'].get('fly', row['speed']['walk']),
                                 immune=row['immune'], condition=row.get('conditionImmune', []),
                                 resist=['mundane'] if row.get('resist') else [], vulnerable=row.get('vulnerable', []))
            if key == 'Fume Drake':
                [breath] = [a for a in row['action'] if a['name'].startswith('Scalding Breath')]
                match = re.search(r'\{@recharge(?: (\d+))?}', breath['name'])
                if not match:
                    raise ValueError('unreviewed Fume Drake recharge tag')
                monsters[key]['recharge'] = int(match[1] or 6)
    return dict(refs=refs, projectRefs=PROJECT_REFS, monsters=monsters, gear=gear, spells=spells, commandSource=command_source())


def qualify(packet, data, picks):
    """Authored Human/Skilled base chassis; not inferred from a blank gear list."""
    qualified = {}
    for lv, roster in picks.items():
        for pick in roster:
            sel = packet['selections'][pick]
            cls, p = sel['identity'], sel['profile']
            if (sha(encode(p)) != PROFILES[cls][lv-1] or sel['level'] != lv or p['gear'] or
                    sel['paid'] or sel['stock'] or sel['cohort'] or sel['access']['sheetWitness']):
                raise ValueError(f'unbound Seagrow mundane equipment or PC defenses: {pick}')
            armor = {'Wizard': None, 'Cleric': 'Chain Shirt' if lv == 1 else 'Breastplate',
                     'Rogue': 'Leather Armor', 'Warlock': 'Leather Armor'}[cls]
            shield = cls == 'Cleric'
            if armor:
                dex = min(2, p['stat'][1]) if shield else p['stat'][1]
                bonus = data['gear']['Shield']['ac'] if shield else 0
                if data['gear'][armor]['ac'] + dex + bonus != p['ac']:
                    raise ValueError(f'Seagrow loan AC differs from selection: {pick}')
            qualified[pick] = dict(profileRef=sel['sourceId'], profileSha256=PROFILES[cls][lv-1], armor=armor,
                                    shield=shield, bookRef=next((f['sourceId'] for f in sel['classFeatures']
                                        if cls == 'Wizard' and f['name'] == 'Spellcasting'), None),
                                    originRefs=[data['refs'][k]['ref'] for k in ('Human', 'Skilled')],
                                    classRefs=[f['sourceId'] for f in sel['classFeatures']],
                                    types=['fire', 'poison', 'piercing', 'bludgeoning'], modifiers=[])
    return qualified


def bind_fungi_focus(packet, data, qualified):
    """Scene-specific material authority; shared chassis qualification stays reusable."""
    for pick, profile in qualified.items():
        sel = packet['selections'][pick]
        wizard = sel['identity'] == 'Wizard'
        if wizard and not any(f['sourceId'] == 'XPHB:'+data['refs']['wizard-spellcasting']['ref']
                              for f in sel['classFeatures']):
            raise ValueError('unbound Wizard spellbook focus origin')
        profile['wizardFocusGrants'] = [gid for gid, rule in sel['rules'].items() if wizard and
                                         rule.get('basis') in ('spellbook', 'wizard-ritual', 'class-cantrip')]
    return qualified


def combat_port(combat):
    # A hatch gets one initiative roll; slots that have passed wait until next round.
    b = ritual.port(combat)
    b = once(b, b'const e=foes[i];if(first){', b'const e=foes[i];if(o.sceneInitiative&&e.dormant)continue;if(first){')
    b = once(b, b'    let ordinal=0;', b'''    const count=o.sceneInitiative?o.ids.length+foes.length:order.length;
    let ordinal=0;
    function joinScene(){
      const previous=order[ordinal-1];
      const compare=(a,b)=>b[1]-a[1]||a[0]-b[0];
      const remaining=order.splice(ordinal), eligible=[];
      for(const [i,e] of foes.entries()){
        if(e.dormant||e.order!==undefined)continue;
        e.order=dice.die(20)+(e.m.init??0);
        const slot=[16+i,e.order];
        if(compare(previous,slot)<0){remaining.push(slot);eligible.push(slot[0]);}
      }
      order.push(...remaining.sort(compare));
      return {current:previous[1],eligible};
    }''')
    b = once(b, b'count:order.length', b'count')
    return once(b, b'o.onTurn?.(day,index,r,foes)', b'o.onTurn?.(day,index,r,foes,o.sceneInitiative?joinScene:null)')


def install(dest, packet):
    adv = dest/'adventure'
    for name in ('fungi.mjs', 'fungi_gift.mjs', 'fungi_goals.mjs', 'current_contracts.mjs', 'card_contracts.mjs', 'objectives.mjs', 'fungi_turns.mjs', 'fungi_policy.mjs', 'command_effects.mjs'):
        shutil.copyfile(HERE/name, adv/name)
    combat = dest/packet['combatPath']
    combat.write_bytes(combat_port(combat.read_bytes()))
    n = adv/'native-battle.mjs'
    b = once(n.read_bytes(), b'battleSteps,readyCombat', b'battleSteps,readyCombat,attackRoll')
    n.write_bytes(b + b.replace(b'Actor,Dice', b'healAmount').replace(b'/actors.mjs', b'/healing.mjs').splitlines()[0] + b'\n')
    # Sibling-only wiring; no new roster/clock/payment owner in root core.
    n = adv/'party_battle.mjs'
    b = once(n.read_bytes(), b'information={},...extra', b'information={},fungi=null,...extra')
    b = once(b, b'  const native=nativeDayClock', b'  const npcRegistry=fungi&&fungiRegistry(day,roster,fungi);\n  const native=nativeDayClock')
    b = once(b, b'#Actor.pay`,operations});', b'#Actor.pay`,operations,npcRegistry});')
    b = once(b, b'check(Array.isArray(spec.names)', b'check((npcRegistry&&spec.npcOperationId!==undefined)||Array.isArray(spec.names)')
    b = once(b, b'bindScene({party,day,session:()=>session})', b'bindScene({party,day,npcRegistry,session:()=>session})')
    b = once(b, b'actors:party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),',
             b'actors:[...party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),...(npcRegistry?.actors??[])],')
    b = once(b, b'[armorAdapter(party),...(scene.adapters??[])]', b'[armorAdapter(party),...(npcRegistry?.adapters??[]),...(scene.adapters??[])]')
    b = once(b, b"'rest overlaps an occupied channel');return original(...args);",
             b"""'rest overlaps an occupied channel');
      if(method!=='apply')fungi?.restAllowed(args[0],method==='begin'?args[1]:'long');
      return original(...args);""")
    n.write_bytes(b+b"\nimport {fungiRegistry} from './fungi_turns.mjs';\n")
    n = adv/'session.mjs'
    n.write_bytes(once(n.read_bytes(), b'this.#verification.groups.npc.includes(actorId) &&',
                        b'''(this.#verification.groups.npc.includes(actorId) ||
        this.#verification.groups.party[q.boundary.index] === actorId && payment?.timing==='native-own-turn') &&'''))
    n = adv/'battle_clock.mjs'
    n.write_bytes(once(n.read_bytes(), b'positions.find(p=>p.id===m.id)?.at===zone',
                        b'(npc?.partyPosition ? npc.partyPosition(m.id,positions) : positions.find(p=>p.id===m.id)?.at===zone)'))
    n = adv/'native_payments.mjs'
    n.write_bytes(once(n.read_bytes(), b'hp:a.hp,maxHp:a.p.hp,', b'hp:a.hp,maxHp:a.p.hp,prone:!!a.prone,'))


def build(work):
    work = Path(work).resolve()
    picks = {lv: [f'{c}:{lv}:0:0:0:0' for c in CLASSES] for lv in (1, 2)}
    all_picks = sum(picks.values(), [])
    data = sources()
    base = party.build(work, all_picks, cantrip_choices={p: [n+'|XPHB' for n in CHOICES[p.split(':')[0]]]
                        for p in all_picks if p.split(':')[0] in CHOICES})
    frozen = tree(base)
    packet = json.loads((base/'packet.json').read_bytes())
    data.update(picks=picks, qualified=bind_fungi_focus(packet, data, qualify(packet, data, picks)), base=base.name, producer=sha(Path(__file__).read_bytes()))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        install(dest, packet)
        (dest/'adventure/fungi-binding.json').write_bytes(encode(data))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        (dest/'manifest.json').write_bytes(manifest)
        if tree(base) != frozen:
            raise RuntimeError('changed parent source-party edition')
        if not out.exists():
            dest.rename(out)
        elif tree(out) != tree(dest):
            raise RuntimeError('changed addressed Seagrow edition')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', required=True)
    print(build(parser.parse_args().work))
