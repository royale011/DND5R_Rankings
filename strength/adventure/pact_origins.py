"""Read-only origins of three mixed `known` entries in XPHB Warlock profiles."""
from collections import defaultdict
from contextlib import nullcontext

from strength.resources import Catalog, cold_cards
from . import inputs, pact_tome, party_edition, source_access, warlock_invocation_choices
from .access_evidence import DATA, PublicSources, SheetWitnesses, pathref
from .live_pilot import encode, sha
from .source_access import stamp
from .source_inheritance import BindingGap

EDITION = 'adventure-warlock-known-origins-v1'
MAGIC, FAMILIAR, DEAD = 'Detect Magic', 'Find Familiar', 'Speak with Dead'
PRINTS = {
    MAGIC: (96, '8d2dc342103b5a1ff9feca40a7cd54b09b5e7985cd17330c5b1701330b237415'),
    FAMILIAR: (135, 'f00c4664c5e37c142b404cecd085b33dcf0ec78b6a06bb29e9fbffb6b84ce3bb'),
    DEAD: (318, '6403ebdb1f895dd5d079304d184e50f99fec688026fdc765b8fb7e813d3864d8'),
}
CLASS = pact_tome.RULES['invocations'][0]
OPTION = warlock_invocation_choices.PATH
TOME, CHAIN, WHISPERS = 'Pact of the Tome', 'Pact of the Chain', 'Whispers of the Grave'
UNDEAD, UNDYING = 'Warlock/Undead Patron/RHW', 'Warlock/The Undying/SCAG'
FIELDS = ('known', 'mastery', 'ritual', 'releasable', 'free', 'flex', 'shortBook', 'longBook')
TYPED = ('chosen', 'always', 'free', 'expanded', 'book', 'cantrips', 'onceSlot')
MODES = {'书契': TOME, '坟茔殁语': WHISPERS}


def _fields(profile, name):
    return [k for k in FIELDS if name in profile.get(k, ())]


def _code(fn):
    return getattr(fn, '__wrapped__', fn).__code__


class _Origins(SheetWitnesses):
    """Join real returns to pack(rr), before aggregation can merge card paths."""
    def __init__(self, identity, modules):
        super().__init__(identity)
        import cards
        self.base_access = _code(cards.Card.base_access)
        self.subject_access = _code(modules[2].inputs.Subject.base_access)
        self.access = {self.base_access, self.subject_access}
        self.profile = _code(modules[2].inputs.profile)
        self.inherited = _code(cold_cards.inherited_core)
        self.published = _code(modules[2].raw_profile)
        self.normal = _code(modules[2].normal)
        self.pack = _code(cold_cards.pack)
        self.options = _code(cold_cards.options)
        self.modes = defaultdict(dict)
        self.bodies = {}
        self.normal_returns = {}
        self.final = defaultdict(list)
        self.producers = {}

    def ref(self, code):
        if code not in self.producers:
            self.producers[code] = pathref(code.co_filename, code.co_qualname)
        return self.producers[code]

    def link(self, body):
        item = self.bodies.get(id(body))
        return item[1] if item and item[0] is body else None

    def observe(self, frame, event, result):
        if event != 'return':
            return
        code = frame.f_code
        if code is self.pack and isinstance(result, str) and frame.f_back.f_code is self.options:
            env = frame.f_back.f_locals
            raw, final = env['raw'], env['rr']
            self.final[result].append(self.link(raw) if all(
                _fields(raw, n) == _fields(final, n) for n in PRINTS) else None)
        elif code in self.access:
            env, parent = frame.f_locals, frame.f_back
            if env['name'] not in PRINTS or parent is None:
                return
            while parent.f_code in self.access and parent.f_back is not None:
                parent = parent.f_back
            if parent.f_code in (self.profile, self.inherited) and env['self'] is parent.f_locals['c']:
                self.modes[parent][env['name'], bool(env['ritual']), code] = result
        elif code is self.normal and isinstance(result, dict):
            env = frame.f_locals
            self.normal_returns[tuple(env[k] for k in ('cls', 'lv', 'variant', 'window', 'stock'))] = self.link(result)
        elif code in (self.profile, self.inherited, self.published):
            modes = self.modes.pop(frame, {})
            if isinstance(result, dict) and result.get('cls') == 'Warlock':
                self.capture(code, frame.f_locals, result, modes)

    def capture(self, code, env, result, modes):
        c = env['c']
        actor = dict(identity=getattr(c, 'key', 'Warlock'), level=c.lv, sheet=c.sheet,
                     variant=c.variant, window=c.window, stock=c.stock)
        witness = dict(actor=actor, producer=self.ref(code), entries={})
        inherited = None
        if code is self.published:
            actor.update(mode=c.mode, branch=c.branch, investment=c.invest, related=c.related)
            if c.core:
                inherited = self.normal_returns.get((c.cls, c.lv, c.variant, c.window, c.stock))
            typed = dict(zip(TYPED, c.sheet_data))
            fixed = typed['always'] | typed['free'] | typed['cantrips'] | typed['onceSlot']
            typed_bound = (list(typed['chosen']) == list(env['chosen']) and set(env['added']) == fixed
                           and sorted(set(typed['chosen']) | fixed) == result['publication']['innateKnown'])
            base_known = set(env['base'].known) if c.core else set()
        for n in PRINTS:
            w = dict(fields=_fields(result, n))
            if code is self.published:
                w['typed'] = [k for k in TYPED if n in typed[k]] if typed_bound else None
                w['fixedPosition'] = typed_bound and n in typed['always']
                if inherited and n not in base_known and 'known' in inherited['entries'][n]['fields'] and 'known' in w['fields']:
                    w['inherited'] = dict(actor=inherited['actor'], producer=inherited['producer'], entry=inherited['entries'][n])
            else:
                w['access'] = [dict(ritual=r, mode=mode, producer=self.ref(fn))
                               for (name, r, fn), mode in modes.items() if name == n]
                w['ordinaryPosition'] = n in c.known and n in result.get('releasable', ())
                # Official Subject checks the fixed extra group before calling Card.
                w['fixedPosition'] = (modes.get((n, False, self.subject_access)) == '常备'
                    and (n, False, self.base_access) not in modes and n in c.extra[0]
                    and n not in c.extra[1])
            witness['entries'][n] = w
        self.bodies[id(result)] = result, witness


