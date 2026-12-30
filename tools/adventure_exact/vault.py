"""Local immutable, byte-checked slabs. One writer, bounded memory, no eviction of prior releases.

A block carries only exact bytes. Identity, case keys and signed source bindings live in
the manifest. Unfinished jobs can reuse verified blocks but cannot publish a manifest.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode

GIB = 1 << 30
RESERVE = 300 * GIB
SLACK = 16 * GIB
BLOCK = 8 << 20
VERSION = "adventure-exact-v1"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class NoRoom(RuntimeError):
    pass


def check(free, amount, keep=RESERVE):
    require(type(free) is int and type(amount) is int and min(free, amount, keep) >= 0, "bad size")
    if free - amount < keep:
        raise NoRoom("insufficient space for the next whole block")


def bytes_used(root):
    return sum(f.stat().st_blocks * 512 for f in root.rglob("*") if f.is_file())


def codec(raw, level=1):
    require(0 < len(raw) <= BLOCK and level in (1, 3, 9), "bounded block required")
    body = subprocess.run(
        ["zstd", "-q", "--single-thread", f"-{level}", "-c"],
        input=raw,
        stdout=subprocess.PIPE,
        check=True,
    ).stdout
    return b"Z" + body if len(body) < len(raw) else b"R" + raw


def unpack(body, expected):
    require(0 < len(body) <= BLOCK + 1 and 0 < expected <= BLOCK, "invalid block length")
    if body[0:1] == b"R":
        return body[1:]
    require(body[0:1] == b"Z", "unrecognized storage")
    with subprocess.Popen(
        ["zstd", "-q", "-d", "-c", "--single-thread", "-M16MB"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as job:
        data, _unused = job.communicate(body[1:])
        require(job.returncode == 0 and len(data) == expected, "wrong decompressed length")
    return data


def require_key(key):
    require(
        type(key) == str and len(key) == 64 and set(key) <= set("0123456789abcdef"), "invalid key"
    )


class Store:
    def __init__(self, path, *, quota=None, volume=None, temporary=False):
        self.root = Path(path).resolve()
        from strength.storage import ROOT

        require(not self.root.is_relative_to(ROOT.resolve()), "use storage outside the project")
        self.volume = Path.home().resolve() if volume is None else Path(volume).resolve()
        self.quota = quota
        self.scratch = temporary
        self.lock = None
        self.used = None
        self.installed = 0
        self.hit = 0

    def space(self, incoming):
        # Check the actual storage device even when generating the block on tmpfs.
        fixed = shutil.disk_usage(self.volume).free
        check(fixed, incoming, RESERVE + SLACK)
        where = self.root if self.root.exists() else self.root.parent
        same = where.stat().st_dev == self.volume.stat().st_dev
        if not same:
            require(
                self.scratch and where.resolve().is_relative_to(Path("/tmp").resolve()),
                "wrong filesystem",
            )
            check(shutil.disk_usage(where).free, incoming, 8 * GIB)
        if self.used is not None and self.quota is not None:
            check(self.quota - self.used, incoming, 0)

    def __enter__(self):
        import fcntl

        require(
            self.root.parent.is_dir() and (self.quota is None or self.quota > 0) and not self.lock,
            "invalid ledger",
        )
        self.space(16384)
        self.root.mkdir(mode=0o700, exist_ok=True)
        file = self.root / ".writer"
        require(not file.is_symlink(), "linked lock")
        handle = file.open("a+b")
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.used = bytes_used(self.root)
            if self.quota is not None and self.used > self.quota:
                raise NoRoom("existing objects exceed quota")
        except BaseException:
            handle.close()
            raise
        self.lock = handle
        return self

    def __exit__(self, *args):
        self.lock.close()
        self.lock = None

    def _install(self, folder, key, body):
        require(self.lock and 0 < len(body) <= BLOCK + 1, "one active writer per store")
        require_key(key)
        target = self.root / folder / key[:2] / key
        require(target.resolve() == target, "no linked objects")
        if target.exists():
            require(
                target.is_file()
                and target.stat().st_size == len(body)
                and target.read_bytes() == body,
                "existing block changed",
            )
            self.hit += 1
            return
        # Include filesystem block rounding and directory metadata in the budget.
        upper = ((len(body) + 4095) // 4096) * 4096 + 16384
        self.space(upper)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=target.parent, prefix=".stage-", delete=False
        ) as stage:
            tmp = Path(stage.name)
            try:
                stage.write(body)
                stage.flush()
                os.fsync(stage.fileno())
                require(tmp.read_bytes() == body, "short write")
                os.link(tmp, target)
                self.used += target.stat().st_blocks * 512
                self.installed += 1
            finally:
                tmp.unlink(missing_ok=True)
        fd = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        self.space(0)

    def get(self, item):
        key, stored, original, length = item
        require_key(key)
        require_key(original)
        path = self.root / "block" / key[:2] / key
        require(
            path.resolve() == path and path.stat().st_size == stored <= BLOCK + 1, "missing data"
        )
        body = path.read_bytes()
        require(sha(body) == key, "block digest drift")
        raw = unpack(body, length)
        require(len(raw) == length and sha(raw) == original, "lossy archive")
        return raw

    def save(self, handle, context, level=1):
        require(bool(context) and type(context) == dict, "missing epoch")
        total = 0
        chunks = []
        h = hashlib.sha256()
        while block := handle.read(BLOCK):
            blob = codec(block, level)
            item = [sha(blob), len(blob), sha(block), len(block)]
            self._install("block", item[0], blob)
            require(self.get(item) == block, "different reconstruction")
            chunks.append(item)
            h.update(block)
            total += len(block)
        require(chunks, "empty archive")
        desc = {
            "format": VERSION,
            "codec": level,
            "context": context,
            "blocks": chunks,
            "size": total,
            "digest": h.hexdigest(),
        }
        raw = encode(desc)
        tag = sha(raw)
        self._install("manifest", tag, raw)
        return tag, desc

    def read(self, tag, context):
        require_key(tag)
        src = self.root / "manifest" / tag[:2] / tag
        require(src.resolve() == src and src.stat().st_size <= BLOCK, "invalid manifest")
        raw = src.read_bytes()
        require(sha(raw) == tag, "manifest drift")
        data = json.loads(raw)
        require(
            data["format"] == VERSION and data["context"] == context and data["blocks"],
            "unverified binding",
        )
        h = hashlib.sha256()
        total = 0
        for item in data["blocks"]:
            block = self.get(item)
            h.update(block)
            total += len(block)
            yield block
        require(total == data["size"] and h.hexdigest() == data["digest"], "incomplete object")

    def restore(self, tag, context, destination):
        """No partial readback is installed, and an existing vector is never replaced."""
        require(
            self.lock and not destination.exists() and destination.parent.is_dir(),
            "fresh file required",
        )
        external = destination.parent.stat().st_dev != self.root.stat().st_dev
        require(
            not external
            or (self.scratch and destination.resolve().is_relative_to(Path("/tmp").resolve())),
            "use the checked volume",
        )
        require(not destination.resolve().is_relative_to(self.root), "keep scratch separate")
        with tempfile.NamedTemporaryFile(mode="wb", dir=destination.parent, delete=False) as stage:
            temp = Path(stage.name)
            try:
                for block in self.read(tag, context):
                    self.space(len(block) + 16384)
                    if external:
                        check(
                            shutil.disk_usage(destination.parent).free, len(block) + 16384, 8 * GIB
                        )
                    stage.write(block)
                    stage.flush()
                os.fsync(stage.fileno())
                os.link(temp, destination)
            finally:
                temp.unlink(missing_ok=True)
