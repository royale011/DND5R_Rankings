"""Shared file conventions for immutable SQLite shards and release manifests."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'data' / 'strength'
PRIVATE = ROOT / 'homebrews' / '.strength'
NOTES = ROOT / 'docs' / 'work-notes' / 'published-coverage'


def checksum(path: Path) -> str:
    state = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            state.update(chunk)
    return state.hexdigest()


def copy_snapshot(source: Path, target: Path, expected: str) -> None:
    """Publish an independent, SHA-256 checked copy of an immutable input.

    Permanent hard links prevent Windows Nextcloud placeholder conversion.
    Never write through an existing link or expose an unfinished SQLite file.
    """
    if source.resolve() == target.resolve():
        raise ValueError(('Snapshot cannot replace its source', source))
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and target.stat().st_nlink == 1 and checksum(target) == expected:
        return
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.' + target.name + '-',
                                     suffix='.tmp', delete=False) as stream:
        pending = Path(stream.name)
    try:
        shutil.copyfile(source, pending)
        if checksum(pending) != expected:
            raise ValueError(('Snapshot differs from its expected SHA-256', source))
        os.replace(pending, target)
    finally:
        pending.unlink(missing_ok=True)


def csv_rows(path: Path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', encoding='utf-8-sig', newline='') as stream:
        yield from csv.DictReader(stream)


def read_only(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA query_only=ON')
    return db


def atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.' + path.name + '-', delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(path: Path, obj) -> None:
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n'
    atomic_bytes(path, data.encode('utf8'))


@contextmanager
def new_database(path: Path, schema: str, *, page_size: int | None = None):
    """An interrupted build leaves the preceding shard readable, without a partial transaction."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.' + path.name + '-', delete=False) as stream:
        tmp = Path(stream.name)
    db = sqlite3.connect(tmp)
    try:
        if page_size is not None:
            if page_size not in (512,1024,2048,4096,8192,16384,32768,65536):raise ValueError('Invalid SQLite page size')
            db.execute(f'PRAGMA page_size={page_size}')
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript(schema)
        db.execute('BEGIN')
        yield db
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError(f'Broken references in {path.name}')
        db.commit()
        if db.execute('PRAGMA quick_check').fetchone() != ('ok',):
            raise ValueError(f'Invalid SQLite shard {path.name}')
        db.close()
        os.replace(tmp, path)
    finally:
        db.close()
        tmp.unlink(missing_ok=True)


def current_release(root: Path = PUBLIC) -> Path:
    pointer = json.loads((root / 'current.json').read_text('utf8'))
    name = pointer['release']
    if not isinstance(name,str) or name in ('','.','..') or '/' in name or '\\' in name or Path(name).name != name:
        raise ValueError('Invalid release name')
    folder = root / 'releases' / name
    if checksum(folder / 'release.json') != pointer['manifest_sha256']:
        raise ValueError('The active release manifest has changed')
    return folder
