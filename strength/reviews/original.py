"""Recover the fixed author's manuscript independently of the editable published review."""
from pathlib import Path
import hashlib
import json

from strength.storage import ROOT,atomic_bytes,write_json

INPUTS=ROOT/'data/strength/inputs/build-manuscripts'


def original_bytes(index,identity):
    row=index.execute('SELECT title,preamble,original_sha256 FROM document WHERE identity=?',(identity,)).fetchone()
    if row is None or not row[2]:raise KeyError(identity)
    title,preamble,expected=row
    sections=list(index.execute('SELECT title,body FROM section WHERE identity=? ORDER BY ordinal',(identity,)))
    for eol in ('\n','\r\n'):
        text='# '+title+eol+preamble+''.join('## '+key+eol+body for key,body in sections)
        for content in (text,text.replace('\r\n','\n').replace('\n',eol)):
            for encoding in ('utf8','utf-8-sig'):
                raw=content.encode(encoding)
                if hashlib.sha256(raw).hexdigest()==expected:return raw
    raise ValueError(('the original sections do not reconstruct the source manuscript',identity))


def capture(index,output=INPUTS):
    output=Path(output);record={}
    for identity,path,sha in index.execute("SELECT identity,origin_path,original_sha256 FROM document WHERE role='build' ORDER BY identity"):
        raw=original_bytes(index,identity);source=output/(sha+'.md')
        if source.is_file() and source.read_bytes()!=raw:raise ValueError(('immutable manuscript changed',source))
        if not source.is_file():atomic_bytes(source,raw)
        record[identity]={'file':source.name,'sha256':sha,'original_path':path}
    write_json(output/'sources.json',record);return record


def source_path(identity,directory=INPUTS):
    directory=Path(directory);rec=json.loads((directory/'sources.json').read_bytes())[identity]
    name=rec['sha256']+'.md'
    if name!=rec['file'] or hashlib.sha256((directory/name).read_bytes()).hexdigest()!=rec['sha256']:
        raise ValueError(('original build source fingerprint',identity))
    return directory/name