def _pin(public, path, pointer, expected):
    row, ref = public.at(path, pointer)
    if sha(encode(row)) != expected:
        raise ValueError(f'unreviewed origin evidence: {path}#{pointer}')
    return row, dict(ref, object_sha256=expected)


def _sources(public):
    rows, refs = {}, {}
    for n, (i, digest) in PRINTS.items():
        rows[n], refs[n] = _pin(public, DATA+'/spells/spells-xphb.json', f'/spell/{i}', digest)
    specs = {
        'class': (CLASS, '/class/1', 'f324a1fac3383e5164c4f008094ffaec6f89fcaf773ab5b69b5dde1f921297f5'),
        'invocations': pact_tome.RULES['invocations'], 'pactMagic': pact_tome.RULES['pactMagic'],
        TOME: pact_tome.RULES['tome'],
        CHAIN: (OPTION, '/optionalfeature/149', '128b048eaa4d829bbf62e2cddb3063f6d2f0fa809aee681b6023108061b4d979'),
        WHISPERS: (OPTION, '/optionalfeature/230', 'e3d9a34b2cf8d24aa9107c74f0b01dd47e95f0164b3940df4c31141dcf7d0851'),
        'legacyWhispers': (OPTION, '/optionalfeature/229', 'c92bf49d007bc1bcdf1813e9d14ad381ffb52d617346962d9bc28329216be521'),
        'legacySight': (OPTION, '/optionalfeature/60', 'af8a2743f3b447be3dd764b61e78e7395719a23f754384c58550512dd0009cb7'),
        'ritual': (DATA+'/variantrules.json', '/variantrule/184', '6469ab47b01faeee64216c07f8c058c9929e2871daaba1a2f8d6786aef7cde5b'),
    }
    return rows, refs, {k: _pin(public, *spec) for k, spec in specs.items()}


