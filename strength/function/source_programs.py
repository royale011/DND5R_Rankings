"""Build the printed-action scenario editions from reviewed source code, without any measured values.

Each edit applies to named lines of an authored .mjs module or a scenario definition.
The recipe contains no character, seed results, selected actions or success probabilities.
"""
from __future__ import annotations
from difflib import SequenceMatcher
from functools import lru_cache
import hashlib,json,zlib
from pathlib import Path
from .core import ROOT,NOTES,packed

MODEL=Path(__file__).with_name('model')/'program-editions.json'
GENERATED={'parity-forms.json','parity-targets.json','source-effects-target-sizes.json','specialist-target-facts.json','parity-incoming.json'}
CHAIN={'standard':None,'warlord316':'standard','ambuscade':'standard','specialist':'standard',
       'residual':'specialist','mobility':'residual','incoming':'mobility'}

def digest(s):return hashlib.sha256(s).hexdigest()
def lf(b):return b.decode('utf8').replace('\r\n','\n')
def lines(s):return s.splitlines(True)
def actual_path(name):
    root=NOTES.resolve();path=(root/name).resolve()
    if not path.is_relative_to(root) or path.suffix not in ('.mjs','.json'):raise ValueError(('invalid scenario source',name))
    return path

@lru_cache(maxsize=128)
def source_bytes(name):
    if name.endswith('/incoming-mode.mjs'):
        import ast
        tree=ast.parse((NOTES/'published-coverage/parity_incoming.py').read_text('utf8'))
        return next(ast.literal_eval(x.args[0]) for x in ast.walk(tree) if isinstance(x,ast.Call) and
                    isinstance(x.func,ast.Attribute) and x.func.attr=='write_text' and isinstance(x.func.value,ast.Name) and x.func.value.id=='mod').encode()
    if name.endswith('/parity-incoming.json'):
        from .source_world import definition
        world=definition(1)
        from parity_incoming import printed_attacks
        return json.dumps(printed_attacks(world)[0],ensure_ascii=False,sort_keys=True).encode()
    code=Path(name).name
    if code in GENERATED:
        from .source_world import definition
        world=definition(1)
        from parity_assets import printed_forms,verified_targets
        from source_actions_delta import printed_target_sizes
        if code=='parity-forms.json':data=printed_forms()
        elif code=='parity-targets.json':data=verified_targets(world)[0]
        elif code=='source-effects-target-sizes.json':data=printed_target_sizes(definition(0))
        else:
            from setting_damage import design
            from specialist_target_facts import printed_targets
            from settings import families,fraction
            from library import catalogue
            cells=set()
            for key,s in catalogue()[0].items():
                area,uses=families(key)
                if area in ('hunt','drakkenheim'):cells.update((lv,area) for lv in range(1,s.limit+1) if fraction(key,lv)>0)
            regions=design(world,cells)
            data=printed_targets(world,regions)[0]
        return (json.dumps(data,sort_keys=True,separators=(',',':'))+('\n' if code=='source-effects-target-sizes.json' else '')).encode()
    return actual_path(name).read_bytes()

def document(program_roots):
    """Maintainer utility for a deliberate code-edition change. Accept only reviewed program directories."""
    output={};images={}
    for label,parent in CHAIN.items():
        path=Path(program_roots[label]);files={r.relative_to(path).as_posix():r.read_bytes() for sub in ('tier-adventure-days','published-coverage')
                                             for r in sorted((path/sub).rglob('*')) if r.suffix in ('.mjs','.json')}
        if not files or any('level-' in k or 'score' in k for k in files):raise ValueError(('not an executable edition',label))
        prev=images.get(parent,{})
        if set(prev)-set(files):raise ValueError(('unexpected loss of a scenario module',label))
        edits={}
        for name,b in sorted(files.items()):
            before=prev.get(name)
            if before==b:continue
            if before is None:before=source_bytes(name)
            ordinary=lf(before);expected=lf(b)
            if b.count(b'\r\n') not in (0,b.count(b'\n')):raise ValueError('mixed newlines')
            a,c=lines(ordinary),lines(expected)
            matches=SequenceMatcher(a=a,b=c,autojunk=False).get_opcodes()
            edits[name]={'source_sha256':digest(ordinary.encode()),'edits':[[i,j,a[i:j],c[k:l]] for op,i,j,k,l in matches if op!='equal'],
                         'eol':'crlf' if b.count(b'\r\n') else 'lf','target_sha256':digest(b)}
        output[label]={'parent':parent,'modules':edits};images[label]=files
    return {'schema':1,'description':'Edition-specific source-text edits for the same licensed tabletop encounter algorithms. No observations or subject choices.','editions':output}

@lru_cache(maxsize=7)
def compile_program(label):
    rules=json.loads(MODEL.read_bytes())['editions'][label]
    parent=rules['parent'];files=compile_program(parent).copy() if parent else {}
    for name,r in rules['modules'].items():
        before=files.get(name)
        if before is None:before=source_bytes(name)
        normalized=lf(before)
        dynamic=Path(name).name in GENERATED and not r['edits']
        if not dynamic and digest(normalized.encode())!=r['source_sha256']:raise ValueError(('scenario code changed; review its edition edits before use',label,name))
        original=lines(normalized)
        for start,end,prior,replacement in reversed(r['edits']):
            if original[start:end]!=prior:raise ValueError(('code edit no longer applies',label,name,start,end))
            original[start:end]=replacement
        body=''.join(original)
        binary=(body.replace('\n','\r\n') if r['eol']=='crlf' else body).encode()
        if not dynamic and digest(binary)!=r['target_sha256']:raise ValueError(('scenario program did not reproduce',label,name))
        files[name]=binary
    return files

def register(db,label):
    files=compile_program(label)
    db.executemany('INSERT OR IGNORE INTO executable VALUES(?,?,?,?)',((label,k,digest(v),zlib.compress(v,5)) for k,v in files.items()))
    return digest(packed(sorted((k,digest(v)) for k,v in files.items())).encode())
