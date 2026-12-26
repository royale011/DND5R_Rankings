"""Bind the producer's normalized record to raw public inputs, not a fictional pointer.

The producer is library.compiled_record, not the browser's 5etools renderer.
The registry is the compiler's search space, including cross-file parents. It is
not evidence of file contents. Re-read each participating row through SourceReader.
"""
from dataclasses import dataclass, field
import json
import re

from .access_evidence import DATA, ROOT, escape, sha


class BindingGap(ValueError):
    pass


def canonical(value):
    # Python dict equality alone would accept a changed numeric 1 as JSON true.
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


@dataclass
class Record:
    value: dict
    raw_ref: dict
    # Whole-field coordinates except for composed arrays, whose individual
    # items retain their coordinates across all prepends/appends and overlays.
    origins: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)

    def ref_at(self, public, key, *parts):
        origin = self.origins.get(key)
        if isinstance(origin, list):
            if not parts:
                raise ValueError('a composed array has no single source pointer')
            i, *parts = parts
            origin = origin[i]
        if origin is None:
            origin = self.raw_ref
            parts = (key, *parts)
        loc = origin['pointer'] + ''.join('/'+escape(str(p)) for p in parts)
        return public.at(origin['path'], loc)[1]

    def evidence(self):
        if self.steps:
            return dict(selectedRef=self.raw_ref, steps=self.steps, fieldOrigins=self.origins,
                        compiledSha256=sha(canonical(self.value).encode()))
        return None


# These, NOT every non-control key, are the selectors used by compiled_record.
# Check other printed selectors as additional constraints *after* proving the
# compiler itself had one candidate (it takes the first on ambiguity).
SELECTORS = ('name', 'source', 'className', 'classSource', 'subclassSource', 'subclassShortName', 'level')


def verified_chain(public, path, section, expected, pool):
    def selected(row):
        return (row.get('name') == expected.get('name') and row.get('source') == expected.get('source') and
                all(k not in row or row[k] == expected.get(k) for k in ('className','classSource','shortName')))

    hits = [(p,r) for p,r in pool if p == path and selected(r)]
    if len(hits) != 1:
        raise BindingGap(f'{section}: expected one selected registry row, found {len(hits)}')
    p, row = hits[0]
    matches = selected
    chain = []
    while True:
        rel = p.resolve().relative_to(ROOT).as_posix()
        rows = public.rows(rel,section).get((row['name'],row['source']), ())
        # Check uniqueness on disk as well as in the producer's parent search.
        # compiled_record excludes the row currently doing the copying.
        previous = chain[-1][1]['sourceId'] if chain else None
        found = [(r,loc) for r,loc in rows if matches(r) and f'{rel}#{loc}' != previous]
        if len(found)!=1 or canonical(found[0][0]) != canonical(row):
            raise BindingGap(f'{rel}: missing, ambiguous or changed raw {section} row for {row["name"]}')
        raw, ref = public.at(rel,found[0][1])
        if any(r == ref for _,r in chain):
            raise BindingGap('cyclic _copy at '+ref['sourceId'])
        chain.append((raw,ref))
        if '_copy' not in raw:
            return chain
        c = raw['_copy']
        if not isinstance(c,dict) or not all(isinstance(c.get(k),str) for k in ('name','source')):
            raise BindingGap('incomplete _copy selectors at '+ref['sourceId'])
        def matches(candidate):
            return all(candidate.get(k)==c[k] for k in SELECTORS if k in c)
        parents = [(q,r) for q,r in pool if r is not row and matches(r)]
        if len(parents)!=1:
            raise BindingGap(f'{ref["sourceId"]}: expected one _copy parent, found {len(parents)}')
        p,row = parents[0]
        if any(row.get(k)!=v for k,v in c.items() if not k.startswith('_')):
            raise BindingGap('parent does not satisfy all printed _copy selectors at '+ref['sourceId'])


def overlay(public, parent, raw, ref):
    value, origins = dict(parent.value), dict(parent.origins)
    c = raw['_copy']

    def at(*parts):
        loc = ref['pointer'] + ''.join('/'+escape(str(k)) for k in parts)
        return public.at(ref['path'],loc)[1]

    step = dict(selectedRef=ref, parentRef=parent.raw_ref, copyRef=at('_copy'), operations=[])
    # _preserve is metadata on this producer's overlay, not a modification
    # of a grant. Reject new controls rather than silently ignoring them.
    preserve = c.get('_preserve',{})
    if (any(k.startswith('_') and k not in ('_mod','_preserve') for k in c) or
            not isinstance(preserve,dict) or any(v is not True for v in preserve.values())):
        raise BindingGap('unreviewed _copy control at '+step['copyRef']['sourceId'])
    mods = c.get('_mod',{})
    if not isinstance(mods,dict):
        raise BindingGap('invalid _mod at '+step['copyRef']['sourceId'])
    for key,group in mods.items():
        sequence = isinstance(group,list)
        for i,op in enumerate(group if sequence else [group]):
            parts = ('_copy','_mod',key,*([i] if sequence else []))
            op_ref = at(*parts)
            if (not isinstance(op,dict) or op.get('mode') not in ('appendArr','prependArr') or
                    set(op)!={'mode','items'} or key in ('*','_') or not isinstance(value.get(key,[]),list)):
                raise BindingGap('unreviewed copy operation at '+op_ref['sourceId'])
            items = op['items']
            new = items if isinstance(items,list) else [items]
            refs = ([at(*parts,'items',j) for j in range(len(new))] if isinstance(items,list)
                    else [at(*parts,'items')])
            old = value.get(key,[])
            old_refs = origins.get(key,[])
            if not isinstance(old_refs,list):
                old_refs = [parent.ref_at(public,key,j) for j in range(len(old))]
            before = op['mode']=='prependArr'
            value[key] = new+old if before else old+new
            origins[key] = refs+old_refs if before else old_refs+refs
            step['operations'].append(op_ref)
    for k,v in raw.items():
        if k != '_copy':
            value[k],origins[k] = v,at(k)
    return Record(value,ref,origins,[*parent.steps,step])


