"""Seven-column evidence from ordinary publication options (not base/mapped/Maverick)."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import json
from types import CodeType

from strength.resources.schema import pack as _freeze
from . import dread_lineage
from .access_evidence import pathref, sha
from .card_evidence import AccessSources, CardWitnesses
from .maverick import IDENTITY as MAVERICK
from .source_access import stamp as profile_stamp

COLUMNS = ('chosen', 'always', 'free', 'expanded', 'book', 'cantrips', 'onceSlot')
ANNOTATIONS = {'hitDieCount', 'hitDieFaces', 'taskPermissions'}
BARBS = 'Silvery Barbs'


class Gap(ValueError):
    """A producer observation, not an acquisition rule, failed to bind."""


def require(condition, reason):
    if not condition:
        raise Gap(reason)


def changed(a, b):
    # Source tables sometimes use numeric keys (6 and 14). The previous
    # snapshot has passed through JSON where those are "6" and "14". Compare
    # the same wire representation on both sides, preserving bool vs int and
    # array order. Raw fingerprints still refer to the producer's own bytes.
    def same(x,y):
        left,right=_freeze(x),_freeze(y)
        if left==right:
            return True
        return _freeze(json.loads(left))==_freeze(json.loads(right))
    return sorted(k for k in a.keys() | b.keys()
                  if k not in a or k not in b or not same(a[k],b[k]))


def columns(value):
    require(isinstance(value, (tuple, list)) and len(value) == 7, 'not seven sheet columns')
    out = {}
    for key, seq in zip(COLUMNS, value):
        require(isinstance(seq, (tuple, list, set, frozenset)) and
                all(isinstance(n, str) and n for n in seq) and len(seq) == len(set(seq)),
                'invalid or duplicated sheet position: ' + key)
        out[key] = sorted(seq)
    return out


def typed_fields(sheet, env, raw):
    """spellmetadata can be cached, and computes on another card. Check its values."""
    chosen = env['chosen']  # keep order when checking the producer's subtraction
    fixed = set().union(*(sheet[k] for k in ('always', 'free', 'cantrips', 'onceSlot')))
    pub = raw['publication']
    require(sorted(chosen) == sheet['chosen'] and sorted(env['added']) == sorted(fixed)
            and sorted(env['free']) == sheet['free'] and sorted(env['once']) == sheet['onceSlot']
            and sorted(env['book']) == sheet['book'], 'spellmetadata positions disagree with actual card')
    require(raw['releasable'] == [n for n in chosen if n not in fixed]
            and raw['prepCapacity'] == len(chosen)
            and pub['innateKnown'] == sorted(set(chosen) | fixed)
            and pub['cantrip'] == sheet['cantrips'] and pub['conditionalSlot'] == sheet['onceSlot']
            and set(pub['innateKnown']) <= set(raw['known']) and set(sheet['free']) <= set(raw['free']),
            'raw occupations or grants disagree with consumed positions')
    if raw['cls'] == 'Wizard':
        require(set(sheet['book']) <= set(raw['longBook']) and set(chosen) <= set(sheet['book']),
                'Wizard choices or acquisitions absent from actual book positions')


def residual(before, after):
    if not changed(before, after):
        return
    keys = set(changed(before, after))
    require('publication' in keys and keys <= {'publication', 'skills', 'trained', 'ac', 'speed'}
            and changed(before['publication'], after['publication']) == ['residual']
            and after['publication']['residual'] is True,
            'fix_raw changed acquisition or unreviewed fields')


def annotation(before, after):
    require(not ANNOTATIONS.intersection(before) and set(changed(before, after)) == ANNOTATIONS,
            'annotation not solely three new fields')


def normalize(before, after, sheet, mode, prints):
    """Certify the actual swap, not an inverse reconstruction from barbsSource."""
    if not changed(before, after):
        return sheet, None
    rec = after.get('barbsPayment', {})
    payer = rec.get('payer')
    require(mode == 'on' and rec == {'policy': 'inherited', 'payer': payer}
            and payer and payer != BARBS and 'barbsPayment' not in before and 'barbsSource' not in before,
            'not a fresh inherited one-for-one payment')
    fixed = set().union(*(sheet[k] for k in ('always', 'free', 'onceSlot', 'cantrips')))
    require(payer in sheet['chosen'] and BARBS not in sheet['chosen'] and not {payer, BARBS} & fixed
            and payer in before['known'] and BARBS in before['known']
            and payer in before['releasable'] and BARBS not in before['releasable']
            and not any({payer, BARBS}.intersection(before.get(k, ()))
                        for k in ('free', 'ritual', 'mastery', 'arcanum')),
            'payer not an exclusive occupied position or conflicting route')
    expected = {**before, 'publication': dict(before['publication'])}
    saved = {}

    def replace(row, key, new):
        old = row[key]
        result = list(dict.fromkeys(new if n == payer else n for n in old if n != payer or new))
        if result != old:
            saved[key] = old
            row[key] = result

    replace(expected, 'known', BARBS)
    replace(expected, 'releasable', BARBS)
    replace(expected['publication'], 'innateKnown', BARBS)
    out = dict(sheet)
    out['chosen'] = sorted(BARBS if n == payer else n for n in sheet['chosen'])
    wizard = before['cls'] == 'Wizard'
    if wizard:
        require(payer in sheet['book'] and BARBS not in sheet['book'] and payer in before['longBook'],
                'payer does not buy a distinct permanent book acquisition')
        for key in ('shortBook', 'longBook', 'flex'):
            replace(expected, key, '')
        out['book'] = sorted(BARBS if n == payer else n for n in sheet['book'])
    else:
        require(before['cls'] in ('Bard', 'Sorcerer') and not sheet['book'], 'not a reviewed learned position')
    expected.update(barbsPayment=rec, barbsSource=saved)
    require(not changed(expected, after), 'normalizer edit or original-field receipt mismatch')
    if wizard:
        represented = set(after['longBook']) | set(after['releasable'])
        require(set(out['book']) <= represented and payer not in represented, 'final book not reconciled')
    spell_refs = prints(payer, BARBS)
    return out, dict(removed=payer, acquired=BARBS, cost='preparation-and-book' if wizard else 'learned-position',
                     spellRefs=spell_refs, barbsPayment=rec, barbsSource=saved)


@dataclass
class Trail:
    body: object = None
    snapshot: str = ''
    stage: str = ''
    reason: str = ''
    sheet: dict | None = None
    original_card: object = None
    path: dict = field(default_factory=lambda: {'steps': []})

    def check(self, body, stages):
        require(self.stage in stages and body is self.body and _freeze(body) == self.snapshot,
                'missing exact input or changed parent for ' + '/'.join(stages))

    def record(self, stage, ref, body):
        snapshot = _freeze(body)
        digest = sha(snapshot.encode())
        step = dict(stage=stage, producer=ref, after=digest)
        if self.snapshot:
            step.update(before=self.path['steps'][-1]['after'], changed=changed(json.loads(self.snapshot), body),
                        copied=body is not self.body)
        self.path['steps'].append(step)
        self.body, self.snapshot, self.stage = body, snapshot, stage


class Witnesses(CardWitnesses):
    """Observer for a single isolated producer. No search, re-run, or monkeypatch."""

    def __init__(self, identity, modules):
        super().__init__(identity, modules)
        self.subject = modules[0].get(identity)
        self.modules = modules
        self.core = modules[1].CORE
        self.pack_book, self.pack_module = modules[7:9]
        self.db = modules[2].db
        self.sources = AccessSources()
        self.sheet_code = modules[1].PublishedCard.sheet_data.fget.__code__
        self.typed_code = modules[2].raw_profile.__code__
        self.generated = next(c for c in self.options_code.co_consts
                              if isinstance(c, CodeType) and c.co_name == 'generated')
        self.steps = {f.__code__: name for f, name in zip(modules[4:7], ('annotate', 'normalize', 'fix'))}
        codes = {**self.steps, self.typed_code: 'raw', self.sheet_code: 'sheet', self.pack_code: 'pack',
                 self.options_code: 'options'}
        self.refs = {name: pathref(code.co_filename, code.co_qualname) for code, name in codes.items()}
        self.runs = {}
        self.typed = {}
        self.sealed = defaultdict(list)
        self.pending = {}
        self.watch = {id(code) for code in codes}

    def produce(self, function, *args, **kwargs):
        self.sealed.clear()
        self.raw.clear()
        self.final.clear()
        try:
            return super().produce(function, *args, **kwargs)
        except BaseException:
            self.sealed.clear()
            raise
        finally:
            self.runs.clear()
            self.typed.clear()
            self.pending.clear()

    def _raw(self, frame, row, owner, trail):
        env = frame.f_locals
        c = env['c']
        observed = self.typed.pop(frame, None)
        from casting_book import branches,base_subject
        requested=self.subject
        source=requested
        if requested and c.key!=self.identity:
            # The original selector intentionally substitutes the reviewed
            # base programme for these early levels. Never attach any of the
            # later subclass powers to the recovered base receipt.
            require(c.lv in (1,2) and not requested.base and requested.cls not in self.core
                    and not requested.branch and requested.book!=self.pack_book and requested.cls!='Psion',
                    'not an admitted early base selection')
            source=base_subject(requested.cls)
            require(source.base and source is owner['s'] and source.key==c.key
                    and c.cls==requested.cls,'wrong early base')
            trail.path['preSubclass']=dict(requested=self.identity, selected=source.key)
        require(source is not None and source is c.source and not source.mapped and c.key != MAVERICK
                and c.key == source.key == owner['key'] and c.cls == source.cls == row['cls']
                and c.lv == owner['level'] == row['level'] and c.related == owner['related']
                and c.window == owner['wname'] and c.stock == owner['gear'] and c is frame.f_back.f_locals['card'],
                'card, scope or generator identity mismatch')
        choices = branches(source)
        require(type(c.branch) is int and 0 <= c.branch < len(choices)
                and choices.count(choices[c.branch]) == 1, 'ambiguous source branch')
        pub = row['publication']
        require((pub['source'], pub['form'], pub['patron'], pub['loadout'], row['mode']) ==
                (source.source, source.name, source.branch, c.mode, c.mode)
                and bool(c.feat_at) == row['evocation'] and getattr(c, 'paid', '') == row.get('paidFeat', ''),
                'publication identity, variant or paid choice mismatch')
        history = dict(identity=c.key, level=c.lv, mode=c.mode, branch=choices[c.branch], branchIndex=c.branch,
                       related=c.related, invest=c.invest, variant=c.variant, career=c.sheet, featAt=c.feat_at,
                       paidFeat=row.get('paidFeat'), shelf=owner['variant'], stock=owner['stock'], window=owner['window'])
        trail.path.update(history=history, sheetProducer=self.refs['sheet'])
        require(observed, 'no consistent sheet_data return on the raw_profile card')
        sheet = json.loads(observed)
        try:
            typed_fields(sheet, env, row)
        except Gap as exc:
            from . import book_exceptions
            if (self.identity in book_exceptions.PRINTS and
                    str(exc)=='Wizard choices or acquisitions absent from actual book positions'):
                # Record the actual discrepancy, but keep the selection
                # unbound. A review receipt is not a spellbook acquisition.
                trail.path['bookDiagnostic']=book_exceptions.verify(
                    self.identity,c.lv,sheet,row,set(sheet['chosen'])-set(sheet['book']),self.modules)
            raise
        trail.path['original'] = sheet
        trail.original_card=c
        trail.sheet = {**sheet, **{k:history[k] for k in ('branch', 'mode', 'related', 'invest')},
                       'producer': self.refs['raw']}

    def _pack_metadata(self, trail, arg, card):
        # cold_cards.options attaches a checked equipment/presence record
        # between raw_profile and fix_raw. Account for the exact two fields.
        require(trail.stage=='raw' and trail.body is arg and card is trail.original_card
                and type(card) is self.pack_module.PackCard and card.key==self.identity
                and card.source.book==self.pack_book and card.cls=='Warlord',
                'foreign intermediate metadata')
        expected=json.loads(trail.snapshot)
        require('warlordPack' not in expected['publication'],'duplicate pack receipt')
        expected['publication'].update(warlordPack=card.pack_data,weapon=self.pack_module.weapons(card))
        require(not changed(expected,arg),'unverified adjustment to a pack card')
        ref=pathref(self.pack_module.__file__,'PackCard.pack_data + weapons')
        trail.record('pack-metadata',ref,arg)

    def _prints(self, payer, acquired, related):
        records = self.db(self.identity, related)
        refs = {}
        for n in (payer, acquired):
            r = records.get(n)
            hit = self.sources.spell(r) if r and r['name'] == n else None
            require(hit and not changed(hit[0], r) and (n != BARBS or (r['source'], r['level']) == ('SCC', 1)),
                    'no matching public printing for ' + n)
            refs[n] = hit[1]
        return refs

    def observe(self, frame, event, result):
        code = frame.f_code
        if id(code) not in self.watch:
            # Preserve the separate legacy base-Card receipts, not the old
            # SheetWitnesses raw_profile value scan or a second sheet lookup.
            if code is self.profile_code or code is self.access_code or code.co_name == 'payable':
                super().observe(frame, event, result)
            return
        if event not in ('call', 'return'):
            return
        parent = frame.f_back
        if code is self.sheet_code:
            if (event == 'return' and parent.f_code is self.typed_code and
                    parent.f_locals['c'] is frame.f_locals['self']):
                try:
                    current = _freeze(columns(result))
                except Gap:
                    current = None
                self.typed[parent] = current if self.typed.get(parent, current) == current else None
            return
        if code is self.options_code:
            if event == 'call' and frame.f_locals['key'] == self.identity:
                self.runs[frame] = [Trail(), defaultdict(list)]
            elif event == 'return' and frame in self.runs:
                _, packed = self.runs.pop(frame)
                if isinstance(result, list):
                    for key in {_freeze(p) for _, opts in result for p in opts}:
                        self.sealed[key].extend(packed.get(key) or [_freeze({'reason':'no pack observation'})])
            return
        through_generator = parent.f_code is self.generated
        caller = parent.f_back if through_generator else parent
        run = self.runs.get(caller)
        if not run:
            if event == 'return' and code is self.typed_code:
                self.typed.pop(frame, None)
            return
        owner = caller.f_locals
        trail = run[0]
        if code is self.typed_code and through_generator and event == 'return':
            run[0] = trail = Trail()
            try:
                self._raw(frame, result, owner, trail)
            except (Gap, KeyError, TypeError) as exc:
                trail.reason = 'raw_profile: ' + str(exc)
            if isinstance(result, dict):
                trail.record('raw', self.refs['raw'], result)
        elif code in self.steps:
            name = self.steps[code]
            try:
                if event == 'call':
                    require(through_generator == (name == 'fix'), 'wrong caller')
                    arg = frame.f_locals['p' if name == 'fix' else 'raw']
                    if name=='fix' and owner.get('ispack') and not trail.reason:
                        self._pack_metadata(trail,arg,parent.f_locals['card'])
                    prior = {'fix': ('raw','pack-metadata'), 'annotate': ('raw', 'fix'), 'normalize': ('annotate',)}[name]
                    trail.check(arg, prior)
                    if name == 'annotate':
                        require(owner['raw'] is arg and frame.f_locals['win'] == owner['window'], 'wrong window or option')
                    self.pending[frame] = trail
                elif self.pending.pop(frame, None) is trail:
                    trail.check(trail.body, (trail.stage,))  # detect in-place mutation of the input
                    before = json.loads(trail.snapshot)
                    if name == 'fix':
                        if self.identity==dread_lineage.IDENTITY and before.get('level',0)>=3 and not trail.reason:
                            try:
                                trail.sheet,trail.path['residual']=dread_lineage.reconcile(
                                    trail.path['history'],before,result,trail.sheet)
                            except ValueError as exc:
                                raise Gap(str(exc)) from exc
                        else:
                            residual(before, result)
                    elif name == 'annotate':
                        annotation(before, result)
                    elif not trail.reason:
                        mode = frame.f_locals['mode']
                        require(mode == owner['mode'], 'wrong normalization mode')
                        trail.sheet, receipt = normalize(before, result, trail.sheet, mode,
                            lambda a,b: self._prints(a,b,trail.sheet['related']))
                        if receipt:
                            trail.path['replacement'] = receipt
                    trail.record(name, self.refs[name], result)
            except (Gap, KeyError, TypeError) as exc:
                trail.reason = trail.reason or (name + ': ' + str(exc))
        elif code is self.pack_code and not through_generator:
            if event == 'call':
                super().observe(frame, event, result)
                return
            try:
                trail.check(owner['rr'], ('normalize',))
                require(frame.f_locals['value'] is owner['rr'] and result == trail.snapshot, 'different pack argument')
            except Gap as exc:
                trail.reason = trail.reason or str(exc)
            if isinstance(result, str):
                trail.path.update(packProducer=self.refs['pack'], packedSha256=sha(result.encode()))
                run[1][result].append(_freeze(dict(path=trail.path, reason=trail.reason, sheet=trail.sheet)))
            run[0] = Trail()

    def audit(self, profile):
        key = _freeze(profile)
        rows = [json.loads(s) for s in self.sealed.get(key, ())]
        paths = [r.get('path', {}) for r in rows]
        histories = [p.get('history', {}) for p in paths]
        variations = {}
        for k in sorted(set().union(*(h.keys() for h in histories))):
            values = sorted({_freeze(h.get(k)) for h in histories})
            if len(values) > 1:
                variations[k] = [json.loads(v) for v in values]
        report = dict(status='gap', reason='no such sealed option', shared=None, paths=paths,
                      variations=variations, profileSha256=profile_stamp(profile),
                      packedSha256=sha(key.encode()))
        if not rows:
            return report
        reasons = sorted({r['reason'] for r in rows if r['reason']})
        if reasons:
            return {**report, 'reason': '; '.join(reasons)}
        sheets = [dict(r['sheet']) for r in rows]
        if 'invest' in variations:
            for s in sheets:
                s.update(invest=None, investAlternatives=variations['invest'])
        if (variations.keys() - {'invest', 'variant', 'featAt'} or
                len({_freeze(s) for s in sheets}) != 1 or
                len({_freeze([p['original'], p.get('replacement'), p['steps'][0]['after']]) for p in paths}) != 1):
            return {**report, 'reason':'incompatible source paths or occupations'}
        return {**report, 'status':'bound', 'reason':'all contributing paths reconcile', 'shared':sheets[0]}

    def find(self, profile):
        return self.audit(profile)['shared']
