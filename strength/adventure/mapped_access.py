"""Theurgy is a composition, not a Wizard subclass JSON object.

Bind the real publication sheet to the cold option which was actually packed.
Then check level-up positions against the Wizard progression and the selected
Cleric table. Nothing here prepares from the Cleric list or executes effects.
"""
from collections import defaultdict
import re

from .access_evidence import ROOT, SheetWitnesses, pathref, sha
from .card_evidence import signature

RULE = 'Rankings/法师/神圣奇术/README.md'
HEADING = '神圣奇术规则（by 落雨随枫）'
INITIATE = '奥术入信 Arcane Initiate'
RULE_BODY_SHA256 = 'acc93da4652a2fc0921520e9df6936cd82390c5e0f11deb83fd7298f2444bd1b'
STAGES = (
    (3, '引导奥秘 Channel Arcana', 'Shared Channel Arcana uses, Wizard-level scaling and Wizard save DC are not casting grants.'),
    (6, '奥术侍僧 Arcane Acolyte', 'Domain entry benefits other than Channel Divinity require separate adapters; no armor or weapon proficiencies.'),
    (10, '奥术祭司 Arcane Priest', 'Domain level 6 benefit requires a separate adapter with Wisdom effects/uses converted to Intelligence.'),
    (14, '奥术大祭司 Arcane High Priest', 'Domain level 17 benefit requires a separate adapter; no inferred high-rank acquisitions.'),
)


class MappedWitnesses(SheetWitnesses):
    def __init__(self, identity, modules):
        super().__init__(identity)
        from strength.resources import cold_cards
        prepare = modules[2]
        self.raw_code = prepare.raw_profile.__code__
        self.profile_code = prepare.inputs.profile.__code__
        self.access_code = prepare.inputs.Card.base_access.__code__
        self.normal_code = prepare.normal.__wrapped__.__code__
        self.pack_code = cold_cards.pack.__code__
        self.options_code = cold_cards.options.__code__
        self.raw = {}
        self.final = defaultdict(list)
        self.feats = defaultdict(set)
        self.raw_ref = pathref(self.raw_code.co_filename, 'raw_profile')
        self.normalize_ref = pathref(modules[5].__code__.co_filename, 'normalize_profile')
        self.feat_ref = pathref(self.access_code.co_filename, 'Card.base_access')

    def observe(self, frame, event, result):
        code = frame.f_code
        if event == 'call' and code is self.pack_code:
            parent = frame.f_back
            if parent is not None and parent.f_code is self.options_code:
                raw, final = (parent.f_locals[k] for k in ('raw','rr'))
                linked = self.raw.get(id(raw))
                w = self.normalized(linked[1], raw, final) if linked and linked[0] is raw else None
                self.final[signature(final)].append(w)
            return
        if event != 'return':
            return
        if code is self.access_code and result == '塑能专家':
            # prepare.normal caches the base profile, subsequently copied by
            # several publication cards. Key the receipt by *its* Card args.
            parent = frame.f_back
            if (parent.f_code is self.profile_code and parent.f_back.f_code is self.normal_code and
                    not frame.f_locals['ritual'] and frame.f_locals['self'] is parent.f_locals['c']):
                c = parent.f_locals['c']
                self.feats[c.cls,c.lv,c.variant,c.window,c.stock].add(frame.f_locals['name'])
        if code is self.raw_code and isinstance(result,dict):
            env = frame.f_locals
            c = env['c']
            if c.key != self.identity or not c.source.mapped:
                return
            from casting_book import branches, theurgy_book
            branch = branches(c.source)[c.branch]
            chosen, always, free, expanded, book, cans, once = c.sheet_data
            # spellmetadata builds its own card. Check the actual returns used
            # in raw_profile; merely finding a compatible superset isn't a link.
            if (tuple(env['chosen']) != tuple(chosen) or set(env['book']) != set(book) or
                    set(env['added']) != always | free | cans | once or
                    set(result['releasable']) != set(chosen) - set(env['added'])):
                return
            _, paid, _ = theurgy_book(c.key,c.lv,branch,c.sheet)
            w = dict(chosen=sorted(chosen), always=sorted(always), free=sorted(free), expanded=sorted(expanded),
                     book=sorted(book), cantrips=sorted(cans), onceSlot=sorted(once), branch=branch, mode=c.mode,
                     related=c.related, career=c.sheet, paid=list(paid), producer=self.raw_ref,
                     featAt=c.feat_at, featNames=sorted(self.feats[c.cls,c.lv,c.variant,c.window,c.stock]),
                     accessProducer=self.feat_ref, featMode='塑能专家')
            self.raw[id(result)] = result, w

    def normalized(self, w, raw, final):
        from barbs_profiles import SPELL
        before, after = (set(row['releasable']) for row in (raw,final))
        # Compare both ends of the actual normalization. The inherited payer is
        # removed from longBook, while the acquisition is returned in releasable.
        chosen = set(w['chosen']) & before
        book = set(w['book']) & set(raw['longBook'])
        receipt = final.get('barbsPayment', {})
        payer = receipt.get('payer')
        transform = None
        if (receipt.get('policy') == 'inherited' and payer in chosen & book and SPELL not in book and
                before-after == {payer} and after-before == {SPELL} and
                set(raw['longBook'])-set(final['longBook']) == {payer} and
                SPELL in final['known'] and payer not in final['known']):
            transform = dict(removed=payer, acquired=SPELL, producer=self.normalize_ref)
            chosen.remove(payer)
            chosen.add(SPELL)
        book &= set(final['longBook'])
        if transform:
            book.add(SPELL)
        final_choices = chosen & after & set(final['known'])
        unresolved = (before ^ after) - ({payer,SPELL} if transform else set())
        unresolved.update(after-final_choices)
        unresolved.update((set(w['book']) ^ book) - ({payer,SPELL} if transform else set()))
        return {**w, 'chosen':sorted(final_choices), 'book':sorted(book), 'replacement':transform,
                'unresolved':sorted(unresolved)}

    def find(self, profile):
        hits = self.final.get(signature(profile), ())
        if not hits or any(w is None for w in hits):
            return None
        def common(w):
            return {k:v for k,v in w.items() if k != 'featAt'}
        if not all(common(w)==common(hits[0]) for w in hits):
            return None
        levels = {w['featAt'] for w in hits}
        return {**hits[0], 'featAt':hits[0]['featAt'] if len(levels)==1 else None,
                'featAtAlternatives':sorted(levels) if all(levels) else []}