def resolve(public, path, section, expected, pool):
    from library import compiled_record
    chain = verified_chain(public,path,section,expected,pool)
    raw, ref = chain[-1]
    result = Record(raw,ref)
    if len(chain)>1:
        result.origins = {k:result.ref_at(public,k) for k in raw}
    for raw,ref in reversed(chain[:-1]):
        result = overlay(public,result,raw,ref)
    # Now it is safe to invoke the actual compiler on the uniquely verified
    # lineage. Never invoke its first-candidate/cyclic recursion on bad input.
    target = canonical(expected)
    if canonical(result.value)!=target or canonical(compiled_record(chain[0][0],[r for r,_ in chain]))!=target:
        raise BindingGap('verified _copy composition does not reproduce the selected object at '+result.raw_ref['sourceId'])
    return result


def additional(public, record, branch, lv, rank, *, base, gap):
    """Literal and unlocked grant positions only. No feature/table/name fallback.

    The producer can flatten filters, choices, or known vs prepared. A producer
    label isn't rule evidence for those cases. Keep other independent entries.
    """
    groups = record.value.get('additionalSpells',[])
    out = {}
    if not groups or branch is None or not base and lv<3:
        return out
    indexed = isinstance(groups,list)
    groups = groups if indexed else [groups]
    hits = [(i,g) for i,g in enumerate(groups) if isinstance(g,dict) and
            g.get('name',str(i) if len(groups)>1 else '')==branch]
    if len(hits)!=1:
        gap('additionalSpells','no unique printed spell group for this branch',branch=branch)
        return out
    i,group = hits[0]
    pos = (i,) if indexed else ()

    def visit(kind, node, path):
        ref = record.ref_at(public,'additionalSpells',*path)
        if isinstance(node,list):
            for j,entry in enumerate(node):
                visit(kind,entry,(*path,j))
        elif isinstance(node,str) and re.fullmatch(r'[^|#=]+(?:\|[^|#=]+)?',node):
            spell,_,src = node.partition('|')
            out[kind,spell.casefold(),(src or 'PHB').casefold()] = ref
        else:
            gap('additionalSpells','conditional or nonliteral spell entry not resolved',entryRef=ref)

    for key,rows in group.items():
        if key in ('name','ability','resourceName'):
            continue
        kind = {'prepared':'always','expanded':'list','innate':'free'}.get(key)
        if not kind or not isinstance(rows,dict):
            gap('additionalSpells','no reviewed casting route for this spell group',entryRef=record.ref_at(public,'additionalSpells',*pos,key))
            continue
        for when,node in rows.items():
            path = (*pos,key,when)
            if when.startswith('s') and when[1:].isdecimal():
                if rank is None or rank<int(when[1:]):continue
            elif when.isdecimal():
                if lv<int(when):continue
            elif when!='_':
                gap('additionalSpells','unreviewed unlock condition',entryRef=record.ref_at(public,'additionalSpells',*path))
                continue
            if kind=='free' and isinstance(node,dict):
                for cadence,limits in node.items():
                    if cadence in ('daily','rest') and isinstance(limits,dict):
                        for count,items in limits.items():
                            if re.fullmatch(r'[1-9]\d*e?',count):
                                visit(kind,items,(*path,cadence,count))
                            else:
                                gap('additionalSpells','unreviewed use limit',entryRef=record.ref_at(public,'additionalSpells',*path,cadence,count))
                    else:
                        gap('additionalSpells','unreviewed innate casting condition',entryRef=record.ref_at(public,'additionalSpells',*path,cadence))
            else:
                visit(kind,node,path)
    return out


def qualify(public, entries, kind, printing, revised):
    name,src = printing['name'].casefold(),printing['source'].casefold()
    ref = entries.get((kind,name,src))
    if ref:
        return ref,None
    legacy = entries.get((kind,name,'phb'))
    if legacy and revised and src=='xphb':
        path = DATA+'/spells/spells-phb.json'
        rows = public.rows(path,'spell').get((printing['name'],'PHB'),())
        if len(rows)==1:
            row,loc = rows[0]
            for i,new in enumerate(row.get('reprintedAs',())):
                if isinstance(new,str) and new.casefold()==name+'|xphb':
                    return legacy,public.at(path,f'{loc}/reprintedAs/{i}')[1]
    return None,None
