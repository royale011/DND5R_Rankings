"""Locate the exact predecessor even after the new edition takes its public filenames."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from official_damage_atomic import replace
from official_damage_export import HERE, ROOT


MANIFEST_SHA='81a1a2e8d1391cc33d0d2661cdee5bcd74be0c8d2008610299d1ada2cfda3cde'
LEGACY=ROOT/'tmp/published-coverage/parity/previous'
ARCHIVE=HERE/'release-2026-12-01-predecessor.zip'
LOCAL=ROOT/'tmp/published-coverage/official-scc-dpr/verified-parent'


@lru_cache(256)
def _digest(path,size,mtime,ctime):
    with path.open('rb') as source:return hashlib.file_digest(source,'sha256').hexdigest()


def verified(path,expected):
    if not path.is_file():return False
    st=path.stat()
    return _digest(path,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==expected


@lru_cache(1)
def _manifest():
    doc=json.loads(asset('dpr-run.json').read_text('utf8'))
    if (doc['rules'],doc['dice'])!=('52ca0263c602ca2e','0cd4cb57a7bde991'):
        raise ValueError('前版规则与骰核不符')
    return doc


def asset(name):
    if not name or Path(name).name!=name or '/' in name or '\\' in name:raise ValueError(('前版文件名',name))
    expected=MANIFEST_SHA if name=='dpr-run.json' else _manifest()['sha256'][name]
    for directory in (LEGACY,HERE,LOCAL):
        p=directory/name
        if verified(p,expected):return p
    if ARCHIVE.is_file():
        with ZipFile(ARCHIVE) as z:
            for entry in z.infolist():
                if entry.is_dir() or PurePosixPath(entry.filename).name!=name:continue
                LOCAL.mkdir(parents=True,exist_ok=True)
                with z.open(entry) as source,NamedTemporaryFile(dir=LOCAL,delete=False) as target:
                    tmp=Path(target.name);shutil.copyfileobj(source,target,1024*1024)
                try:
                    if not verified(tmp,expected):continue
                    replace(tmp,LOCAL/name)
                    return LOCAL/name
                finally:tmp.unlink(missing_ok=True)
    raise FileNotFoundError(f'找不到散列为 {expected} 的前版 {name}，需要对应的前版归档。')
