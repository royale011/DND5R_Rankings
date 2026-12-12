"""Project a fixed source build. No rest events, effects, or payment quotes.

`planner` is input to normalizeAccess/createPreparationPlanner after adding
catalog and actorId. A payment adapter must handle the specific grant basis,
not merely match a spell name. Producer evidence is not a casting permission.
"""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path

from .access_evidence import pathref, sha
from .card_evidence import AccessSources, CardWitnesses, book_fields, owned_base_book
from . import mapped_access, maverick, source_inheritance
from .source_inheritance import BindingGap, Record

EDITION = 'adventure-source-access-v1'
DAILY = {'Cleric', 'Druid', 'Paladin', 'Ranger'}
LEARNED = {'Bard', 'Sorcerer', 'Warlock'}
CORE24 = DAILY | LEARNED | {'Wizard', 'Barbarian', 'Fighter', 'Monk', 'Rogue'}


def names(value, label):
    if value is None:
        return set()
    if not isinstance(value, (list, tuple, set, frozenset, dict)) or not all(isinstance(n, str) and n for n in value):
        raise ValueError(f'{label}: expected producer spell names or a name-keyed record')
    return set(value)


def progression(obj, field, lv):
    prog = obj.get(field)
    if isinstance(prog, list) and len(prog) >= lv and type(prog[lv-1]) is int:
        return prog[lv-1]
    return None


def stamp(obj):
    from strength.function.core import packed
    return sha(packed(obj).encode())


