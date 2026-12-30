"""Read-only source/data and declared-history checks. Not runtime cast authority.

Every event/ownership/shelf supplied here is a declaration for an initial-build
audit. Passing does not produce an Actor grant, a rest receipt, a paid spell, or
evidence that an in-world information exchange/copy/rest happened.
"""
from __future__ import annotations
import argparse
from collections import Counter
from copy import deepcopy
from datetime import date
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
MAX_CHARACTER_LEVEL = 20


class Invalid(ValueError):
    """Contradicts the explicitly declared, supported scope."""


class Unknown(ValueError):
    """Missing source/history/interpretation, never a zero score."""


def require(value, message):
    if not value:
        raise Invalid(message)


class Rules:
    def __init__(self, root, directory=HERE):
        self.root = Path(root).resolve()
        self.directory = Path(directory).resolve()
        sys.path.insert(0, str(self.root))
        from strength.adventure.source_inventory import SourceReader
        from strength.resources.schema import digest
        self.reader, self.digest = SourceReader(self.root), digest
        self.catalog = json.loads((self.directory/'catalog.json').read_bytes())
        self.records = json.loads((self.directory/'source-records.json').read_bytes())
        self.models_data = json.loads((self.directory/'validation-models.json').read_bytes())
        self.models = self.models_data['models']
        self.rules = {r['id']:r for r in self.catalog['rules']}
        require(len(self.rules) == len(self.catalog['rules']), 'duplicate rule id')
        self.verify_sources()
        self.spells = {}
        path = '5etools-src/data/spells/spells-xphb.json'
        for i, row in enumerate(self.reader.read_file(path)[1]['spell']):
            self.spells[row['name'].casefold()+'|'+row['source'].casefold()] = {
                **row, '_ref':path+'#/spell/'+str(i), '_sha256':self.digest(row)}
        self.memberships = self.reader.read_file('5etools-src/data/spells/sources.json')[1]

    def verify_sources(self):
        from strength.adventure.source_inventory import pointer
        checked = set()
        for sid, r in self.records.items():
            h, doc = self.reader.read_file(r['path'])
            require(h == r['fileSha256'], 'changed source file: '+r['path'])
            if r.get('format') == 'text-section':
                text = (self.root/r['path']).read_text(encoding='utf-8')
                part = text[text.index(r['start_marker']):text.index(r['end_marker'])]
                require(hashlib.sha256(part.encode()).hexdigest() == r['sectionSha256'], 'changed text section: '+sid)
            else:
                require(doc is not None, 'non-JSON source needs an explicit section witness')
                source_object = pointer(doc,r['pointer'])
                require(self.digest(source_object) == r['objectSha256'], 'changed source object: '+sid)
                # Interpret the verified original instead of storing a second
                # full text in this derived catalog. Existing in-memory objects
                # remain checked before refresh, so mutation cannot be hidden.
                if 'object' in r:
                    require(self.digest(r['object']) == r['objectSha256'], 'changed loaded source object: '+sid)
                r['object'] = deepcopy(source_object)
            checked.add(r['path'])
        for r in self.rules.values():
            require(r.get('status') in ('source-reviewed','reviewed-with-gaps','unknown'), 'unmarked interpretation')
            require('class_' not in r and 'acquisition_equals_preparation' not in r, 'ambiguous old schema field')
            require(r.get('evidence') and all(e in self.records for e in r['evidence']), 'missing evidence: '+r['id'])
            cap = r.get('capacity',{})
            if cap.get('source') and cap.get('field') and 'per_class_level' in cap:
                row = self.records[cap['source']]['object']
                require(row[cap['field']] == cap['per_class_level'], 'capacity changed: '+r['id'])
        for path, expected in self.models_data['source_file_pins'].items():
            require(self.reader.read_file(path)[0] == expected, 'changed validation input: '+path)
        for m in self.models.values():
            record=self.records[m['source_ref']]['object']
            require(record['preparedSpellsProgression']==m['capacity'],'model capacity differs from source table')
            rank=[]
            for g in record.get('classTableGroups',[])+record.get('subclassTableGroups',[]):
                if 'rowsSpellProgression' in g:
                    rank=[max([0]+[i+1 for i,n in enumerate(row) if isinstance(n,int) and n>0]) for row in g['rowsSpellProgression']]
                if 'Slot Level' in g.get('colLabels',[]):rank=[row[g['colLabels'].index('Slot Level')] for row in g['rows']]
            require(rank==m['slot_maxima'],'model slot-rank vector differs from source table')
        method=self.catalog.get('methodology')
        if method:
            require(hashlib.sha256((self.directory/method['snapshot']).read_bytes()).hexdigest()==method['sha256'],
                    'changed method snapshot')
        web=self.directory/'official-rulings.json'
        if web.exists():
            for row in json.loads(web.read_bytes()):
                require(hashlib.sha256(row['quote'].encode()).hexdigest()==row['quote_sha256'],'changed stored official excerpt')
        return {'source_objects':len(self.records),'source_files':len(checked),'rules':len(self.rules),
                'semantic_review':'manual declarations; SHA equality is not proof of interpretation',
                'runtime_authority':False}

    def policy(self, policy, publication):
        if not isinstance(policy,dict) or not isinstance(policy.get('allowed_books'),list) or 'sample_date' not in policy:
            raise Unknown('explicit allowed-book/printing set and sample date required')
        require(publication in policy['allowed_books'], 'book is not explicitly admitted: '+publication)
        published = self.models_data['publication_dates'].get(publication,{}).get('date')
        if not published:
            raise Unknown('publication date not bound for '+publication)
        if date.fromisoformat(policy['sample_date']) < date.fromisoformat(published):
            raise Unknown('sample predates the recorded general release; this shared directory has no independently bound early-access evaluation, not proof of rules illegality')

    def spell(self, uid, policy):
        require(isinstance(uid,str), 'spell UID must be a Name|Source string')
        row = self.spells.get(uid.casefold())
        if not row:
            raise Unknown('spell printing not bound in this validator: '+uid)
        self.policy(policy,row['source'])
        return row

    def canonical_uid(self, uid, policy):
        row = self.spell(uid,policy)
        return row['name']+'|'+row['source']

    def on_list(self, spell, cls, *, class_source=None):
        model = self.models.get(cls)
        if not model or model['pool'] != [cls]:
            raise Unknown('standalone class-list source not bound: '+str(cls))
        source = model['source'] if class_source is None else class_source
        if source != model['source']:
            raise Unknown('class-list printing not bound: '+str(cls)+'|'+str(source))
        return any(r.get('name') == cls and r.get('source') == source
                   for r in self.memberships.get(spell['source'],{}).get(spell['name'],{}).get('class',[]))

    def class_level_limit(self, cls, publication):
        limits = {m['maximum_level'] for name,m in self.models.items()
                  if m.get('class',name)==cls and m['source']==publication}
        if len(limits)!=1:
            raise Unknown('class career bound not supported for '+str(cls)+'|'+str(publication))
        return next(iter(limits))

    def model(self, name, level):
        if name not in self.models:
            raise Unknown('no history model for this source; do not inherit a standard class cadence')
        m = self.models[name]
        require(type(level) is int and 1 <= level <= m['maximum_level'], 'outside actual model/published career')
        return m

    def opportunity(self, name, old, new):
        m = self.model(name,new)
        require(type(old) is int and old == new-1, 'class gains must be separate integer level events')
        previous = m['capacity'][old-1] if old else 0
        return {'new_positions':m['capacity'][new-1]-previous,
                'ordinary_replacements':1 if m['mode']=='level' and previous else 0,
                'pool':m.get('expanded_pool',m['pool']) if new >= m.get('pool_expansion_level',999) else m['pool']}

    def free_growth_ceiling(self, name, level, minimum_spell_level, *, track='ordinary', closed_sources=False):
        if not closed_sources:
            raise Unknown('other grants/rests/copying are not closed; no base-only impossibility claim')
        m = self.model(name,level)
        if name=='Wizard' and track=='free-book':
            return (6 if minimum_spell_level<=1 else 0) + sum(2 for lv in range(2,level+1)
                if m['slot_maxima'][lv-1]>=minimum_spell_level)
        if m['mode']!='level' or track!='ordinary':
            raise Unknown('rest-dependent lists/book additions need their own declared events')
        total=0
        for lv in range(1,level+1):
            previous=m['capacity'][lv-2] if lv>1 else 0
            if m['slot_maxima'][lv-1]>=minimum_spell_level:
                total += m['capacity'][lv-1]-previous
                if previous:total += 1
        return min(m['capacity'][level-1],total)

    def bard_non_bard_ceiling(self, level, *, closed_sources=False):
        if not closed_sources:
            raise Unknown('expanded backgrounds, Lore and other sources need separate witnesses')
        m=self.model('Bard',level)
        return sum(self.opportunity('Bard',lv-1,lv)['new_positions']+1 for lv in range(10,level+1))

    def history(self, name, events, policy, *, track='ordinary', closed_sources=False):
        if not closed_sources or not events:
            raise Unknown('complete declared initial history and source closure required')
        model = self.model(name,events[0]['level'])
        self.policy(policy,model['source'])
        if not ((name=='Wizard' and track=='free-book') or
                (track=='ordinary' and model['mode']=='level')):
            raise Unknown('this history mode needs its own declared preparation/rest events')
        selected=set();seen=set();last=0
        for e in events:
            require(e['id'] not in seen,'replayed history event');seen.add(e['id'])
            lv=e['level'];m=self.model(name,lv);self.policy(policy,m['source'])
            require(lv==last+1,'missing or reordered class level')
            previous=m['capacity'][lv-2] if lv>1 else 0
            add=[self.canonical_uid(uid,policy) for uid in e.get('add',[])]
            swaps=[{'old':self.canonical_uid(s['old'],policy),'new':self.canonical_uid(s['new'],policy)}
                   for s in e.get('replace',[])]
            if name=='Wizard' and track=='free-book':
                require(len(add)==(6 if lv==1 else 2) and not swaps,'ordinary free book adds6 then2; no book retraining')
                pool=['Wizard']
            else:
                require(track=='ordinary' and m['mode']=='level','unsupported history model')
                require(len(add)==m['capacity'][lv-1]-previous,'new choice count does not match actual table delta')
                require(len(swaps)<=int(previous>0),'only one class-level replacement')
                pool=self.opportunity(name,lv-1,lv)['pool']
            incoming=add+[s['new'] for s in swaps]
            for uid in incoming:
                sp=self.spell(uid,policy)
                require(1<=sp['level']<=m['slot_maxima'][lv-1],'spell exceeded eligible class rank at its acquisition event')
                require(any(self.on_list(sp,c) for c in pool),'spell was not on an available list at that event')
            for s in swaps:
                require(s['old'] in selected,'replacement is not an owned outgoing source choice')
                selected.remove(s['old'])
            require(len(set(incoming))==len(incoming) and not selected.intersection(incoming),'duplicate current source position')
            selected.update(incoming);last=lv
            if track=='ordinary':require(len(selected)==m['capacity'][lv-1],'ordinary capacity mismatch')
        return {'status':'valid-under-declared-initial-history','class':name,'level':last,'choices':sorted(selected),
                'runtime_events_verified':False,'does_not_rewrite_an_existing_actor':True}

    def tome(self, choices, other_prepared, policy, *, other_sources_complete, book_created_at_rest_end):
        if not other_sources_complete or not book_created_at_rest_end:
            raise Unknown('complete other-source inventory and certified book-creation boundary are separate requirements')
        choices=[self.canonical_uid(uid,policy) for uid in choices]
        other_prepared={self.canonical_uid(uid,policy) for uid in other_prepared}
        require(len(choices)==5 and len(set(choices))==5,'Tome chooses five distinct spells')
        spells=[self.spell(s,policy) for s in choices]
        require(sum(s['level']==0 for s in spells)==3,'Tome requires three cantrips')
        require(sum(s['level']==1 and s.get('meta',{}).get('ritual') for s in spells)==2,'Tome requires two level1 rituals')
        require(not set(choices).intersection(other_prepared),'already prepared by another active source, including known cantrips')
        return {'status':'choice-shape-valid-under-declared-sources','book_custody_verified':False,'runtime_authority':False}

    def magic_initiate_change(self, old, new, chosen_list, policy, *, requested_list=None,
                              chosen_ability=None, requested_ability=None):
        require(requested_list in [None,chosen_list],'MI change does not reselect its original list')
        require(requested_ability in [None,chosen_ability],'MI change does not reselect casting ability')
        a,b=self.spell(old,policy),self.spell(new,policy)
        require(chosen_list in ['Cleric','Druid','Wizard'],'unknown original MI list')
        require(a['level']==b['level'] and a['level'] in [0,1],'MI replacement preserves spell level')
        require(self.on_list(b,chosen_list),'MI replacement leaves original list')

    def bard_scroll_route(self, uid, policy, *, prepared_via_secrets, other_sources=()):
        """Official SAE boundary for this route, not every possible grant."""
        sp=self.spell(uid,policy)
        if self.on_list(sp,'Bard'):return 'ordinary-Bard-list'
        prepared={self.canonical_uid(s,policy) for s in prepared_via_secrets}
        if self.canonical_uid(uid,policy) in prepared and any(self.on_list(sp,c) for c in ['Cleric','Druid','Wizard']):
            return 'currently-prepared-through-Magical-Secrets'
        if other_sources:raise Unknown('other scroll-list granting sources require their own binding')
        raise Invalid('Magical Secrets candidate pool is not current scroll readability')

    def scroll_copy_plan(self, uid, wizard_level, policy, *, source_scroll_present):
        if not source_scroll_present:raise Unknown('eligible spell is not an acquired scroll')
        sp=self.spell(uid,policy);m=self.model('Wizard',wizard_level)
        require(self.on_list(sp,'Wizard') and 1<=sp['level']<=m['slot_maxima'][wizard_level-1],
                'ordinary Wizard scroll-copy eligibility not met')
        level=sp['level']
        return {'hours':2*level,'gold_gp':50*level,'check':'Intelligence (Arcana)','dc':10+level,
                'scroll_destroyed_on_success':True,'scroll_destroyed_on_failure':True,
                'actual_payment_or_check_performed':False,'prepared_added_by_copy':False}


