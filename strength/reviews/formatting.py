"""Reconcile an editor's presentation-only changes against an independently reproduced, signed manuscript."""
from __future__ import annotations
from pathlib import Path
import argparse
import hashlib
import json
import re

from ..formal_private import presentation_key
from ..storage import ROOT,PUBLIC,atomic_bytes,checksum,write_json


def visible(text):
    result=[]
    for tag,value in presentation_key(text):
        if tag=='table':
            # In a table a numerical cell can escape its leading minus in Markdown.
            value=tuple(v[1:] if re.fullmatch(r'\\-\d+(?:\.\d+)?',v) else v for v in value)
        elif tag=='line':
            # Some editors close and reopen bold text around an inline code span.
            # The exact code literal and its position in the paragraph remain required.
            before=None
            while before!=value:
                before=value
                value=re.sub(r'(\*\*[^*\n]*?)\*\*(`[^`\n]+`)\*\*',r'\1\2',value)
        result.append((tag,value))
    return result


def reconcile(baseline,archive,*,save=False):
    registry=PUBLIC/'formal-review-files.json';signed=json.loads(registry.read_bytes());done={}
    for rel,old in signed.items():
        target=ROOT/'Rankings'/rel
        if not target.exists() or checksum(target)==old:continue
        match=Path(baseline)/rel
        if not match.is_file() or checksum(match)!=old:raise ValueError(('reproduce the previously signed review first',rel))
        body=target.read_bytes()
        if visible(match.read_text('utf8'))!=visible(body.decode('utf8')):raise ValueError(('substantive editorial differences require review',rel))
        done[rel]=hashlib.sha256(body).hexdigest()
        if save:atomic_bytes(Path(archive)/rel,body)
    if save:
        write_json(registry,signed|done)
    return done


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=Path);p.add_argument('archive',type=Path);p.add_argument('--record',action='store_true')
    a=p.parse_args();print(json.dumps(reconcile(a.baseline,a.archive,save=a.record),ensure_ascii=False,indent=2))