def unique_parent(rows, copy):
    hits = [(r,i) for i,r in enumerate(rows) if all(r.get(k)==v for k,v in copy.items() if not k.startswith('_'))]
    return hits[0] if len(hits)==1 else (None,None)


def entries(node, loc):
    yield node, loc
    if isinstance(node,list):
        for i,child in enumerate(node):
            yield from entries(child,f'{loc}/{i}')
    elif isinstance(node,dict) and 'entries' in node:
        yield from entries(node['entries'],loc+'/entries')


def feature_bodies(public, path, domain):
    """Follow this domain's feature UIDs, not every same-shortName sibling.

    Keep both coordinates when the XPHB-compatible feature inherits a PHB
    text. Never parse a made-up JSON pointer into the compiled record.
    """
    rows = public.reader.read_file(path)[1].get('subclassFeature',())
    index = defaultdict(list)
    for i,r in enumerate(rows):
        cls_src = r.get('classSource') or 'PHB'
        uid = [r['name'],r['className'],cls_src,r['subclassShortName'],r.get('subclassSource') or cls_src,
               str(r['level']), r['source']]
        index[tuple(x.casefold() for x in uid)].append(i)
    queue = list(domain.obj.get('subclassFeatures',()))
    seen, found = set(), []
    while queue:
        raw = queue.pop()
        raw = raw.get('subclassFeature','') if isinstance(raw,dict) else raw
        bits = raw.split('|')
        if len(bits) not in (6,7): continue
        bits[2] = bits[2] or 'PHB'
        bits[4] = bits[4] or bits[2]
        if len(bits)==6: bits.append(bits[4])
        bits[6] = bits[6] or bits[4]
        hits = index[tuple(x.casefold() for x in bits)]
        if len(hits)!=1 or hits[0] in seen: continue
        i = hits[0]
        seen.add(i)
        feature, ref = public.at(path,f'/subclassFeature/{i}')
        body, body_ref = feature, ref
        lineage = {i}
        while 'entries' not in body and '_copy' in body and '_mod' not in body['_copy']:
            parent,j = unique_parent(rows,body['_copy'])
            if parent is None or j in lineage: break
            lineage.add(j)
            body,body_ref = public.at(path,f'/subclassFeature/{j}')
        if 'entries' not in body: continue
        found.append(dict(name=feature['name'],domainLevel=feature['level'],featureRef=ref,bodyRef=body_ref))
        queue.extend(node['subclassFeature'] for node,_ in entries(body,'') if isinstance(node,dict) and
                     node.get('type')=='refSubclassFeature' and isinstance(node.get('subclassFeature'),str))
    return found


