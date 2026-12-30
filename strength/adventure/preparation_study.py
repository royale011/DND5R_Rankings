"""十级同席位换备对照。只在临时目录建立原生人物，不改父版或成绩。"""
import argparse
import json
import subprocess
import tempfile

from . import bard_selection, party_edition, turn_rules
from .live_pilot import HERE, ROOT
from .module_loot_review import at, sha

LEVEL = 10
READER = 'Rogue:5:0:0:0:0'
READERS = (READER, 'Cleric:5:0:0:0:0')
WIZARDS = {'control_for_martials': 0, 'damage_with_other_control': 2, 'defence_and_utility': 4}
BARDS = {'low_coverage': 0, 'control_shared_support': 1, 'adept_at8_coverage': 2}
SUBJECTS = (*WIZARDS, *BARDS, 'Cleric', 'Druid', 'Sorcerer', 'Paladin', 'Ranger', 'Artificer')
WIZARD_FILE = 'docs/work-notes/adventure-policy-evidence/wizard-selection-candidates.json'
BARD_FILE = 'strength/adventure/bard_selection/candidates.json'
WIZARD_SHA = 'be403d8f8f481c3ff0c598f50adba5fa472d8f2a627f738f48b8927a8dc159fc'
BARD_SHA = 'fbed5101693d5d796097584f7ac09a4885dcf7dfda5b05c265796d36dd40cec8'
DATA = ROOT / '5etools-src/data'
CLASS = {
    'Wizard': (16, 'a9a751eee25b43742ddf73d459ddea1839214fde676c69c4455ccd1bf9955e70'),
    'Bard': (29, '6a5529d642061f3b8c84304051b0c2fe61c1040e930ad39275396460fb9dcf27'),
    'Cleric': (26, '1d9100e7546ead72d1ee59d888f53b7d2ba228d94641761666a311c83d374851'),
    'Druid': (22, 'e0292c6e303254d9fed96d10336886118f04deedc3fbfee83db839fda6c5dfa0'),
    'Sorcerer': (21, '25cee9c9c50750db33fc988287acddc4b54329079cde4302bc97dfda301ae91e'),
    'Paladin': (25, '3a282030fe790e9f8ce07768caadce5e8f211c6840b74f3616fdccfb5aa0b53f'),
    'Ranger': (32, 'f899dca581eeac5c8b30af37fa4da8773d5dd9d742bacf6f4bfc314b963d875a'),
    'Artificer': (0, '7f26e424a66cf06b3671cdd2e3a05bfe334b33fa5ddce5a27f8885bd4c6a01d6'),
}
SPELLS = {'Arcane Lock': 14, 'Cure Wounds': 86, 'Darkvision': 89, 'Daylight': 90, 'Dispel Magic': 103,
          'Greater Invisibility': 167, 'Healing Word': 180, 'Invisibility': 200, 'Knock': 203,
          'Mass Healing Word': 226, 'Prayer of Healing': 269, 'See Invisibility': 298, 'Wall of Force': 373}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def document(path, digest):
    raw = path.read_bytes()
    require(sha(raw) == digest, f'unreviewed {path.name}')
    return json.loads(raw)


def rules():
    """Public output uses logical document IDs, JSON pointers and full document SHA."""
    pins = {}

    def register(name, file, digest, rows):
        obj = document(DATA / file, digest)
        for key, pointer in rows.items():
            value = at(obj, pointer)
            require(isinstance(value, str) or value['name'] == key, 'incorrect rule pointer')
        pins[name] = dict(sha256=digest, pointers=rows)

    register('XPHB spells', 'spells/spells-xphb.json', '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7',
             {n: f'/spell/{i}' for n, i in SPELLS.items()})
    register('XPHB actions', 'actions.json', '691dc03cdf01d79d58d5881c134b1be01a668ced5f400828b9b39fd66941b5e5',
             {'Attack': '/action/2', 'Magic': '/action/28', 'Study': '/action/41'})
    register('XPHB rules', 'variantrules.json', '497cc894d3c2680c170cb29d827d48597670b0ba033e2691d8b92e6e4c056c6c',
             {'Long Rest': '/variantrule/147', 'Short Rest': '/variantrule/195', 'Hit Point Dice': '/variantrule/126'})
    register('XPHB conditions and statuses', 'conditionsdiseases.json', 'c561fbf148e1dd2c9db7a93ec8892af5b7c4ebdd6b2de2fcc7882d2796d6bef3',
             {'Concentration': '/status/2', 'Incapacitated': '/condition/13', 'Invisible': '/condition/15'})
    register('XPHB casting chapter', 'book/book-xphb.json', '68a466006371a0c1863da6851c3cc2d1f968ce569a7795c9c190a3293795eaba',
             {'Longer Casting Times': '/bookData/0/data/7/entries/3/entries/4/entries/3',
              'Targeting Yourself': '/bookData/0/data/7/entries/3/entries/8/entries/1/entries/2'})
    for cls, feature, i in [('Bard', 'Font of Inspiration', 34), ('Cleric', 'Channel Divinity', 28),
                            ('Paladin', 'Channel Divinity', 29), ('Wizard', 'Arcane Recovery', 14)]:
        register(f'XPHB {cls} recovery', f'class/class-{cls.lower()}.json', CLASS[cls][1], {feature: f'/classFeature/{i}'})
    register('TftYP-DiT', 'adventure/adventure-tftyp-dit.json', '31d30138014761ffc0d1949f07ed12c49353960b6eccde9b7e22f4f2af8f5a24',
             {'general rumor vs local detail': '/adventureData/0/data/1/entries/5/entries/9/entries/1/entries/0'})
    return pins


