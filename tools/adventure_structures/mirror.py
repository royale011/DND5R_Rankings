"""Optional mirror for immutable public result blocks, disabled by default.

One local writer per directory. The local copy remains authoritative. No
credentials, service discovery, upload of existing trees or background daemon.
Callers explicitly choose each public blob. The application retains ownership
of a pending ticket and the blob until a round-trip check succeeds.
"""

from __future__ import annotations

import hashlib
import http.client
import os
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import BoundedSemaphore, Lock
from urllib.parse import urlsplit


def key(data):
    return hashlib.sha256(data).hexdigest()


def validate(k):
    if not re.fullmatch(r"[0-9a-f]{64}", k):
        raise ValueError("invalid object key")
    return k


class Endpoint:
    """PUT/GET transport. Configure an existing HTTPS service or loopback tunnel."""

    def __init__(self, url, timeout=15):
        u = urlsplit(url)
        if (
            not u.hostname
            or u.username is not None
            or u.password is not None
            or u.query
            or u.fragment
            or u.scheme not in ("https", "http")
            or u.scheme == "http"
            and u.hostname not in ("127.0.0.1", "::1")
            or ".." in u.path
            or not re.fullmatch(r"/[A-Za-z0-9_./-]*|", u.path)
        ):
            raise ValueError("expected HTTPS or a loopback tunnel")
        self.server = u
        self.timeout = timeout

    def _call(self, k, data, limit):
        u = self.server
        impl = (
            http.client.HTTPSConnection
            if u.scheme == "https"
            else http.client.HTTPConnection
        )
        connection = impl(u.hostname, u.port, timeout=self.timeout)
        try:
            connection.request(
                "GET" if data is None else "PUT",
                u.path.rstrip("/") + "/" + validate(k),
                body=data,
            )
            response = connection.getresponse()
            if response.status not in ((200,) if data is None else (200, 201, 204)):
                raise OSError(f"object store returned {response.status}")
            if data is None:
                return response.read(limit + 1)
        finally:
            connection.close()

    def put(self, k, data):
        self._call(k, data, 0)

    def get(self, k, limit):
        return self._call(k, None, limit)


class Mirror:
    def __init__(
        self, folder, endpoint=None, *, limit=64 << 20, reserve=300 << 30, concurrency=2
    ):
        if not 1 <= concurrency <= 4 or limit <= 0 or reserve < 0:
            raise ValueError("invalid budget")
        self.root = Path(folder)
        self.root.mkdir(parents=True, exist_ok=True)
        self.endpoint = endpoint
        self.reserve = reserve
        self.limit = limit
        self.gate = BoundedSemaphore(concurrency)
        self.pool = ThreadPoolExecutor(concurrency)
        self.write = Lock()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.pool.shutdown(wait=True)

    def _store(self, name, body):
        dest = self.root / name
        with self.write:
            if dest.exists():
                if (
                    dest.is_symlink()
                    or dest.stat().st_size != len(body)
                    or dest.read_bytes() != body
                ):
                    raise ValueError("conflicting blob")
                return dest
            if shutil.disk_usage(self.root).free - len(body) < self.reserve:
                raise OSError("insufficient local reserve")
            tmp = None
            try:
                with tempfile.NamedTemporaryFile(dir=self.root, delete=False) as f:
                    tmp = Path(f.name)
                    f.write(body)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, dest)
                if os.name == "posix":
                    fd = os.open(self.root, os.O_DIRECTORY | os.O_RDONLY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
            finally:
                if tmp:
                    tmp.unlink(missing_ok=True)
        return dest

    def _submit(self, work, k):
        if self.endpoint is None or not self.gate.acquire(blocking=False):
            return None
        try:
            job = self.pool.submit(work, validate(k))
        except BaseException:
            self.gate.release()
            raise
        job.add_done_callback(lambda _: self.gate.release())
        return job

    def pending(self):
        return sorted(
            validate(p.stem)
            for p in self.root.glob("*.pending")
            if p.is_file() and not p.is_symlink()
        )

    def save(self, body):
        if type(body) is not bytes or len(body) > self.limit:
            raise ValueError("invalid blob")
        k = key(body)
        self._store(k + ".vec", body)
        if self.endpoint is None:
            return k, None
        self._store(k + ".pending", b"")
        return k, self.retry(k)

    def local(self, k):
        path = self.root / (validate(k) + ".vec")
        if path.is_symlink() or path.stat().st_size > self.limit:
            raise ValueError("unsupported blob")
        blob = path.read_bytes()
        if key(blob) != k:
            raise ValueError("corrupted local blob")
        return blob

    def _upload(self, k):
        data = self.local(k)
        self.endpoint.put(k, data)
        if self.endpoint.get(k, self.limit) != data:
            raise ValueError("remote verification failed")
        (self.root / (k + ".pending")).unlink(missing_ok=True)
        return k

    def retry(self, k):
        if not (self.root / (validate(k) + ".pending")).is_file():
            raise ValueError("no upload ticket")
        return self._submit(self._upload, k)

    def _download(self, k):
        blob = self.endpoint.get(k, self.limit)
        if len(blob) > self.limit or key(blob) != k:
            raise ValueError("unverified download")
        return self._store(k + ".vec", blob)

    def prefetch(self, k):
        # None is never a score or a claim of equality. Fall back to the
        # verified local input, reschedule a miss, or recompute independently.
        if (self.root / (validate(k) + ".vec")).exists():
            return None
        return self._submit(self._download, k)
