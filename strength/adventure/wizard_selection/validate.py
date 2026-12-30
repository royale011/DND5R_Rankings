"""Joint Wizard book/preparation audit for XPHB levels 1..17.

All events are asserted records. Passing never grants Actor/IO permissions,
proves an information exchange/rest/copy happened, or yields a score.
"""
from copy import deepcopy
from datetime import date, datetime
from functools import wraps
import json
from hashlib import sha256
from pathlib import Path

from strength.adventure.source_inventory import SourceReader, pointer
from strength.resources.schema import digest

HERE = Path(__file__).resolve().parent
SCHOOLS = {'Abjurer': 'A', 'Diviner': 'D', 'Evoker': 'V', 'Illusionist': 'I'}
SAVANT_KEYS = {'Abjurer':'abjuration-savant','Diviner':'divination-savant',
               'Evoker':'evocation-savant','Illusionist':'illusion-savant'}

class Invalid(ValueError):
    pass

class Gap(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise Invalid(message)

def reference(value):
    return isinstance(value,str) and bool(value.strip())

def atomic(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        before = deepcopy(self.state)
        try:
            return method(self, *args, **kwargs)
        except (Invalid, Gap, KeyError, TypeError, ValueError):
            self.state = before
            raise
    return call

class Rules:
    def __init__(self, root, directory=HERE):
        self.reader = SourceReader(Path(root).resolve())
        self.pins = json.loads((Path(directory)/'source-pins.json').read_text())
        self.raw = {}
        for key, pin in self.pins['objects'].items():
            h, doc = self.reader.read_file(pin['path'])
            require(h == self.pins['files'][pin['path']], 'source file changed: '+key)
            obj = pointer(doc, pin['pointer'])
            require(digest(obj) == pin['sha256'], 'source object changed: '+key)
            self.raw[key] = obj
        self.cls = self.raw['wizard']
        self.capacity = self.cls['preparedSpellsProgression']
        self.slots = self.cls['classTableGroups'][1]['rowsSpellProgression']
        self.maximum = [max(i+1 for i,n in enumerate(row) if n) for row in self.slots]
        self.spells = {s['name'].casefold()+'|'+s['source'].casefold(): s for s in self.raw['spells']['spell']}
        self.memberships = self.raw['memberships']
        self.published = self.raw['publication']['published']
        self.early_access = json.loads((Path(directory)/'early-access.json').read_text())
        require(self.early_access['general_release']==self.published, 'early-access catalog disagrees with the pinned general release')
        for source in self.early_access['sources'].values():
            require(sha256(source['quote'].encode()).hexdigest()==source['quote_sha256'], 'early-access excerpt changed')

    def book_access(self, policy, selected_on=None, selected_at=None, *, allow_sample_time=True):
        """Declared sample permission, separate from publication and table books."""
        require('XPHB' in policy['allowed_books'], 'XPHB is not admitted by this table')
        day=date.fromisoformat(selected_on or policy['sample_date'])
        if day>=date.fromisoformat(self.published):
            return {'basis':'general-release','date':self.published,'table_permission':'explicit allowed_books'}
        early=policy.get('early_access')
        if early is not None and not isinstance(early,dict):
            raise Invalid('early_access must map publications to explicit records')
        records=(early or {}).get('XPHB')
        if records is None:
            raise Gap('sample predates general release; actual early-access permission is unknown')
        records=records if isinstance(records,list) else [records]
        unknown=[];contradictions=[]
        for record in records:
            try:
                if not isinstance(record,dict) or record.get('route') not in self.early_access['routes']:
                    raise Gap('early-access route is not reviewed')
                route=self.early_access['routes'][record['route']]
                if any(not reference(record.get(k)) for k in route['required_refs']):
                    raise Gap('early-access entitlement is missing; an event ticket/subscription alone is not a book')
                if not record.get('accessible_on'):
                    raise Gap('date of actual early access is missing')
                accessible=date.fromisoformat(record['accessible_on']);opening=date.fromisoformat(route['not_before'])
                require(opening<=accessible<=day, 'declared early-access route was not available by this choice')
                if record.get('accessible_through') and day>date.fromisoformat(record['accessible_through']):
                    raise Gap('this record does not establish continued early access on the choice date')
                instant=selected_at or (policy.get('sample_at') if allow_sample_time and day==date.fromisoformat(policy['sample_date']) else None)
                if route.get('opening_at'):
                    opening_at=datetime.fromisoformat(route['opening_at'])
                    def aware(value):
                        dt=datetime.fromisoformat(value)
                        if dt.tzinfo is None:
                            raise Gap('early-access instant has no UTC offset; opening order is unknown')
                        return dt
                    accessed_at=aware(record['accessible_at']) if record.get('accessible_at') else None
                    sample_at=aware(instant) if instant else None
                    if accessed_at is not None:
                        require(accessed_at.date()==accessible and accessed_at>=opening_at, 'access instant contradicts the declared Gen Con date/opening')
                    if sample_at is not None:
                        require(sample_at.date()==day and sample_at>=opening_at, 'selection precedes the known opening or has a different date')
                    if day==opening and (accessed_at is None or sample_at is None):
                        raise Gap('first Gen Con sale date needs actual access/selection instants; opening is 15:00 EDT')
                    if accessed_at is not None and sample_at is not None:
                        require(accessed_at<=sample_at, 'selection predates actual early access')
                return {'basis':'declared-known-early-access','route':record['route'],'accessible_on':record['accessible_on'],
                        'evidence_source':route['source'],'access_ref':record['access_ref'],
                        'live_entitlement_verified':False,'table_permission':'explicit allowed_books'}
            except Gap as error:unknown.append(str(error))
            except (Invalid,ValueError,TypeError) as error:contradictions.append(str(error))
        if unknown or not records:
            raise Gap('; '.join(unknown) or 'early-access evidence is empty')
        raise Invalid('; '.join(contradictions))

    def spell(self, uid, policy):
        require(isinstance(uid, str) and uid.count('|') == 1, 'expected Name|Source')
        source = uid.rsplit('|', 1)[1].upper()
        require(source in policy['allowed_books'], 'printing is not admitted by this declared shelf')
        if source != 'XPHB':
            raise Gap('this slice has not reviewed that printing/list membership')
        self.book_access(policy)
        s = self.spells.get(uid.casefold())
        if s is None:
            raise Gap('unknown spell printing: '+uid)
        return s

    def uid(self, uid, policy):
        s = self.spell(uid, policy)
        return s['name']+'|'+s['source']

    def wizard(self, uid, policy, level):
        s = self.spell(uid, policy)
        require(1 <= s['level'] <= self.maximum[level-1], 'spell exceeds this Wizard class level or is a cantrip')
        members = self.memberships.get(s['source'], {}).get(s['name'], {}).get('class', [])
        require(any(x['name']=='Wizard' and x['source']=='XPHB' for x in members), 'not an XPHB Wizard spell')
        return s

class Selection:
    """One new-history declaration; it cannot rewrite an existing Actor."""
    execution_bound = False

    def __init__(self, rules, *, policy, subclass, savant_level3, actor='wizard', money_gp=None):
        require(isinstance(policy, dict) and isinstance(policy.get('allowed_books'), list), 'explicit allowed books required')
        require('XPHB' in policy['allowed_books'] and 'sample_date' in policy, 'XPHB authorization and sample date required')
        require(policy.get('history_mode') in ['initial-reconstruction', 'asserted-campaign-history'], 'history mode must distinguish reconstruction from actual records')
        require(reference(actor), 'actor identity must be a nonempty string')
        if not isinstance(subclass, str) or subclass not in SCHOOLS:
            raise Gap('subclass source is not bound in this four-school XPHB slice; no rules illegality or zero value is inferred')
        if savant_level3 not in ['initial-two', 'initial-two-plus-new-slot']:
            raise Gap('declare the unresolved level-3 Savant event-order interpretation')
        require(money_gp is None or type(money_gp) is int and money_gp>=0, 'declared money must be a nonnegative integer or unknown')
        self.rules, self.policy, self.subclass, self.savant_level3, self.actor = rules, deepcopy(policy), subclass, savant_level3, actor
        self.state = dict(level=0, now=0, seen=[], events=[], book={}, ordinary_paid=[], savant_paid=[], always={},
                          prepared=None, information=[], texts={}, money_gp=money_gp, history=[], last_lr=None,
                          occupied=[])

    def _event(self, e):
        require(isinstance(e.get('id'), str) and e['id'] and e['id'] not in self.state['seen'], 'missing/replayed event')
        require(type(e.get('at')) is int and e['at']>=self.state['now'], 'chronology cannot be rewritten')
        self.state['seen'].append(e['id']); self.state['now']=e['at']
        self.state['events'].append(deepcopy(e))

    def _uids(self, values):
        require(isinstance(values, list), 'spell choices must be an array')
        result = [self.rules.uid(v, self.policy) for v in values]
        require(len(set(result))==len(result), 'same canonical spell occupies repeated positions')
        return result

    def _add(self, uid, basis, event):
        rule=SAVANT_KEYS[self.subclass] if basis.startswith('savant') else 'spellcasting'
        self.state['book'].setdefault(uid, []).append({'basis':basis, 'event_id':event, 'wizard_level':self.state['level'],
                                                      'rule_ref':deepcopy(self.rules.pins['objects'][rule])})

    def _book_spell(self, uid, level):
        if self.subclass=='Illusionist' and level>=6 and uid=='Summon Beast|XPHB':
            raise Gap('Phantasmal Creatures always-prepared grant is recorded; additional-source admission into a book needs its own binding, not a RAW exclusion')
        return self.rules.wizard(uid,self.policy,level)

    def _interval(self, e, kind):
        start=e.get('start');end=e['at']
        require(type(start) is int and 0<=start<end, 'invalid dedicated interval')
        overlaps=[r for r in self.state['occupied'] if start<r['end'] and end>r['start']]
        if kind=='copy' and any(r['kind']=='copy' for r in overlaps):
            raise Invalid('two dedicated copying intervals overlap')
        if overlaps and any((kind=='copy') != (r['kind']=='copy') for r in overlaps):
            raise Gap('copy/rest compatibility is not bound; light activity must be adjudicated separately, not assumed illegal or granted')
        require(not overlaps, 'dedicated rest intervals overlap')
        self.state['occupied'].append({'kind':kind,'start':start,'end':end,'event_id':e['id']})

    def _level_at(self, at):
        return max([0]+[r['wizard_level'] for r in self.state['history'] if r['at']<=at])

    def _ordinary(self, values):
        chosen = self._uids(values)
        require(len(chosen)==self.rules.capacity[self.state['level']-1], 'ordinary preparation count differs from the source table')
        require(set(chosen)<=self.state['book'].keys(), 'preparation cannot acquire an absent book spell')
        require(not set(chosen)&self.state['always'].keys(), 'independent always-prepared grants do not occupy ordinary positions')
        return chosen

    @atomic
    def observe(self, e):
        self._event(e)
        require(reference(e.get('source_ref')) and isinstance(e.get('tags'), list)
                and all(isinstance(t,str) for t in e['tags']), 'actual asserted information source and content required')
        require(e.get('kind') in ['observed', 'reported-claim'], 'reported claims are not certified world truth')
        if e.get('recipient')==self.actor:
            self.state['information'].append(deepcopy(e))

    @atomic
    def level(self, e):
        previous = self.state['level']; self._event(e)
        lv = e.get('wizard_level')
        if type(lv) is not int or not 1<=lv<=17:
            raise Gap('only Wizard 1..17; Mastery/Signature and other careers need separate source binding')
        require(lv==previous+1, 'each actual Wizard level must be retained, without replay or skipping')
        if self.policy['history_mode']=='asserted-campaign-history' and not e.get('selected_on'):
            raise Gap('historical choices need their own date, not today retroactively')
        selected_on = e.get('selected_on', self.policy['sample_date'])
        date.fromisoformat(selected_on)
        require(selected_on <= self.policy['sample_date'], 'choice is after the sample')
        if e.get('selected_at'):
            selected_at=datetime.fromisoformat(e['selected_at'])
            if selected_at.tzinfo is None:
                raise Gap('historical selection instant has no UTC offset')
            require(selected_at.date().isoformat()==selected_on, 'choice date/instant contradict each other')
            if self.policy.get('sample_at'):
                sample_at=datetime.fromisoformat(self.policy['sample_at'])
                if sample_at.tzinfo is None:
                    raise Gap('sample instant has no UTC offset')
                require(sample_at.date().isoformat()==self.policy['sample_date'] and selected_at<=sample_at,
                        'historical choice is after the actual sample instant')
        access=self.rules.book_access(self.policy,selected_on,e.get('selected_at'),
            allow_sample_time=self.policy['history_mode']=='initial-reconstruction')
        if self.state['history']:
            require(selected_on>=self.state['history'][-1]['selected_on'], 'historical choice dates run backwards')
        ordinary = self._uids(e.get('ordinary', []))
        require(len(ordinary)==(6 if lv==1 else 2), 'ordinary book acquisition is exactly six then two, not preparation capacity')
        require(not e.get('replace'), 'level-up/LR cannot replace existing book entries')
        require(not set(ordinary)&self.state['book'].keys(), 'ordinary free acquisition must add new entries, not refund earlier picks')
        for u in ordinary:
            self._book_spell(u, lv)
        savant = self._uids(e.get('savant', []))
        cap = (2+int(self.savant_level3=='initial-two-plus-new-slot')) if lv==3 else int(lv>3 and self.rules.maximum[lv-1]>self.rules.maximum[lv-2])
        if 'decline_optional_savant' in e:
            require(type(e['decline_optional_savant']) is bool, 'declining an optional grant must be explicit')
        if e.get('decline_optional_savant'):
            require(lv>3 and cap==1 or lv==3 and self.savant_level3=='initial-two-plus-new-slot',
                    'only an optional new-slot-level grant can be declined, not the initial two')
            cap-=1
        require(len(savant)==cap, 'Savant has its own count/event; it is not part of the ordinary two')
        for u in savant:
            s=self.rules.spell(u, self.policy)
            if s['level']==0:
                raise Gap('Savant cantrip/book wording does not establish a prepared/known cantrip grant here')
            self.rules.wizard(u, self.policy, lv)
            require(s['school']==SCHOOLS[self.subclass] and (lv!=3 or s['level']<=2), 'Savant school/rank restriction violated')
        self.state['level']=lv
        for u in ordinary:
            self._add(u, 'ordinary-free-book', e['id']); self.state['ordinary_paid'].append(u)
        for i,u in enumerate(savant):
            # A separate redundant grant never refunds an earlier ordinary pick.
            basis='savant-initial' if lv==3 and i<2 else 'savant-new-slot-level'
            self._add(u, basis, e['id']); self.state['savant_paid'].append(u)
        if self.subclass=='Abjurer' and lv>=10:
            self.state['always'].update({u:{'feature':'Spell Breaker','source_ref':deepcopy(self.rules.pins['objects']['spell-breaker']),
                                           'occupies_ordinary':False} for u in ['Counterspell|XPHB','Dispel Magic|XPHB']})
        if self.subclass=='Illusionist' and lv>=6:
            self.state['always'].update({u:{'feature':'Phantasmal Creatures','source_ref':deepcopy(self.rules.pins['objects']['phantasmal-creatures']),
                                           'occupies_ordinary':False} for u in ['Summon Beast|XPHB','Summon Fey|XPHB']})
        if self.state['prepared'] is not None:
            kept=[u for u in self.state['prepared'] if u not in self.state['always']]
            additions=self._uids(e.get('prepare_add', []))
            require(not set(kept)&set(additions), 'duplicate additional preparation')
            self.state['prepared']=self._ordinary(kept+additions)
        self.state['history'].append({'id':e['id'],'at':e['at'],'wizard_level':lv,'selected_on':selected_on,
                                      'ordinary':ordinary,'savant':savant,'savant_level3':self.savant_level3,
                                      'decline_optional_savant':e.get('decline_optional_savant',False),
                                      'book_access':access})

    @atomic
    def prepare_initial(self, e):
        self._event(e)
        require(self.state['level']>0 and self.state['prepared'] is None, 'only one initial preparation snapshot; later changes need windows')
        self.state['prepared']=self._ordinary(e['ordinary'])

    @atomic
    def acquire_text(self, e):
        self._event(e)
        require(reference(e.get('text_id')) and e['text_id'] not in self.state['texts'], 'physical text ID missing or reused')
        require(e.get('kind') in ['scroll','foreign-book'] and reference(e.get('source_ref'))
                and reference(e.get('accessible_ref')), 'actual asserted source/access record required')
        if e.get('available_at') is None:
            raise Gap('stage availability must be explicit, not future module knowledge')
        require(type(e['available_at']) is int and e['available_at']<=e['at'], 'future loot is not current access')
        require(isinstance(e.get('spells'),list) and e['spells'], 'text content is missing')
        if e['kind']=='scroll' and len(e['spells'])!=1:
            raise Gap('special single-scroll sources containing multiple spells need their printed binding; do not split the object or declare RAW illegality')
        spells=self._uids(e['spells'])
        self.state['texts'][e['text_id']]={**deepcopy(e),'spells':spells,'active':True}

    @atomic
    def copy(self, e):
        self._event(e)
        require(self.state['level']>=1, 'no Wizard spellcasting acquisition yet')
        text=self.state['texts'].get(e.get('text_id'))
        require(text is not None and text['active'], 'no acquired accessible text or scroll already destroyed')
        uid=self.rules.uid(e['spell'], self.policy)
        require(uid in text['spells'], 'that spell is not in this text')
        self._interval(e,'copy')
        require(text['at']<=e['start'], 'copying cannot begin before actual text access')
        level_at_start=self._level_at(e['start'])
        require(level_at_start>=1, 'copying cannot begin before Wizard spellcasting was acquired')
        s=self._book_spell(uid,level_at_start); rank=s['level']
        require(uid not in self.state['book'], 'this operation is new acquisition, not the cheaper own-book backup route')
        if text['kind']=='foreign-book' and not reference(e.get('readability_ref')):
            raise Gap('Identify/readability scope and lifetime need an explicit source/interpretation record')
        if not reference(e.get('completion_ref')):
            raise Gap('completed-copy claim missing; this validator cannot produce a native receipt')
        require(e['at']-e['start']>=rank*7200, 'copying time was not paid in this timeline')
        if self.state['money_gp'] is None:
            raise Gap('copying budget is unknown, not zero or unlimited')
        require(e.get('gp')==rank*50 and self.state['money_gp']>=e['gp'], 'new transcription costs 50 GP per rank from the same declared budget')
        success=True
        if text['kind']=='scroll':
            require(type(e.get('arcana_total')) is int, 'scroll copy needs its actual asserted Intelligence(Arcana) result')
            success=e['arcana_total']>=10+rank
            text['active']=False
        self.state['money_gp']-=e['gp']
        if success:
            self._add(uid,'asserted-external-copy',e['id'])
        self.state['events'][-1]['declared_result']={'success':success,'scroll_destroyed':text['kind']=='scroll',
                                                    'execution_bound':False,'native_receipt':None}
        self.state['events'][-1]['rule_refs']=[deepcopy(self.rules.pins['objects']['spellcasting'])]
        if text['kind']=='scroll':
            self.state['events'][-1]['rule_refs'].append(deepcopy(self.rules.pins['objects']['scroll'+str(rank)]))
        return {'success':success,'execution_bound':False,'native_copy_receipt':None}

    @atomic
    def rest(self, e):
        self._event(e)
        require(self.state['prepared'] is not None, 'initial preparation not recorded')
        if not reference(e.get('qualified_rest_ref')) or not reference(e.get('book_access_ref')):
            raise Gap('qualified rest and readable book access are assertions from outside this validator')
        if e.get('rest_method')!='ordinary-physical':
            raise Gap('other magical/rest-benefit mechanisms need their own binding; not a RAW ban')
        self._interval(e,e['kind'])
        if e['kind']=='long-rest':
            require(e['at']-e['start']>=28800, 'ordinary LR window requires eight physical hours in this slice')
            if self.state['last_lr'] is not None:
                require(e['start']>=self.state['last_lr']+57600, 'wait sixteen hours after the prior LR')
            self.state['prepared']=self._ordinary(e['ordinary']);self.state['last_lr']=e['at']
            refs=['spellcasting','long-rest']
        elif e['kind']=='short-rest':
            require(self.state['level']>=5 and e['at']-e['start']>=3600, 'Memorize Spell requires Wizard5 and a qualified one-hour SR')
            require(len(e.get('changes',[]))==1, 'Memorize Spell replaces only one ordinary preparation')
            old=self.rules.uid(e['changes'][0]['old'],self.policy);new=self.rules.uid(e['changes'][0]['new'],self.policy)
            require(old in self.state['prepared'] and new not in self.state['prepared'], 'wrong outgoing/duplicate preparation')
            self.state['prepared']=self._ordinary([new if x==old else x for x in self.state['prepared']])
            refs=['memorize','short-rest']
        else:
            raise Gap('other preparation windows are not bound')
        self.state['events'][-1]['rule_refs']=[deepcopy(self.rules.pins['objects'][r]) for r in refs]

    def recommend(self, next_level, candidates, *, information_preferences=None, defer_always_prepared=False):
        """Pure conditional priority, not a prevalence estimate or outcome score."""
        require(type(next_level) is int and next_level==self.state['level']+1 and 1<=next_level<=17, 'recommendation is for one next legal Wizard level')
        require(type(defer_always_prepared) is bool, 'source-overlap preference must be explicit')
        view=self.policy_view()
        tags={tag for e in view['information'] for tag in e['tags']}
        ranked=[]
        for tag, spells in (information_preferences or {}).items():
            if tag in tags:
                ranked.extend(spells)
        ranked.extend(candidates)
        selected=[]
        for raw in ranked:
            uid=self.rules.uid(raw,self.policy)
            if uid in view['book'] or uid in selected:
                continue
            if defer_always_prepared and uid in view['always']:
                continue
            sp=self.rules.spell(uid,self.policy)
            if not 1<=sp['level']<=self.rules.maximum[next_level-1]:
                continue
            self._book_spell(uid,next_level);selected.append(uid)
            if len(selected)==(6 if next_level==1 else 2):
                return selected
        raise Gap('the reviewed conditional candidate support is insufficient, not a zero-valued Wizard')

    def policy_view(self):
        return deepcopy({k:self.state[k] for k in ['level','now','book','always','information']})

    def snapshot(self):
        out=deepcopy(self.state)
        out.update(execution_bound=False, native_receipts=None, formal_score=None, population_probability=None,
                   scope='Wizard leveled-book/preparation choices only; not full character, effects, XP, rests, copying or custody execution',
                   savant_level3=self.savant_level3, subclass=self.subclass, policy=deepcopy(self.policy))
        out['intended_use']='candidate support and development sensitivity comparison, not frequency-weighted ability ranking'
        out['confirmation_environment_status']='not evaluated; confirmation must use environments not used to develop these choices'
        out['ritual_book']=[u for u in out['book'] if self.rules.spell(u,self.policy).get('meta',{}).get('ritual')]
        out['unbound']=['18+ Mastery/Signature','other origins/feats/species/cantrip choices','native information/rest/copy/custody/payment','subclass effects and independent free-use payment']
        return out
