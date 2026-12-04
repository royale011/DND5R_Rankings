"""Public eligibility follows the exact publication, independently of a mirror's directory."""
from __future__ import annotations

import csv
from pathlib import Path


def public_keys(folder:Path):
    file=folder/'public-scope.csv'
    if not file.is_file():raise FileNotFoundError('The public publication roster has not been verified for this edition')
    with file.open(encoding='utf-8-sig',newline='') as fp:
        rows=list(csv.DictReader(fp))
    if not rows or not {'identity','status'}<=set(rows[0]):raise ValueError('Invalid publication scope')
    seen={}
    for r in rows:
        key=r['identity'];status=r['status']
        if key in seen:raise ValueError(('repeated publication identity',key))
        seen[key]=status
    return {k for k,v in seen.items() if v=='included'}


def select(results,folder,*,historical=False):
    if historical:return results
    keep=public_keys(folder)
    return {k:r for k,r in results.items() if r.subject.identity_key in keep}