def _patron(public, identity, subject):
    where = (subject['path'], subject['pointer']) if subject else None
    if identity == UNDEAD and where == (CLASS, '/subclass/22'):
        specs = [('/subclass/22', '20b3db517a5bc2b3531e931cd3a6282008477b90e5e7df8bc699c165b97dadc6'),
                 ('/subclassFeature/60', '49318f83ad79341528e24f3476225b296ca9176d45d418219b704cde9047729c'),
                 ('/subclassFeature/62', '098e7f22b93ecd530ef5e23fd641f1380af6d6d6edaee2fd615c64d7fdceaf0a')]
        return 'always-prepared', [_pin(public, CLASS, *s)[1] for s in specs]
    if identity == UNDYING and where == (CLASS, '/subclass/7'):
        specs = [('/subclass/7', '37001d0a77d8e98d0a80683532e805a74c658d59447439aad2473b3f8b3bec67'),
                 ('/subclass/6', '1b1cfd71c33f25de21d81020d599a18a82431d0c4130bfb31efe7b968c57b066'),
                 ('/subclassFeature/66', '99b29d87f1d0e87c461b85e8e1e44c5576cf2d9b64f4e8b9d22a004dff8efb33'),
                 ('/subclassFeature/15', '3c0320635047687b5920a9b15f2c701249d0e266417b7a51d53f774dd135b089')]
        return 'expanded-list-only', [_pin(public, CLASS, *s)[1] for s in specs]
    return None, []


def _spell_evidence(name, profile, paths, exact_print, membership, patron, identity, level):
    fields = _fields(profile, name)
    evidence = dict(fields=fields, exact_print=exact_print, origins=[], admissions=[], unresolved=[])
    modes, agreed = set(), bool(paths) and all(paths)
    ordinary = fixed = agreed
    for path in paths:
        if path is None:
            continue
        entry = path['entries'][name]
        inherited = entry.get('inherited')
        played = inherited['entry'] if inherited else entry
        modes.update(MODES[a['mode']] for a in played.get('access', ())
                     if not a['ritual'] and a['mode'] in MODES and 'known' in played['fields'])
        fixed &= entry['fixedPosition'] and path['actor']['identity'] == identity
        ordinary &= ('chosen' in (entry.get('typed') or ()) and path['actor']['identity'] == identity or
                     played.get('ordinaryPosition', False) and not inherited)
    if not agreed:
        evidence['unresolved'].append('not every contributing normalized alternative has a joined producer witness')
    if not exact_print:
        evidence['unresolved'].append('selected semantic/producer spell body does not match audit printing')
    if membership:
        evidence['ordinaryEligibilityRef'] = membership
    patron_kind, patron_refs = patron
    if name == DEAD and level >= 5 and patron_kind:
        evidence['patronRule'] = dict(kind=patron_kind, unlock=5, refs=patron_refs)
    if 'known' in fields and exact_print:
        if name == DEAD and level >= 5 and patron_kind == 'always-prepared' and fixed:
            evidence['admissions'].append(dict(basis='Undead Spells', route='always-prepared',
                                               costs=['Pact Magic slot; normal spell components'], refs=patron_refs))
        if ordinary and membership and 'releasable' in fields and not modes:
            evidence['admissions'].append(dict(basis='Pact Magic', route='occupied-preparation',
                                               costs=['Pact Magic slot or prepared ritual; normal components'], refs=[membership]))
    for mode in sorted(modes):
        evidence['origins'].append(dict(basis=mode, kind='implicit-Card-branch', acquisition_verified=False))
        evidence['unresolved'].append('no independent invocation selection or replacement history: '+mode)
        if mode == TOME:
            evidence['unresolved'].append('no authenticated rest-end selections, creator or current Book of Shadows custody')
        elif mode == WHISPERS:
            evidence['unresolved'].append('seventh level unlocks eligibility, not selection or a casting receipt')
        if identity == 'Warlock' and mode == TOME and 'ritual' in fields and exact_print:
            evidence['legacyProjection'] = dict(basis='pact-book', route='book-ritual', acquisition='acquired', verified=False)
        elif identity == 'Warlock' and mode == WHISPERS and level >= 7 and 'mastery' in fields and exact_print:
            evidence['legacyProjection'] = dict(basis='whispers', route='direct', acquisition='acquired', verified=False)
    if 'known' in fields and not evidence['admissions']:
        evidence['unresolved'].append('known entry is not an independently verified acquisition')
    return evidence