def bind(public, s, subjects):
    from library import compiled_record
    domain = subjects.get(s.mapped)
    if (s.cls != 'Wizard' or s.source != 'UAWizardRevisited' or s.obj.get('domain') != s.mapped or
            not domain or domain.cls != 'Cleric' or domain.base):
        return None
    dp = domain.path.resolve().relative_to(ROOT).as_posix()
    up = s.path.resolve().relative_to(ROOT).as_posix()
    ua = [loc for row,loc in public.rows(up,'subclass').get(('Theurgy (UA)',s.source),())
          if row.get('className') == 'Wizard' and row.get('classSource') == 'PHB']
    candidates = public.rows(dp,'subclass').get((domain.name,domain.source),())
    selected = [(r,loc) for r,loc in candidates if all(r.get(k)==domain.obj.get(k)
                for k in ('classSource','className','shortName'))]
    if len(ua)!=1 or len(selected)!=1:
        return None
    raw, loc = selected[0]
    lineage = []
    current = raw
    rows = public.reader.read_file(dp)[1]['subclass']
    while '_copy' in current:
        parent,i = unique_parent(rows,current['_copy'])
        if parent is None or any(p['pointer']==f'/subclass/{i}' for p in lineage): return None
        current = parent
        lineage.append(public.at(dp,f'/subclass/{i}')[1])
    if compiled_record(raw,rows) != domain.obj: return None

    lines = (ROOT/RULE).read_text(encoding='utf8').splitlines()
    heading = '### '+HEADING
    if lines.count(heading)!=1: raise ValueError('review adopted Theurgy rule body')
    start = lines.index(heading)
    end = next((i for i in range(start+1,len(lines)) if lines[i].startswith('## ')),len(lines))
    body = lines[start:end]
    if sha('\n'.join(body).encode()) != RULE_BODY_SHA256:
        raise ValueError('review changed adopted Theurgy rule text')
    def section(title):
        if body.count('### '+title)!=1: raise ValueError('review adopted Theurgy rule headings')
        return public.remember(pathref(ROOT/RULE,title))
    return dict(domainIdentity=domain.key, domainRef=public.at(dp,loc)[1], inheritedDomainRefs=lineage,
                domainFeatures=feature_bodies(public,dp,domain), ruleRef=section(HEADING),
                ruleBodySha256=sha('\n'.join(body).encode()), initiateRef=section(INITIATE),
                stageRefs={str(l):section(h) for l,h,_ in STAGES}, originalUARef=public.at(up,ua[0])[1])


def effect_gaps(public, binding, lv, gap):
    for minimum,_,reason in STAGES:
        if lv>=minimum:
            gap('mapped-effect',reason,level=minimum,ruleRef=binding['stageRefs'][str(minimum)],domainRef=binding['domainRef'])


