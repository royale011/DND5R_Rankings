"""Trace eligible and owned resources to exact source objects before coding routes.

This inventory is discovery input. Eligibility, a rule name, or a matching tag
does not authorize acquisition/preparation/casting and does not produce a score.
"""
from __future__ import annotations
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from strength.resources import Catalog
from strength.resources.schema import digest


def pointer(document, location):
    if location == '':
        return document
    if not location.startswith('/'):
        raise ValueError('expected a JSON pointer')
    current = document
    for part in location.split('/')[1:]:
        key = part.replace('~1', '/').replace('~0', '~')
        if isinstance(current, list):
            if not key.isdecimal() or (len(key) > 1 and key.startswith('0')):
                raise ValueError('invalid array index in source pointer')
            current = current[int(key)]
        elif isinstance(current, dict):
            current = current[key]
        else:
            raise ValueError('source pointer crosses a scalar')
    return current


class SourceReader:
    def __init__(self, root, *, private=False):
        self.root = Path(root).resolve()
        self.private = private

    @lru_cache(maxsize=128)
    def read_file(self, relative):
        p = Path(relative)
        if p.is_absolute() or '..' in p.parts or not p.parts:
            raise ValueError('source path must stay inside the project')
        if not self.private and ('homebrews' in p.parts or 'private' in p.parts):
            raise ValueError('private source cannot enter public discovery')
        path = (self.root/p).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError('source link leaves the project')
        if not self.private and any(x in ('homebrews','private') for x in path.relative_to(self.root).parts):
            raise ValueError('source link enters private discovery')
        data = path.read_bytes()
        return hashlib.sha256(data).hexdigest(), json.loads(data) if path.suffix == '.json' else None

    def evidence(self, resource, expected_file_hash, *, include_text=False):
        file_hash, document = self.read_file(resource['file'])
        if file_hash != expected_file_hash:
            raise ValueError(('source file changed since index', resource['id'], resource['file']))
        result = {'sourceId':resource['id'], 'path':resource['file'], 'pointer':resource['pointer'],
                  'sha256':file_hash, 'object_sha256':resource['hash'],
                  'visibility':'private' if any(x in ('homebrews','private') for x in Path(resource['file']).parts) else 'public'}
        if document is None:
            return {**result, 'verification':'file-only; non-JSON rule requires explicit review'}
        obj = pointer(document, resource['pointer'])
        if digest(obj) != resource['hash']:
            raise ValueError(('source object changed since index', resource['id'], resource['pointer']))
        return {**result, 'verification':'exact-object', **({'text':obj} if include_text else {})}


def inventory(directory, root, identity, level, *, variant='same', profile=None,
              include_purchases=False, include_text=False, private=False):
    reader = SourceReader(root, private=private)
    with Catalog(directory) as catalog:
        candidates = catalog.choices(identity, level, variant, state='granted')
        candidates += catalog.choices(identity, level, variant, state='eligible')
        candidates += catalog.choices(identity, level, variant, state='conditional')
        if include_purchases:
            candidates += catalog.choices(identity, level, variant, state='available')
        if profile is not None:
            selected = catalog.profile(identity, level, profile, variant)['selection']
            candidates += [{'id':rid, 'state':state, 'profile':profile}
                           for state, ids in selected.items() for rid in ids]
        grouped = {}
        for candidate in candidates:
            grouped.setdefault(candidate['id'], []).append(candidate)
        rows, gaps = [], []
        for rid, access in sorted(grouped.items()):
            r = catalog.conn.execute('SELECT * FROM resource WHERE id=?', (rid,)).fetchone()
            if r is None:
                gaps.append({'id':rid, 'reason':'resource missing from source index'})
                continue
            resource = dict(r)
            stamp = catalog.conn.execute('SELECT sha256 FROM input_file WHERE path=?', (resource['file'],)).fetchone()
            try:
                if stamp is None:
                    raise ValueError('source file missing from manifest')
                source = reader.evidence(resource, stamp[0], include_text=include_text)
            except (OSError, LookupError, ValueError, TypeError) as exc:
                gaps.append({'id':rid, 'reason':str(exc)})
                source = None
            rows.append({'id':rid, 'kind':resource['kind'], 'name':resource['name'], 'publication':resource['source'],
                         'access':access, 'sourceRef':source, 'adapter_status':'not-inspected',
                         'conditions_require_review':any(x.get('condition') for x in access)})
    return {'schema':1, 'identity':identity, 'level':level, 'variant':variant, 'profile':profile,
            'scope':'private' if private else 'public', 'resources':rows, 'source_gaps':gaps,
            'source_check_complete':not gaps, 'executable_coverage_complete':False,
            'interpretation':'Access alternatives require their actual acquisition, preparation, timing and payment. Sources are verified independently of executable adapters.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path);p.add_argument('identity');p.add_argument('level',type=int)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument('--variant',default='same');p.add_argument('--profile')
    p.add_argument('--include-purchases',action='store_true');p.add_argument('--include-text',action='store_true')
    p.add_argument('--private',action='store_true');p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.private and not a.output.resolve().is_relative_to((a.root/'homebrews').resolve()):
        raise ValueError('private discovery output belongs under homebrews/')
    result=inventory(a.directory,a.root,a.identity,a.level,variant=a.variant,profile=a.profile,
                     include_purchases=a.include_purchases,include_text=a.include_text,private=a.private)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'resources':len(result['resources']),'source_gaps':len(result['source_gaps']),
                      'executable_coverage_complete':False}))
    if result['source_gaps']:
        raise SystemExit(1)


if __name__=='__main__':main()