def project(packet, p, family, alternative, modules, public, witnesses):
    import casting_book as cb
    import character_spells as cs
    import recon_cards as recon
    import cards
    from dpr.resource_matrix.model import spell_data

    ident, lv, cls = packet['identity'], packet['level'], p['cls']
    if lv != p['level']:
        raise ValueError('alternative has a different level from the source request')
    key = stamp(p)
    build = dict(profile_sha256=key, family=family, alternative=alternative)
    s = modules[0].get(ident)
    base_card = ident == cls and cls in CORE24 | {'Artificer'} and not p.get('short') and not p.get('publication')
    mapping = None
    if s and s.mapped:
        mapping = mapped_access.bind(public, s, modules[0]) if cls == 'Wizard' else None
        if not mapping:
            return {**build, 'status':'unsupported', 'planner':None,
                    'gaps':[dict(basis='mapping', reason='cannot bind the selected public domain, copy lineage and original UA') ]}
        build['mapping'] = mapping
    try:
        if base_card or mapping:
            entry = public.class_entry(cls, 'EFA' if cls=='Artificer' else 'XPHB')
            if not entry or '_copy' in entry[0]:
                raise BindingGap('expected a unique direct public base class record')
            subject = Record(*entry)
        elif s and s.cls == cls:
            subject = public.subject(s)
        else:
            raise BindingGap('no selected public subject for this alternative')
        if subject.steps:
            build['subjectComposition'] = subject.evidence()
        base = subject if base_card or mapping or s.base else public.subject(cb.base_subject(cls))
        if base is not subject and base.steps:
            build['classComposition'] = base.evidence()
    except BindingGap as exc:
        return {**build,'status':'unsupported','planner':None,'gaps':[dict(basis='subject',reason=str(exc))]}
    obj,subject_ref = subject.value,mapping['ruleRef'] if mapping else subject.raw_ref
    base_obj,class_ref = base.value,base.raw_ref
    copied = bool(subject.steps or base.steps)
    class_source = base_obj['source']
    x24 = class_source == 'XPHB'
    sheet = witnesses.find(p)
    card = witnesses.card(p) if base_card else None
    pub = bool(p.get('publication'))
    # This producer uses inputs.profile(Subject), not the published-sheet DB.
    original_card = (copied and not pub and ident in modules[2].inputs.SUBJECTS and
                     s.group in ('官方','EGW对照','Plane Shift 出版对照'))
    gaps = []

    def gap(basis, reason, resource=None, **details):
        row = dict(basis=basis, reason=reason, **details)
        if resource is not None:
            row['resource'] = resource
        if row not in gaps:
            gaps.append(row)

    mode = sheet['mode'] if sheet else ''
    related = sheet['related'] if sheet else packet['variant'] == 'related'
    single_branch = cb.branches(s) if s and not base_card else ('',)
    branch = sheet['branch'] if sheet else single_branch[0] if len(single_branch) == 1 else None
    if branch is None:
        gap('additionalSpells', 'multiple source branches and no exact typed-sheet witness for this alternative')
    if pub and sheet is None:
        gap('sheet_data', 'no unique raw_profile return with a typed sheet equals this final alternative; expanded, fixed, paid book and cantrip choices cannot be reconstructed from known')

    model = spell_data()
    records = modules[2].inputs.SPELL if base_card or original_card else cs.db(ident, related)
    source_rank = None
    if base_card:
        source_rank = cb.top(cards.slot_table(cls, lv))
    elif s and (sheet or cls != 'Spellcaster Sidekick'):
        source_rank = cb.top(cb.slots(ident, lv, mode))
    if source_rank is None:
        gap('rank', 'no slot progression for the selected mode')

    known = names(p.get('known'), 'known')
    releasable = names(p.get('releasable'), 'releasable')
    rawrit = names(p.get('ritual'), 'ritual')
    rawfree = names(p.get('free'), 'free')
    mastery = names(p.get('mastery'), 'mastery')
    selected = set(sheet['chosen']) if sheet else known & releasable
    if sheet and not set(sheet['chosen']) <= known:
        gap('chosen', 'typed choices not all present in final profile; omitted choices remain occupied, not ready')
    schedule = cb.grant_rows(ident, branch) if branch is not None and s and not base_card and not s.mapped else ()
    unlocked = {kind:{n for when,k,n in schedule if k == kind and when <= lv}
                for kind in ('always','free','onceSlot','list')}
    always = set(sheet['always']) if sheet else unlocked['always'] & known
    free = (set(sheet['free']) if sheet else unlocked['free'] & known) | rawfree
    once = set(sheet['onceSlot']) if sheet else unlocked['onceSlot'] & known
    expanded = set(sheet['expanded']) if sheet else unlocked['list']
    cans = set(sheet['cantrips']) if sheet else set()
    if mapping:
        mapped_access.effect_gaps(public, mapping, lv, gap)
        for n in sorted(always | free | once | expanded | cans):
            gap('mapped-grant','sheet label alone does not establish an independent mapped feature grant',n)
        always,free,once,expanded,cans = set(),set(),set(),set(),set()
        if sheet:
            for n in sheet['unresolved']:
                gap('normalization','typed position did not reconcile with the final returned preparation/book',n)
    intrinsic_always={}
    if base_card:
        for owner,spell,feature,minimum in [('Druid','Speak with Animals','Druidic',1),
                ('Warlock','Contact Other Plane','Contact Patron',9),('Ranger',"Hunter's Mark",'Favored Enemy',1),
                ('Paladin','Divine Smite',"Paladin's Smite",2)]:
            if cls==owner and lv>=minimum and spell in known:
                ref=public.class_feature(base_obj,feature,lv)
                if ref:always.add(spell);intrinsic_always[spell]=ref
                else:gap('always','intrinsic prepared grant lacks its feature source',spell)

    spell_cache = {}
    prints = {}

    def printed(n, basis):
        # Registers prints, public references and gaps; visit name sets in stable order.
        if n not in spell_cache:
            rec = records.get(n)
            spell_cache[n] = public.spell(rec) if rec and rec.get('name') == n and rec.get('source') else None
            if mapping and not spell_cache[n] and rec and rec.get('source') == s.book:
                spell_cache[n] = public.locate(rec,'spell',mapping['domainRef']['path'],exact=True)
        hit = spell_cache[n]
        if not hit:
            gap(basis, 'no unique public spell printing for producer key sha256:'+sha(n.encode()))
            return None
        rec, ref = hit
        prints[n] = dict(rank=rec['level'], source=rec['source'], sourceRef=ref)
        return rec

    # The copy authenticates data, not a grant. Bind each projected route to
    # the selected branch, unlock, literal UID and actual producer printing.
    additional_refs = {}
    if copied:
        entries = source_inheritance.additional(public,subject,branch,lv,source_rank,base=s.base,gap=gap)
        proof = []
        for kind,group in [('always',always),('free',free),('onceSlot',once),('list',expanded)]:
            for n in sorted(group):
                r = printed(n,kind)
                ref,reprint = source_inheritance.qualify(public,entries,kind,r,x24) if r else (None,None)
                if (not ref or n not in unlocked[kind] or kind=='free' and not sheet and n not in rawfree):
                    group.remove(n)
                    gap(kind,'no verified unlocked additional-spell route for this printing and producer position',n)
                else:
                    additional_refs[kind,n] = ref
                    proof.append(dict(kind=kind,resource=n,branch=branch,grantRef=ref,reprintRef=reprint,
                                      spellRef=prints[n]['sourceRef']))
        build['additionalSpellEvidence'] = proof

    full_list = ((x24 and cls in DAILY) or (cls == 'Artificer' and class_source == 'TCE') or
                 base_obj.get('preparedSpellsChange') == 'restLong' or
                 (cls == 'Apothecary' and p.get('fullLongPreparation') is True and 'preparedSpells' in base_obj))
    wizard = cls == 'Wizard' and x24
    learned = ((x24 and cls in LEARNED) or 'spellsKnownProgression' in obj or
               'spellsKnownProgression' in base_obj)
    if sheet and not full_list and not wizard:
        from spell_growth import bound
        learned |= bound(ident) or ident == 'Gunslinger/Spellslinger/ValdaGunslinger'
    full_list = full_list and not wizard

    inventory, membership_evidence = {}, {}
    native_owner = [(cls,class_source)]
    list_owners = native_owner
    secrets = None
    if cls == 'Bard' and x24 and lv >= 10:
        # Magical Secrets expands new or replaced leveled preparations. The
        # separate Cantrips progression continues to name the Bard list.
        secrets = public.class_feature(base_obj, 'Magical Secrets', lv)
        if (not secrets or secrets['pointer'] != '/classFeature/39' or
                stamp(public.at(secrets['path'],secrets['pointer'])[0]) !=
                '1c8e20655419010bd7ff40704aa4bd8691123ca48f32faaf09bfdd13fa3432e2'):
            raise ValueError('review changed XPHB Magical Secrets')
        list_owners = native_owner + [(other,'XPHB') for other in ('Cleric','Druid','Wizard')]
    if base_card:
        legal = {n for n in records if cards.native(cls,n)}
    else:
        legal = cb.legal_list(ident, mode, related) if s and (sheet or cls != 'Spellcaster Sidekick') else set()
    if secrets:
        # Stay on the character's actual shelf. This is only a candidate set;
        # list_member still has to prove the selected printing and class.
        additional = tuple(owner for owner,_ in list_owners[1:])
        legal = legal | {n for n,r in records.items() if r.get('level', 0) > 0 and
                         (any(cards.native(owner,n) for owner in additional) if base_card
                          else n in model and any(owner in model[n][1] for owner in additional))}
    if not base_card and cls == 'Spellcaster Sidekick' and not sheet:
        gap('class-list', 'sidekick spell list depends on the selected mode')
    explicit = {}
    for owner,field in ((base,'classSpells'), (subject,'subclassSpells')):
        for i, uid in enumerate(owner.value.get(field, ())):
            if isinstance(uid, str) and not (copied and '#' in uid):
                bits = uid.split('#')[0].split('|')
                explicit[bits[0].casefold(), (bits[1] if len(bits)>1 and bits[1] else 'PHB').casefold()] = (owner,field,i)
    for n in sorted(set(legal) | expanded):
        r = records.get(n)
        if not r or source_rank is None or not 0 <= r['level'] <= source_rank:
            continue
        r = printed(n, 'class-list')
        if not r:
            continue
        uid = explicit.get((n.casefold(),r['source'].casefold()))
        if n in expanded:
            qualifier = additional_refs.get(('list',n),subject_ref)
            detail = dict(rule='expanded', branch=branch)
        elif uid:
            owner,field,index = uid
            qualifier = owner.ref_at(public,field,index)
            detail = dict(rule=field)
        else:
            owners = list_owners if r['level'] > 0 else native_owner
            for owner, src in owners:
                qualifier, detail = public.list_member(r, n_cls := owner, src, model.get(n))
                if qualifier:
                    entry = public.class_entry(n_cls,src)
                    detail['listClassRef'] = entry[1] if entry else class_ref
                    if secrets and owner != cls:
                        detail['selectionRef'] = secrets
                    break
        if not qualifier:
            gap('class-list', 'selected public printing lacks a verified applicable class membership', n,
                spellRef=prints[n]['sourceRef'], classRef=class_ref,
                sought=[list(k) for k in (list_owners if r['level'] > 0 else native_owner)])
            continue
        inventory[n] = qualifier
        membership_evidence[n] = dict(**detail, membershipRef=qualifier, classRef=class_ref,
                                      spellRef=prints[n]['sourceRef'])

    grants, bases, feature_evidence = [], {}, {}

    def grant(n, route, acq, basis, ref, book=None):
        gid = json.dumps([basis, route, n], ensure_ascii=False, separators=(',',':'))
        if gid not in bases:
            row = dict(id=gid, resource=n, route=route, acquisition=acq, sourceRef=ref)
            if book:
                row['book'] = book
            grants.append(row)
            bases[gid] = basis
        return gid

    bonus_picks = {}
    if ident == maverick.IDENTITY and lv >= 3:
        try:
            proof = maverick.preparations(public, subject_ref, class_ref, p, sheet, inventory, printed, model)
        except BindingGap as exc:
            gap('maverick-spells', str(exc))
            return {**build, 'subjectRef':subject_ref, 'status':'unsupported', 'planner':None, 'gaps':gaps}
        build['maverickPreparations'] = proof
        bonus_picks = proof['bonusSelections']
        # The planner has one interchangeable pool. Expose only the bound picks,
        # not three unrestricted class lists. EFA members already have a route.
        for n in sorted(bonus_picks.keys() - inventory.keys()):
            gid = grant(n, 'prepared', 'class-list', 'maverick-spells', proof['featureRef'])
            feature_evidence[gid] = dict(**bonus_picks[n], featureRef=proof['featureRef'], spellRef=prints[n]['sourceRef'])
        gap('maverick-cantrip', 'no separate subclass cantrip selection identified by the preparation producer')

    for n, ref in inventory.items():
        ordinary = full_list and prints[n]['rank'] > 0
        grant(n, 'prepared' if prints[n]['rank'] else 'direct', 'class-list' if ordinary else 'eligible',
              'class-list' if ordinary else 'elective', ref)

    book = set()
    paid_refs = {}
    feature_refs = {}
    if wizard:
        for feature in ('Spellcasting','Ritual Adept','Memorize Spell','Spell Mastery','Signature Spells'):
            ref = public.class_feature(base_obj, feature, lv)
            if ref:
                feature_refs[feature] = ref
        if mapping and sheet:
            book, journal = mapped_access.acquired(public, mapping, modules[0][s.mapped], sheet,
                                                   inventory, printed, model, lv, ident, gap)
            build['mappedBookEvidence'] = journal
            paid_refs = {r['resource']:mapping['initiateRef'] for r in journal['replacements']}
        elif sheet:
            book = set(sheet['book'])
        elif original_card:
            # Only the returned Wizard ordinary/book positions of this option;
            # no growth journal, no reconstruction from ritual, known or feats.
            book = set().union(*book_fields(p).values())
            gap('book','only explicit final Wizard book positions bound; latent growth acquisitions not reconstructed')
        elif base_card:
            book = owned_base_book(p, card)
            if card:
                fixed_book = known & set(card['mastery'] + card['signature'])
                always |= fixed_book
                book |= fixed_book
                if book_fields(p) != card['fields']:
                    gap('book', 'subsequent edit of named book positions; latent growth entries not reconstructed')
            else:
                gap('book', 'no unique bound base Card; retaining only explicit ordinary and book positions')
        else:
            gap('book', 'no bound final paid spellbook; a publication Wizard delta is not an acquisition ledger')
        if copied:
            for n in sorted(book-inventory.keys()):
                gap('book','book position lacks verified list membership for this printing',n)
            book.intersection_update(inventory)
    elif sheet and sheet['book']:
        gap('book', 'typed book exists but its preparation rule is not the XPHB Wizard rule')

    def in_rank(n, basis):
        r = printed(n, basis)
        if not r:
            return False
        if source_rank is None or not 0 < r['level'] <= source_rank:
            gap(basis, 'not a leveled spell within the selected class slot progression', n)
            return False
        return True

    book = {n for n in sorted(book) if in_rank(n,'book')}
    long_book, short_book = set(book), set()
    if wizard and lv >= 5:
        short_book.update(book)
    for n in sorted(book):
        grant(n,'prepared','acquired','spellbook',paid_refs.get(n,feature_refs.get('Spellcasting',class_ref)))
        if spell_cache[n][0].get('meta',{}).get('ritual'):
            grant(n,'book-ritual','acquired','wizard-ritual',feature_refs.get('Ritual Adept',class_ref),'longBook')
    if base_card and cls == 'Warlock':
        for n in sorted(rawrit & {'Find Familiar','Detect Magic'}):
            r = printed(n, 'pact-book')
            if r and r.get('meta',{}).get('ritual'):
                long_book.add(n)
                grant(n,'book-ritual','acquired','pact-book',class_ref,'longBook')
    for n in sorted(rawrit-long_book):
        if printed(n,'ritual'):
            gap('ritual', 'ritual marker does not identify an owned ritual book', n)

    arc = names(p.get('arcanum'), 'arcanum')
    formula = None
    fb = p.get('formulaBook')
    if fb:
        if cls != 'Apothecary' or not isinstance(fb,dict) or not {'chosen','shelf'} <= fb.keys():
            gap('formulaBook', 'formula replacement requires the Apothecary chosen and shelf records')
        else:
            ranks = {}
            for field in ('chosen','shelf'):
                ranks[field] = {}
                for n in sorted(names(fb[field], 'formulaBook.'+field)):
                    r = printed(n, 'formulaBook.'+field)
                    if not r:
                        continue
                    rank = r['level']
                    if isinstance(fb[field],dict) and fb[field][n] != rank or not 6 <= rank <= 9 or lv < 2*rank-1:
                        gap('formulaBook', 'formula not unlocked or source and shelf rank disagree', n)
                        continue
                    ranks[field][n] = rank
            if set(ranks['chosen']) == arc and arc == names(fb['chosen'],'formulaBook.chosen'):
                formula = {'chosen':ranks['chosen'], 'shelf':{**ranks['shelf'], **ranks['chosen']}}
                for n in formula['shelf']:
                    grant(n,'formula','acquired','formula-book',class_ref)
            else:
                gap('formulaBook','selected formulas do not reconcile to the final arcanum lane')
    arc = {n for n in sorted(arc) if printed(n,'arcanum')}
    if not formula:
        for n in sorted(arc):
            if base_card and cls == 'Warlock' and n in {v for l,v in recon.ARCANA.items() if l<=lv}:
                grant(n,'direct','acquired','fixed-arcanum',class_ref)
            else:
                gap('arcanum','no verified non-formula arcanum grant for this class, level and selection',n)
    formula_names = set(formula['shelf']) if formula else arc
    discoveries = {}
    if ident == 'Bard/College of Lore/XPHB' and lv >= 6:
        # This table selected two spells at level six. The feature also permits
        # cantrips, but those would need their own selection history.
        import actor, registry, specialist_rules
        picks = registry.EXTRA_SPELLS.get(ident)
        sub, source = public.at('5etools-src/data/class/class-bard.json', '/subclass/18')
        rule, ref = public.at(source['path'], '/subclassFeature/73')
        if (source != subject_ref or not x24 or cls != 'Bard' or p.get('short')!='Lore'
                or source['sha256'] != '6a5529d642061f3b8c84304051b0c2fe61c1040e930ad39275396460fb9dcf27'
                or rule['name']!='Magical Discoveries' or rule['level']!=6
                or 'Magical Discoveries|Bard|XPHB|Lore|XPHB|6' not in sub['subclassFeatures']
                or picks!=((6,'Counterspell','always'),(6,'Revivify','always'))
                or actor.extra_access(ident,lv,0,'常规')[0]!=frozenset(x[1] for x in picks)):
            raise ValueError('review changed College of Lore selection or granting feature')
        for _, n, _ in picks:
            r=printed(n,'magical-discoveries')
            if not r or r['source']!='XPHB' or not 1 <= r['level'] <= 3 or n not in known or n in releasable:
                gap('magical-discoveries','missing separately elected sixth-level preparation',n)
                continue
            for owner in ('Cleric','Druid','Wizard'):
                membership,_=public.list_member(r,owner,'XPHB',model.get(n))
                if membership:
                    always.add(n)
                    additional_refs['always',n]=ref
                    discoveries[n]=dict(unlockedAt=6, featureRef=ref, listOwner=owner,
                        membershipRef=membership, spellRef=prints[n]['sourceRef'],
                        selectionRef=pathref(specialist_rules.__file__, 'register:Bard/Lore'))
                    break
            else:
                gap('magical-discoveries','no verified sixth-level list membership',n)
    creation_words = {}
    if cls == 'Bard' and x24 and lv == 20:
        words = public.class_feature(base_obj,'Words of Creation',lv)
        if (not words or words['pointer'] != '/classFeature/45' or
                stamp(public.at(words['path'],words['pointer'])[0]) !=
                '9301c0809b6196c0e2f5379472287c85334672ef77a581f1ca6a732e4ba81634'):
            raise ValueError('review changed XPHB Words of Creation')
        for n in ('Power Word Heal','Power Word Kill'):
            raw=printed(n,'bard-words-of-creation')
            if not raw or raw['source']!='XPHB' or n not in known:
                gap('bard-words-of-creation','fixed grant is absent from this build or printing',n)
                continue
            creation_words[n]=words
    original_always = set(always)
    always.update(creation_words)
    adept_always, adept_ref = set(), None
    feat_card = sheet if mapping else card
    feat_levels=feat_card.get('featAtAlternatives',[feat_card['featAt']]) if feat_card else []
    if feat_card and any(feat_levels) and p.get('evocation'):
        hits = public.rows('5etools-src/data/feats.json','feat').get(('Evocation Adept','AU'),())
        if len(hits)!=1 or not all(type(x) is int and 4<=x<=lv for x in feat_levels) or not source_rank:
            gap('evocation-adept','paid feat prerequisite or exact source is missing')
        else:
            feat,adept_ref=public.at('5etools-src/data/feats.json',hits[0][1])
            unlocked={}
            for row in feat.get('additionalSpells',()):
                for rank,uids in row.get('prepared',{}).items():
                    if len(rank)!=2 or rank[0]!='s' or not rank[1].isdigit():
                        raise ValueError('review changed Evocation Adept unlock schema')
                    if int(rank[1])<=source_rank:
                        for uid in uids:
                            n,src=uid.split('|');unlocked[n.casefold()]=src.casefold()
            for n in sorted(known.intersection(feat_card['featNames'])):
                if in_rank(n,'evocation-adept') and unlocked.get(n.casefold())==prints[n]['source'].casefold():
                    adept_always.add(n)
                else:gap('evocation-adept','producer access does not match the unlocked feat printing',n)
            always.update(adept_always)
    always = {n for n in sorted(always) if printed(n,'always')}
    overlap = always & formula_names
    if overlap:
        return {**build, 'status':'unsupported','planner':None,'subjectRef':subject_ref,
                'gaps':gaps+[dict(basis='always',reason='independent always and formula grants overlap; normalizeAccess cannot represent both',resources=sorted(overlap))]}
    for n in sorted(always):
        if n not in original_always:
            continue
        ref = additional_refs.get(('always',n),intrinsic_always.get(n,subject_ref))
        if wizard and card:
            if n in card['signature']:
                ref = feature_refs.get('Signature Spells',ref)
            elif n in card['mastery']:
                ref = feature_refs.get('Spell Mastery',ref)
        gid=grant(n,'prepared','acquired','always',ref)
        if n in discoveries:
            feature_evidence[gid]=discoveries[n]
    for n in sorted(adept_always):
        gid=grant(n,'prepared','acquired','evocation-adept-always',adept_ref)
        feature_evidence[gid]=dict(mode=feat_card['featMode'],featAt=feat_card['featAt'],featAtAlternatives=feat_levels,producer=feat_card['accessProducer'],
                                   featRef=adept_ref,classRef=class_ref,spellRef=prints[n]['sourceRef'])
    for n,ref in creation_words.items():
        gid=grant(n,'prepared','acquired','bard-words-of-creation',ref)
        feature_evidence[gid]=dict(unlockedAt=20,featureRef=ref,spellRef=prints[n]['sourceRef'])

    ordinary, fixed, learned_slots = set(), set(), []
    for n in sorted(selected):
        if not in_rank(n,'chosen'):
            continue
        if learned:
            learned_slots.append(n)
        if n not in known or n in always or n in formula_names:
            continue
        if wizard and n in book or full_list and (n in inventory or n in bonus_picks):
            ordinary.add(n)
        elif learned and (n in inventory or not copied and sheet and n in sheet['chosen']):
            fixed.add(n)
            grant(n,'prepared','acquired','paid-selection',inventory[n] if copied else subject_ref)
        else:
            gap('chosen', 'selected position lacks verified book membership, applicable class list or learned-spell rule', n)

    if base_card:
        cans.update(n for n in known if records.get(n,{}).get('level') == 0)
    for basis, group in [('selected-cantrip',cans), ('free-use',free), ('once-with-slot-condition',once)]:
        for n in sorted(group):
            r = printed(n,basis)
            if r and (basis != 'selected-cantrip' or r['level'] == 0):
                if copied and basis=='selected-cantrip' and n not in inventory:
                    gap(basis,'selected cantrip lacks a verified applicable list',n)
                    continue
                ref = (inventory.get(n) if basis=='selected-cantrip' else
                       additional_refs.get(('free' if basis=='free-use' else 'onceSlot',n))) if copied else None
                grant(n,'direct','acquired',basis,ref or subject_ref)
    for n in sorted(mastery):
        if not printed(n,'mastery'):
            continue
        if base_card and cls == 'Wizard' and lv >= 18 and n in always & book:
            grant(n,'direct','acquired','spell-mastery',feature_refs.get('Spell Mastery',class_ref))
        elif base_card and cls == 'Warlock' and n == 'Speak with Dead' and lv >= 7:
            grant(n,'direct','acquired','whispers',class_ref)
        elif n not in rawrit:
            gap('mastery','mastery flag does not specify a reviewed casting cost or granting feature',n)
    evidenced = {g['resource'] for g in grants if g['acquisition']=='acquired'} | ordinary
    for n in sorted(known-evidenced):
        if printed(n,'known'):
            gap('known','mixed known field alone cannot distinguish fixed preparation, pet, item, feat or other conditional route',n)

    prep_cap = progression(obj,'preparedSpellsProgression',lv)
    if prep_cap is None:
        prep_cap = progression(base_obj,'preparedSpellsProgression',lv)
    if 'maverickPreparations' in build:
        proof = build['maverickPreparations']
        prep_cap = proof['baseLimit'] + proof['bonusLimit']
    applicable = prep_cap
    reported = p.get('prepCapacity')
    # Matching a producer count is build evidence, not a printed exception to
    # the class preparation limit. Never enlarge that limit to make data fit.
    if applicable is not None and type(reported) is int and reported>applicable:
        gap('capacity','producer count exceeds class progression; a printed capacity exception is required')
    if ((applicable is not None and len(ordinary)>applicable) or
            (type(reported) is int and len(ordinary)>reported)):
        return {**build,'subjectRef':subject_ref,'status':'unsupported','planner':None,
                'gaps':gaps+[dict(basis='ordinary', reason='named ordinary occupations exceed evidenced preparation capacity')]}
    if prep_cap is None and (full_list or wizard):
        gap('capacity','no numeric level-specific preparation progression in selected class record')
    # This is positive evidence, not capacity-minus-displayed-name arithmetic:
    # the full producer has accounted for EVERY ordinary selection, and the
    # printed always-prepared rule exempts known overlaps. A later legal window
    # may fill these proved vacancies; unknown omitted positions stay locked.
    vacancies=0;vacancy_ref=None
    bound_positions = (base_card and card and card['fields']==book_fields(p) or
                       mapping and sheet and not sheet['unresolved'] and selected==releasable)
    if (bound_positions and (x24 or cls=='Artificer' and class_source=='EFA') and (full_list or wizard) and
            type(reported) is int and reported==prep_cap==len(selected) and selected<=ordinary|always):
        vacancies=len(selected & always)
        if vacancies:vacancy_ref=public.always_prepared_rule()
    profile = dict(cls=cls, level=lv, known=sorted(ordinary|fixed), releasable=sorted(ordinary),
                   prepCapacity=len(ordinary)+vacancies, longBook=sorted(long_book), shortBook=sorted(short_book),
                   fullLongPreparation=full_list, arcanum=sorted(arc), formulaBook=formula)
    evidence = {k:sorted(n for n in group if n in prints) for k,group in
                [('selected',selected),('free',free),('onceSlot',once),('ritual',rawrit),('mastery',mastery),('cantrips',cans)]}
    if isinstance(p.get('free'), dict):
        evidence['freeCounts'] = {n:v for n,v in p['free'].items() if n in prints and type(v) is int}
    card_summary = None
    if card:
        card_summary = {k:card[k] for k in ('sheet','variant','featAt','profileProducer','capacity')}
        card_summary.update({k:card[k] for k in ('featAtAlternatives','variantAlternatives') if k in card})
        card_summary['sha256'] = stamp(card)
        if wizard:
            card_summary.update(bookProducer=card['bookProducer'], extraProducer=card['extraProducer'],
                                replacements=[r for r in card['replacements'] if printed(r['removed'],'replacement') and printed(r['acquired'],'replacement')])
    return {**build, 'status':'partial' if gaps else 'projected', 'subjectRef':subject_ref, 'classRef':class_ref,
            'sheetWitness':None if not sheet else dict(sha256=stamp(sheet), producer=sheet['producer']),
            'cardWitness':card_summary, 'classFeatures':feature_refs, 'featureEvidence':feature_evidence,
            'inventory':inventory, 'membershipEvidence':membership_evidence, 'prints':prints, 'selectedBuild':evidence,
            'learnedSlots':learned_slots, 'representedSpellbook':sorted(book),
            'occupancy':dict(rulePreparationLimit=prep_cap, reportedLimit=reported,
                             namedInterchangeable=len(ordinary), confirmedVacancies=vacancies,vacancyRuleRef=vacancy_ref,
                             unrepresented=applicable-len(ordinary)-vacancies if applicable is not None and (full_list or wizard) else None),
            'grantBasis':bases, 'planner':dict(profile=profile, grants=grants, alwaysPrepared=sorted(always)),
            'gaps':gaps}