def table(public, binding, branch):
    """Read one entire printed spell column, not the producer's flattened 'always' tags."""
    found = []
    for feature in binding['domainFeatures']:
        ref = feature['bodyRef']
        body,_ = public.at(ref['path'],ref['pointer'])
        for node,loc in entries(body,ref['pointer']):
            if not isinstance(node,dict) or node.get('type')!='table': continue
            labels = node.get('colLabels', [])
            if (labels[:1]!=['Cleric Level'] or 'spell' not in (node.get('caption') or feature['name']).lower() or
                    not (len(labels)==2 and 'spell' in str(labels[1]).lower() or branch and branch in labels[1:])):
                continue
            col = labels.index(branch) if branch and branch in labels[1:] else 1
            names = {}
            for i,row in enumerate(node.get('rows',())):
                if not isinstance(row,list) or len(row)!=len(labels) or not isinstance(row[col],str): return {}
                uids = re.findall(r'\{@spell ([^}]+)\}',row[col],re.I)
                if not uids or re.sub(r'\{@spell [^}]+\}|[\s,*]','',row[col],flags=re.I): return {}
                for uid in uids:
                    name, *src = uid.split('|')
                    names[name.casefold()] = (src[0].casefold() if src and src[0] else 'phb',
                                               public.at(ref['path'],f'{loc}/rows/{i}/{col}')[1])
            if names: found.append(names)
    return found[0] if len(found)==1 else {}


def acquired(public, binding, domain, sheet, inventory, printed, model, lv, key, gap):
    import casting_book as cb
    from recon_cards import wizard_book
    domain_rows = table(public,binding,sheet['branch'])
    if not domain_rows:
        gap('domain-table','no unique complete printed domain-spell column bound to this branch',domainRef=binding['domainRef'])
    owned = set(sheet['book'])
    replacement = sheet['replacement']
    paid = defaultdict(list)
    for when,n in sheet['paid']: paid[when].append(n)
    paid_names = {n for _,n in sheet['paid']}
    book, acquired_domain = set(), set()
    acquisitions = []
    def domain_row(n, r):
        entry = domain_rows.get(n.casefold())
        if entry and (entry[0]==r['source'].casefold() or entry[0]=='phb' and r['source']=='XPHB'):
            return entry[1]
        return None
    for level in range(1,lv+1):
        rank = cb.top(cb.slots(key,level,sheet['mode']))
        normal = set(wizard_book(level,sheet['career'])) - set(wizard_book(level-1,sheet['career']))
        if replacement and replacement['removed'] in normal:
            normal.remove(replacement['removed']); normal.add(replacement['acquired'])
        # Do not credit a future native pick or an invalid cantrip as a domain
        # acquisition. One replaced ordinary position, not a third level-up pick.
        kept = (normal & owned) - paid_names
        for n in sorted(kept):
            r = printed(n,'book')
            if n in inventory and r and 0 < r['level'] <= rank:
                book.add(n)
                if domain_row(n,r): acquired_domain.add(n.casefold())
        for n in paid.get(level,()):
            r = printed(n,'arcane-initiate')
            displaced = normal-kept
            if (n not in owned or level<3 or len(paid[level])!=1 or len(normal)!=2 or len(displaced)!=1 or
                    not r or not 0<r['level']<=rank):
                gap('arcane-initiate','not a verified leveled substitution of one of this level’s two Wizard additions',n,level=level)
                continue
            ref = domain_row(n,r)
            basis = 'domain'
            if not ref and domain_rows and domain_rows.keys() <= acquired_domain and len(cb.branches(domain))==1:
                ref,_ = public.list_member(r,'Cleric','XPHB',model.get(n))
                basis = 'cleric-after-domain'
            if not ref:
                gap('arcane-initiate','no verified domain row or completed-domain and Cleric-list prerequisite at acquisition',n,level=level)
                continue
            book.add(n)
            if basis=='domain': acquired_domain.add(n.casefold())
            acquisitions.append(dict(level=level,resource=n,removed=displaced.pop(),rule=basis,qualificationRef=ref))
    for n in sorted(owned-book):
        gap('book','typed book position lacks a verified in-rank Wizard addition or paid Arcane Initiate replacement',n)
    return book, dict(branch=sheet['branch'], career=sheet['career'], replacements=acquisitions,
                      normalization=replacement, domainRows={n:r for n,(_,r) in domain_rows.items()})