class DeclaredRitualCaster:
    """A declared initial feat and normal level-based PB history, not a receipt."""
    def __init__(self,rules,choices,policy,*,character_level,ability_scores):
        require(type(character_level) is int and 4<=character_level<=MAX_CHARACTER_LEVEL,
                'Ritual Caster requires an integer supported character level4..20')
        require(max(ability_scores.get(k,0) for k in ['int','wis','cha'])>=13,'Ritual Caster ability prerequisite')
        self.rules=rules;self.policy=policy;self.pb=2+(character_level-1)//4;self.level=character_level;self.seen=set()
        choices=[self.eligible(uid) for uid in choices]
        require(len(choices)==self.pb and len(set(choices))==len(choices),'initial choice count is current PB')
        self.choices=set(choices)

    def eligible(self,uid):
        spell=self.rules.spell(uid,self.policy)
        require(spell['level']==1 and spell.get('meta',{}).get('ritual'),'Ritual Caster choices are level1 rituals')
        return spell['name']+'|'+spell['source']

    def level_event(self,event):
        require(isinstance(event.get('id'),str) and event['id'], 'declared level event needs an ID')
        require(event['id'] not in self.seen,'replayed PB event')
        if event.get('reason')!='character-level-progression':raise Unknown('non-level PB modification not bound')
        before,after=event.get('before_level'),event.get('after_level')
        require(type(before) is int and type(after) is int and
                1<=before<after<=MAX_CHARACTER_LEVEL,'outside supported integer character levels')
        require(before==self.level and after==before+1,'wrong declared level progression')
        return after,2+(after-1)//4

    def add_at_pb_increase(self,event,uid):
        _,new_pb=self.level_event(event)
        require(new_pb==self.pb+1,'no new PB increment')
        return self.advance_level(event,uid)

    def advance_level(self,event,additional_spell=None):
        level,new_pb=self.level_event(event)
        if new_pb==self.pb:
            require(additional_spell is None,'no additional choice without PB increase')
        else:
            require(new_pb==self.pb+1 and additional_spell is not None,'one choice at the PB increment required')
            additional_spell=self.eligible(additional_spell)
            require(additional_spell not in self.choices,'no new ritual choice')
            self.choices.add(additional_spell)
        self.pb=new_pb;self.level=level;self.seen.add(event['id'])
        return {'declared_choices':len(self.choices),'runtime_authority':False}