def initial(subject):
    cls = 'Wizard' if subject in WIZARDS else 'Bard' if subject in BARDS else subject
    feature, digest = CLASS[cls]
    raw = document(DATA / f'class/class-{cls.lower()}.json', digest)
    base = raw['class'][1]
    require(base['name'] == cls and raw['classFeature'][feature]['name'] == 'Spellcasting', 'wrong class')
    capacity = base['preparedSpellsProgression'][:LEVEL]
    i, slots = next((i, t['rowsSpellProgression']) for i, t in enumerate(base['classTableGroups']) if t.get('title') == 'Spell Slots per Spell Level')
    meta = dict(document=cls, printing=base['source'], sha256=digest, count='/class/1/preparedSpellsProgression',
                slots=f'/class/1/classTableGroups/{i}/rowsSpellProgression', rule=f'/classFeature/{feature}')
    pick = f'{cls}:{LEVEL}:0:0:0:0'
    choices = {}
    if cls == 'Wizard':
        ptr = f'/examples/{WIZARDS[subject]}'
        row = at(document(ROOT / WIZARD_FILE, WIZARD_SHA), ptr)
        require(row['profile'] == subject, 'wrong candidate')
        growth = [e['ordinary'] for e in row['events'] if 'wizard_level' in e]
        book = [uid for level in growth for uid in level]
        # Base Wizard: no Savant. Preserve candidate preparation priority among
        # actual ordinary acquisitions, then fill from chronological book order.
        priority = list(dict.fromkeys([u for u in row['prepared'] if u in book] + book))
        choices[pick] = dict(growth=growth, prepared=[u.split('|')[0] for u in priority[:capacity[-1]]])
        meta.update(candidatePointer=ptr, candidateSha256=WIZARD_SHA, shortRule='/classFeature/20')
    elif cls == 'Bard':
        ptr = f'/candidates/{BARDS[subject]}'
        row = at(document(ROOT / BARD_FILE, BARD_SHA), ptr)
        require(row['id'] == subject, 'wrong candidate')
        pick = bard_selection.exact_pick(subject, LEVEL)
        choices[pick] = bard_selection.request(subject, LEVEL)
        meta.update(candidatePointer=ptr, candidateSha256=BARD_SHA, books=row['requiredBooks'], secrets='/classFeature/39')
    return pick, choices, capacity, slots[:LEVEL], meta


def witness(sel, choice, capacities, slots):
    """One feasible pre-briefing history, not evidence of historical play.

    Never use the final slot ceiling at an earlier level. For a temporary
    filler the limited classes use at most one initial-history change per
    level (long rest for Paladin/Ranger, level gain for Sorcerer).
    """
    cls = sel['identity']
    if cls == 'Bard':
        return [dict(level=r['bardLevel'], add=r['add'], replace=r['replace'], count=n)
                for r, n in zip(choice['growth'], capacities, strict=True)]  # validated by bard_growth
    access = sel['access']
    target = choice['prepared'] if choice else sel['profile']['releasable']
    ordinary, book, history = [], [], []
    for lv, (capacity, balance) in enumerate(zip(capacities, slots, strict=True), 1):
        gained = [] if cls != 'Wizard' else choice['growth'][lv-1]
        book.extend(u.split('|')[0] for u in gained)
        pool = book if cls == 'Wizard' else access['membershipEvidence']
        ordered = list(dict.fromkeys([*target, *(book if book else sorted(pool))]))
        pool = [n for n in ordered if n in pool and n not in access['planner']['alwaysPrepared'] and
                access['prints'][n]['source'] == 'XPHB' and 0 < access['prints'][n]['rank'] <= len(balance) and balance[access['prints'][n]['rank']-1]]
        desired = pool[:capacity]
        add = [n for n in desired if n not in ordinary][:capacity-len(ordinary)]
        ordinary.extend(add)
        changes = list(zip([n for n in ordinary if n not in desired], [n for n in desired if n not in ordinary]))
        if cls in ('Paladin', 'Ranger', 'Sorcerer'):
            changes = changes[:1]
        for old, new in changes:
            ordinary[ordinary.index(old)] = new
        require(len(set(ordinary)) == capacity and set(ordinary) <= set(pool), 'incomplete early preparation')
        history.append(dict(level=lv, count=capacity, add=add, replace=changes, **({'bookAdd': gained} if gained else {})))
    require(set(ordinary) == set(target), 'no verified initial history to this final list')
    return history


