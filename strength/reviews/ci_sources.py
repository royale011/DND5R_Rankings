"""Fetch only commit and tree objects for source citations in a disposable CI checkout."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess

from ..formal_assessments import notes
from ..release import hydrate
from ..storage import PUBLIC, ROOT
from .source_links import PublicationLinks


def cited_modules(links, references, pages, origins):
    """Include separately authored citations, even if absent from a review's introductory sources."""
    wanted=set()
    for key,path in pages.items():
        sources=[*references[key]['sources'],origins.get(key,'')]
        body=(links.root/path).read_text('utf8')
        for sub in links.modules.values():
            if any(s.startswith(sub.path+'/') for s in sources) or (
                    'https://github.com/'+sub.repo+'/blob/'+sub.commit+'/' in body):
                wanted.add(sub.path)
    return [links.modules[k] for k in sorted(wanted)]


def fetch_tree(root, sub, *, remote=None):
    """Never change an existing source checkout. CI starts with empty gitlink directories."""
    root=Path(root).resolve(); path=root/sub.path
    if path.resolve()!=path or not path.is_relative_to(root) or path==root:
        raise ValueError(('unexpected CI submodule path',sub.path))
    cmd=['git','-C',str(path)]
    if path.is_dir() and any(path.iterdir()):
        # A developer may run the check locally with a populated source checkout.
        # Inspect its pinned tree without moving HEAD, the index, any files or its remotes.
        if not (path/'.git').exists():
            raise ValueError(('will not initialise a populated directory',path))
        subprocess.run([*cmd,'cat-file','-e',sub.commit+'^{tree}'],check=True)
        return 'existing'
    path.mkdir(parents=True,exist_ok=True)
    subprocess.run([*cmd,'init','--quiet'],check=True)
    url='https://github.com/'+sub.repo+'.git' if remote is None else remote
    subprocess.run([*cmd,'remote','add','origin',url],check=True)
    client=[*cmd,'-c','credential.helper=','-c','protocol.version=2']
    # Git otherwise warns and falls back to fetching *all* blobs if a mirror lacks filtering.
    probe=subprocess.run([*client,'ls-remote','origin','HEAD'],check=True,stdout=subprocess.DEVNULL,
                         stderr=subprocess.PIPE,env={**os.environ,'GIT_TRACE_PACKET':'1'})
    if not any(b'filter' in caps.split() for caps in re.findall(rb'< fetch=([^\r\n]+)',probe.stderr)):
        raise ValueError(('source server does not support a tree-only fetch; no blobs downloaded',sub.repo))
    subprocess.run([*client,'fetch','--quiet',
                    '--no-recurse-submodules','--no-tags','--depth=1','--filter=blob:none','origin',sub.commit],
                   check=True)
    subprocess.run([*cmd,'cat-file','-e',sub.commit+'^{tree}'],check=True)
    return 'tree only'


def main():
    folder=hydrate(patterns=('resource-manifest.json','resource-index.sqlite3'))
    links=PublicationLinks.from_release(folder)
    pages=json.loads((PUBLIC/'formal-publication.json').read_bytes())['verified_files']
    modules=cited_modules(links,notes(),pages,links.origins)
    for sub in modules:
        print(sub.path,sub.commit,fetch_tree(ROOT,sub),flush=True)
    print(f'{len(modules)} cited source trees checked')


if __name__=='__main__':
    main()