class DeclaredWindowLedger:
    """One committed source change per declared event; never a rest/IO receipt."""
    def __init__(self,rules,instances):
        self.rules=rules;self.used=set();self.instances=instances

    def claim(self, rule_id, instance, event, count, *, class_level=None):
        if rule_id not in self.rules.rules:raise Unknown('unreviewed source rule')
        if rule_id not in self.rules.catalog['core_rule_ids']:
            raise Unknown('appendix window declarations do not yet have a supported evaluator')
        if instance not in self.instances:raise Unknown('source instance/acquisition not declared')
        declared=self.instances[instance]
        require(declared['rule_id']==rule_id and declared['actor']==event['actor'],'foreign source instance')
        r=self.rules.rules[rule_id];windows=r.get('replacement',[])
        if not windows:raise Invalid('this source supplies no replacement window')
        if len(windows)!=1:raise Unknown('multiple replacement modes require explicit selection')
        w=windows[0];kind=w['event'];valid=event['kind']==kind or kind=='short-or-long-rest-finished' and event['kind'] in ['short-rest-finished','long-rest-finished']
        if kind not in ['class-level-gained','character-level-gained','short-rest-finished',
                        'long-rest-finished','short-or-long-rest-finished']:
            raise Unknown('source event mode has no supported evaluator')
        require(valid,'wrong change event for this source')
        require(isinstance(event.get('id'),str) and event['id'], 'declared change event needs an ID')
        class_limit=None
        if r.get('class'):
            class_limit=self.rules.class_level_limit(r['class'],r['publication'])
            if class_level is not None:
                require(type(class_level) is int and 0<=class_level<=class_limit,
                        'outside supported integer source class levels')
        if kind=='class-level-gained':
            require(event.get('class')==w.get('class',r.get('class')),'wrong class gained a level')
        if kind in ['class-level-gained','character-level-gained']:
            before,after=event.get('before'),event.get('after')
            limit=class_limit if kind=='class-level-gained' else MAX_CHARACTER_LEVEL
            if limit is None:raise Unknown('class-level event needs a source-qualified career bound')
            require(type(before) is int and type(after) is int and 0<=before<after<=limit and after==before+1,
                    'not one supported integer declared level increase')
        minimum=r.get('minimum_feature_level')
        if r.get('class') and type(minimum) is int:
            actual=event.get('after') if kind=='class-level-gained' and event.get('class')==r['class'] else class_level
            if actual is None:raise Unknown('current source class level required for this feature window')
            require(actual>=minimum,'feature not yet acquired at this class level')
        key=(event['actor'],instance,event['id'],rule_id)
        require(key not in self.used,'replayed source change window')
        require(type(count) is int and count>=0,'invalid change count')
        quota=w['quota']
        if type(quota) is int:require(count<=quota,'source event quota exceeded')
        elif 'whole' in str(w.get('unit','')):require(count<=1,'one package choice')
        elif rule_id=='XPHB.invocation.pact-of-the-tome':require(count==5,'one complete Tome choice')
        elif str(quota).startswith('any ordinary'):
            if class_level is None:raise Unknown('current preparation capacity required')
            require(count<=r['capacity']['per_class_level'][class_level-1],'ordinary list exceeds capacity')
        else:raise Unknown('quota expression needs a reviewed evaluator')
        self.used.add(key)
        return {'declared_window_consumed':True,'runtime_authority':False}