def build(identity, level, *, index=None, window=0, stock=0, variant='same', paid=False):
    from . import inputs, card_evidence, source_extensions
    from strength.resources import Catalog
    with inputs.full_vocabulary() as modules:
        s = modules[0].get(identity)
        witness_type = mapped_access.MappedWitnesses if s and s.mapped else CardWitnesses
        if identity == maverick.IDENTITY and level >= 3:
            witness_type = maverick.Witnesses
        wi = witness_type(identity, modules)
    packet = wi.produce(inputs.produce, identity, level, window=window, stock=stock, variant=variant, paid=paid)
    with (Catalog(index) if index else nullcontext()) as catalog, inputs.full_vocabulary() as modules:
        public = AccessSources(catalog)
        profiles = [dict(weight=row['weight'], alternatives=[project(packet,p,i,j,modules,public,wi)
                    for j,p in enumerate(row['alternatives'])]) for i,row in enumerate(packet['profiles'])]
        import casting_book, character_spells, recon_cards, spell_growth, cards, library
        from strength.resources import cold_cards
        from dpr.resource_matrix import model
        producers = [pathref(m.__file__, 'module') for m in
                     (inputs,cold_cards,casting_book,character_spells,recon_cards,spell_growth,cards,modules[2].inputs,model,
                      library,source_inheritance)]
        # The supplemental-list join also influences *rejected* positions.
        # Fingerprint it even when this particular member gets no new grant.
        producers.extend([pathref(source_extensions.__file__, 'membership'),
                          pathref(Path(source_extensions.__file__).with_suffix('.json'), '')])
        if identity=='Bard/College of Lore/XPHB' and level>=6:
            import actor, registry, specialist_rules
            producers.extend([pathref(actor.__file__,'extra_access'),pathref(registry.__file__,'declare'),
                              pathref(specialist_rules.__file__,'register:Bard/Lore')])
        if witness_type is maverick.Witnesses:
            producers.extend([pathref(maverick.__file__, 'module'), wi.delta_ref, wi.raw_ref,
                              pathref(wi.sheet.co_filename, 'PublishedCard.sheet_data'),
                              pathref(Path(maverick.__file__).with_name('maverick_sources.json'), '')])
        if s and s.mapped:
            import barbs_profiles
            producers.extend(pathref(m.__file__, 'module') for m in (mapped_access, modules[2], barbs_profiles))
        return dict(edition=EDITION, input_edition=packet['input_edition'], identity=identity, level=level,
                    window=window,stock=stock,variant=variant,paid=paid,cohort=packet['cohort'],
                    input_sha256=stamp(packet), producer_sha256=packet['producer_sha256'], producers=producers,
                    projection_sha256=sha(Path(__file__).read_bytes()),
                    evidence_sha256=sha((Path(__file__).parent/'access_evidence.py').read_bytes()),
                    card_evidence_sha256=sha(Path(card_evidence.__file__).read_bytes()),
                    source_spell_count=packet['source_spell_count'], sources=list(public.refs.values()),
                    profiles=profiles, acquisition_search_complete=False)


def main():
    os.environ['DND5R_SOURCE_ONLY_ROSTER'] = '1'
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('identity'); parser.add_argument('level',type=int)
    parser.add_argument('--index',type=Path,help='public resource catalog for prints outside the core data files')
    parser.add_argument('--window',type=int,default=0); parser.add_argument('--stock',type=int,default=0)
    parser.add_argument('--variant',default='same'); parser.add_argument('--paid',action='store_true')
    parser.add_argument('--output',type=Path,required=True)
    args=vars(parser.parse_args()); output=args.pop('output')
    result=build(**args)
    if not any(p['planner'] is not None for r in result['profiles'] for p in r['alternatives']):
        raise SystemExit('no public projectable alternative: '+ '; '.join(sorted({g['reason'] for r in result['profiles'] for p in r['alternatives'] for g in p['gaps']})))
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