def run_subject(work, subject, cases, reader):
    pick, choices, capacities, slots, meta = initial(subject)
    out = party_edition.build(work, [pick, reader], growth_choices=choices)
    packet = json.loads((out/'packet.json').read_bytes())
    sel = packet['selections'][pick]
    history = witness(sel, choices.get(pick), capacities, slots)
    if subject == 'adept_at8_coverage':
        ev = sel['access']['featureEvidence'].values()
        require(ev and all(e['featAtAlternatives'] == [8] and e['featAt'] == 8 for e in ev), 'unverified paid feat')
    refs = turn_rules.evidence(out, packet['nativePath'])
    config = dict(pick=pick, reader=reader, healing=refs['healing']['path'], cases=cases)
    result = subprocess.check_output(['node', '--v8-pool-size=1', str(HERE/'preparation_study.mjs'), str(out)],
                                     input=json.dumps(config), text=True)
    parent = sel.get('sourcePacket', {}).get('parent', sel)
    return dict(subject=subject, pick=pick, parentInput=parent['inputSha256'], parentPointer=parent['pointer'],
                selectedInput=sel['inputSha256'], selectedPointer=sel['pointer'], rules=meta, initialHistory=history,
                readerInput=packet['selections'][reader]['inputSha256'], edition=out.name, **json.loads(result))


def paired_readings(subjects):
    """Raw counts of distinct service requests in ONE shift, not ability points."""
    pairs = {}
    for subject in subjects:
        cases = {r['id']: r for r in subject['cases']}
        for key in cases:
            order = key.removesuffix('-baseline')
            if order == key or order+'-targeted' not in cases:
                continue
            row = {}
            for policy in ('baseline', 'targeted'):
                measured = [r for r in cases[f'{order}-{policy}']['services'] if r['station'] == 'first']
                # Unknown mechanics cannot be silently ordered below a miss.
                row[policy] = None if any(r['met'] is None for r in measured) else sum(r['met'] for r in measured)
            pairs.setdefault(order, {})[subject['subject']] = row
    return pairs


def study(subjects=SUBJECTS, cases=None, reader=READER):
    pins = rules()
    require(reader in READERS and subjects and len(set(subjects)) == len(subjects), 'expected distinct subjects and reviewed reader')
    with tempfile.TemporaryDirectory(prefix='prep-study-') as work:
        rows = [run_subject(work, s, cases, reader) for s in subjects]
    return dict(edition='preparation-study-v2', rankingEligible=False, populationWeights=None, formalScore=None,
                scope=dict(level=LEVEL, unit='one base-class service seat and separate source-selected reader',
                           acquisition='conditional initial histories, not frequency samples',
                           effects='listed local prepared-slot services only; no credit inferred for other methods',
                           restAndInformationExecuted=True, completeCharacter=False, completeAdventure=False,
                           unboundEffects=['See Invisibility'],
                           omitted=['other casting routes, equipment and class features', 'other actors, sites and combat']),
                program={k: sha((HERE/v).read_bytes()) for k, v in {'py': 'preparation_study.py',
                         'mjs': 'preparation_study.mjs', 'services': 'preparation_services.mjs'}.items()},
                sources=pins, readerPick=reader, firstShiftRequestsMet=paired_readings(rows), subjects=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--subject', action='append', choices=SUBJECTS)
    parser.add_argument('--reader', choices=READERS, default=READER)
    parser.add_argument('--case', action='append', dest='cases', help='例如 relay-targeted 或 clinic-baseline')
    args = parser.parse_args()
    print(json.dumps(study(args.subject or SUBJECTS, args.cases, args.reader), ensure_ascii=False, separators=(',', ':')))