def review(identity, level, *, index=None):
    """Audit the exact default source input, without constructing a new actor."""
    if type(level) is not int or not 1 <= level <= 20:
        raise ValueError('expected a Warlock class level from 1 to 20')
    with inputs.full_vocabulary() as modules:
        s = modules[0].get(identity)
        if s is None or s.cls != 'Warlock' or s.mapped or level > s.limit:
            raise ValueError('expected a represented Warlock identity and legal level')
        observer = _Origins(identity, modules)
    packet = observer.produce(inputs.produce, identity, level)
    original = stamp(packet)
    with (Catalog(index) if index is not None else nullcontext()) as catalog, inputs.full_vocabulary() as modules:
        import cards, character_spells, recon_cards
        from dpr.resource_matrix.model import spell_data
        public = PublicSources(catalog)
        s = modules[0][identity]
        gaps = []
        try:
            subject = public.subject(s).raw_ref
        except BindingGap as exc:
            subject = None
            gaps.append(str(exc))
        if s.obj.get('classSource') not in (None, 'XPHB'):
            gaps.append('legacy subclass source is not itself an XPHB binding; comparison branch alone does not establish compatibility')
        rows, refs, rules = _sources(public)
        patron = _patron(public, identity, subject)
        membership = {n: public.membership('XPHB', n, 'Warlock', 'XPHB') for n in PRINTS}
        roles = {
            TOME: dict(spells=[FAMILIAR, MAGIC], positions=1, minimumWarlockLevel=1,
                       activation='actual short/long rest end: three cantrips and two rank-one rituals not already prepared',
                       actor='creator only, on person; book ends on replacement or death',
                       costs=['Pact Magic slot at printed base time', 'prepared ritual: no slot, add ten minutes', 'normal components'],
                       overlap='Chain learn versus Tome already prepared is unresolved; not assumed absent'),
            CHAIN: dict(spells=[FAMILIAR], positions=1, minimumWarlockLevel=1,
                        costs=['one Magic action, no slot, normal components'],
                        actor='invocation owner; not evidence of a Tome book or ordinary preparation'),
            WHISPERS: dict(spells=[DEAD], positions=1, minimumWarlockLevel=7,
                           costs=['printed time and components, no slot or printed recharge'], actor='invocation owner'),
        }
        table = rules['class'][0]['classTableGroups'][0]['rows']
        db = character_spells.db(identity, False)
        model = spell_data()
        families = []
        for i, group in enumerate(packet['profiles']):
            alternatives = []
            for j, p in enumerate(group['alternatives']):
                paths = observer.final.get(cold_cards.pack(p), [])
                selected_db = db if p.get('publication') else modules[2].inputs.SPELL
                prints = {n: all(obj == rows[n] for obj in (selected_db.get(n), modules[2].inputs.SPELL.get(n),
                          cards.SPELL.get(n), recon_cards.SPELLS.get(n), model.get(n, (None,))[0])) for n in PRINTS}
                evidence = {n: _spell_evidence(n, p, paths, prints[n], membership[n], patron, identity, level) for n in PRINTS}
                alternatives.append(dict(family=i, alternative=j, profile_sha256=stamp(p),
                    paths=paths, spells=evidence, invocation_history='unresolved; no dated choices or replacements in this input',
                    actor_binding='exact producer alternative only; no live actor or transaction receipt'))
            families.append(dict(weight=group['weight'], alternatives=alternatives))
        if stamp(packet) != original:
            raise ValueError('origin review mutated the source input')
        return dict(edition=EDITION, identity=identity, level=level, input_edition=packet['input_edition'],
                    input_sha256=original, subjectRef=subject, declaredSubclassClassSource=s.obj.get('classSource'),
                    unresolved=gaps, profiles=families, invocation_capacity=table[level-1][0],
                    invocation_progression=[r[0] for r in table[:level]],
                    invocation_replacement='at most one on gaining a Warlock level; cannot remove a prerequisite of another owned invocation',
                    prints={n: dict(ref=refs[n], uid=n+'|XPHB', level=r['level'], time=r['time'],
                                   components=r['components'], ritual=bool(r.get('meta', {}).get('ritual')))
                            for n, r in rows.items()},
                    ruleRefs={k: ref for k, (_, ref) in rules.items()}, invocation_routes=roles,
                    producerRefs=[pathref(m.__file__, symbol) for m, symbol in (
                        (inputs, 'produce'), (cold_cards, 'options'), (recon_cards, 'access'), (source_access, 'project'),
                        (party_edition, 'build'), (pact_tome, 'qualify'), (warlock_invocation_choices, 'qualify'))],
                    payment_authority=False, acquisition_search_complete=False, ranking_eligible=False)