def origin_package(background, boosts, selected_feat, *, species, fixed_species,base_scores=None):
    require(species==fixed_species,'fixed species cannot be changed to obtain another grant')
    require(background['source']=='XPHB','legacy package uses its distinct compatibility operation')
    allowed=background['ability'][0]['choose']['weighted']['from']
    require(set(boosts)<=set(allowed),'ability outside this actual background')
    require(sorted(boosts.values()) in ([1,2],[1,1,1]),'background boost shape must be2+1 or1+1+1')
    if base_scores is not None:require(all(base_scores[a]+n<=20 for a,n in boosts.items()),'background exceeds20')
    feats={k.casefold() for row in background['feats'] for k,v in row.items() if v is True}
    require(selected_feat.casefold() in feats,'background does not grant that feat/list variant')
    return {'fixed_skills':background.get('skillProficiencies',[]),'fixed_tools':background.get('toolProficiencies',[]),
            'equipment':'choose one printed option; module/item-budget authority remains external'}


def legacy_origin(background, *, extra_origin_claimed, old_species_boost_claimed):
    # Only the three explicitly reviewed legacy packages are covered here.
    if (background['name'],background['source']) not in [('Sage','PHB'),('Lorehold Student','SCC'),('Izzet Engineer','GGR')]:
        raise Unknown('legacy background feat grant not manually reviewed')
    background_has_feat=bool(background.get('feats'))
    require(not old_species_boost_claimed,'older species ASI must be ignored in this compatibility rule')
    require(not(background_has_feat and extra_origin_claimed),'no second Origin feat under the no-feat fallback')
    require(background_has_feat or extra_origin_claimed,'no-feat older background supplies an Origin choice')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);a=p.parse_args()
    r=Rules(a.root);print(json.dumps(r.verify_sources(),ensure_ascii=False))


if __name__=='__main__':main()
