"""Run local argv jobs on distinct physical cores on Linux or Windows."""

from __future__ import annotations

import ctypes
from ctypes import wintypes as W
from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import tempfile
import time


OUTPUT_LIMIT = 64 * 1024  # Per stream; retain the first bytes and drain the rest.
_THREAD_ENV = (
    'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
    'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS',
)
_POLL = 0.01


@dataclass(frozen=True, slots=True)
class Job:
    """A unique string key, argv strings, optional cwd, env overrides and seconds."""

    key: str
    argv: Sequence[str]
    cwd: str | os.PathLike[str] | None = None
    env: Mapping[str, str] | None = None
    timeout: float | None = None


@dataclass(frozen=True, slots=True)
class Result:
    """Raw output prefixes and outcome. Unknown exit codes are None."""

    key: str
    cpu: int | None
    host: str
    elapsed: float
    exitcode: int | None
    stdout: bytes
    stderr: bytes
    stdout_truncated: bool
    stderr_truncated: bool
    timed_out: bool
    error: str | None


def _one_per_core(allowed, core_ids) -> tuple[int, ...]:
    chosen = {}
    for cpu in sorted(allowed):
        if cpu not in core_ids:
            raise RuntimeError(f'missing physical topology for allowed CPU {cpu}')
        chosen.setdefault(core_ids[cpu], cpu)
    if not chosen:
        raise RuntimeError('no CPUs in the current affinity mask')
    return tuple(chosen.values())


class _CoreInfo(ctypes.Structure):
    # The native union is 16 bytes and has the alignment of ULONGLONG.
    _fields_ = [('mask', ctypes.c_size_t), ('relationship', ctypes.c_int32),
                ('data', ctypes.c_uint64 * 2)]


def _windows_cores(data: bytes, allowed: int) -> tuple[int, ...]:
    size = ctypes.sizeof(_CoreInfo)
    if not data or len(data) % size or allowed <= 0:
        raise RuntimeError('invalid Windows processor topology or affinity mask')
    covered = 0
    representatives = []
    for offset in range(0, len(data), size):
        info = _CoreInfo.from_buffer_copy(data, offset)
        if info.relationship != 0:  # RelationProcessorCore
            continue
        if not info.mask or covered & info.mask:
            raise RuntimeError('empty or overlapping Windows physical-core masks')
        covered |= info.mask
        allowed_on_core = info.mask & allowed
        if allowed_on_core:
            representatives.append((allowed_on_core & -allowed_on_core).bit_length() - 1)
    if allowed & ~covered:
        raise RuntimeError('Windows processor topology does not cover the process affinity mask')
    return tuple(sorted(representatives))


def _win(api, name, result, *args):
    fn = getattr(api, name)
    fn.restype = result
    fn.argtypes = args
    return fn


def _windows_affinity(api) -> int:
    current = _win(api, 'GetCurrentProcess', W.HANDLE)
    mask_type = ctypes.c_size_t
    mask_ptr = ctypes.POINTER(mask_type)
    get_mask = _win(api, 'GetProcessAffinityMask', W.BOOL, W.HANDLE, mask_ptr, mask_ptr)
    process, system = mask_type(), mask_type()
    if not get_mask(current(), ctypes.byref(process), ctypes.byref(system)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not process.value or process.value & ~system.value:
        raise RuntimeError('invalid or unsupported Windows process affinity mask')
    return process.value


def _windows_physical_cpus() -> tuple[int, ...]:
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    groups = _win(api, 'GetActiveProcessorGroupCount', W.WORD)
    count = _win(api, 'GetActiveProcessorCount', W.DWORD, W.WORD)
    if groups() != 1:
        raise RuntimeError('physical CPU discovery requires exactly one Windows processor group')
    if not 0 < count(0) <= ctypes.sizeof(ctypes.c_size_t) * 8:
        raise RuntimeError('Windows active CPUs cannot be represented by a native affinity mask')
    allowed = _windows_affinity(api)
    query = _win(api, 'GetLogicalProcessorInformation', W.BOOL,
                 ctypes.c_void_p, ctypes.POINTER(W.DWORD))
    size = W.DWORD()
    if query(None, ctypes.byref(size)):
        raise RuntimeError('unexpected empty Windows processor topology')
    if ctypes.get_last_error() != 122:  # ERROR_INSUFFICIENT_BUFFER
        raise ctypes.WinError(ctypes.get_last_error())
    buffer = ctypes.create_string_buffer(size.value)
    if not query(buffer, ctypes.byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    return _windows_cores(buffer.raw[:size.value], allowed)


def physical_cpus() -> tuple[int, ...]:
    """Smallest allowed CPU per physical core, ascending. Never falls back.

    On Linux the calling thread's affinity is the allowed mask. On Windows
    discovery uses the process mask and requires a single processor group.
    """
    try:
        if sys.platform == 'win32':
            return _windows_physical_cpus()
        if sys.platform == 'linux':
            allowed = os.sched_getaffinity(0)
            ids = {}
            for cpu in sorted(allowed):
                path = Path(f'/sys/devices/system/cpu/cpu{cpu}/topology')
                package = int((path / 'physical_package_id').read_text(encoding='ascii'))
                core = int((path / 'core_id').read_text(encoding='ascii'))
                if min(package, core) < 0:
                    raise RuntimeError(f'unknown package/core ID for allowed CPU {cpu}')
                ids[cpu] = (package, core)
            return _one_per_core(allowed, ids)
    except (OSError, ValueError) as exc:
        raise RuntimeError(f'physical CPU discovery failed: {exc}') from exc
    raise RuntimeError(f'physical CPU discovery is unsupported on {sys.platform}')


class _BasicLimit(ctypes.Structure):
    _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64),
                ('flags', W.DWORD), ('min_ws', ctypes.c_size_t),
                ('max_ws', ctypes.c_size_t), ('process_limit', W.DWORD),
                ('affinity', ctypes.c_size_t), ('priority', W.DWORD),
                ('scheduling', W.DWORD)]


class _ExtendedLimit(ctypes.Structure):
    _fields_ = [('basic', _BasicLimit), ('io', ctypes.c_uint64 * 6),
                ('memory', ctypes.c_size_t * 4)]


class _Accounting(ctypes.Structure):
    _fields_ = [('times', ctypes.c_int64 * 4), ('faults', W.DWORD),
                ('total', W.DWORD), ('active', W.DWORD), ('terminated', W.DWORD)]


class _WindowsJob:
    def __init__(self, cpu):
        api = ctypes.WinDLL('kernel32', use_last_error=True)
        self._close = _win(api, 'CloseHandle', W.BOOL, W.HANDLE)
        self._open = _win(api, 'OpenProcess', W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
        self._assign = _win(api, 'AssignProcessToJobObject', W.BOOL, W.HANDLE, W.HANDLE)
        self._terminate = _win(api, 'TerminateJobObject', W.BOOL, W.HANDLE, W.UINT)
        self._query = _win(api, 'QueryInformationJobObject', W.BOOL, W.HANDLE,
                           ctypes.c_int, ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD))
        self._peek = _win(api, 'PeekNamedPipe', W.BOOL, W.HANDLE, ctypes.c_void_p,
                          W.DWORD, ctypes.POINTER(W.DWORD), ctypes.POINTER(W.DWORD),
                          ctypes.POINTER(W.DWORD))
        create = _win(api, 'CreateJobObjectW', W.HANDLE, ctypes.c_void_p, W.LPCWSTR)
        configure = _win(api, 'SetInformationJobObject', W.BOOL, W.HANDLE,
                         ctypes.c_int, ctypes.c_void_p, W.DWORD)
        self.handle = create(None, None)  # Unnamed and not inheritable.
        self.terminating = False
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimit()
        limits.basic.flags = 0x2000 | 0x10  # KILL_ON_JOB_CLOSE | AFFINITY; no breakaway.
        limits.basic.affinity = 1 << cpu
        if not configure(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def assign(self, pid):
        process = self._open(0x0100 | 0x0001, False, pid)  # SET_QUOTA | TERMINATE
        if not process:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not self._assign(self.handle, process):
                error = ctypes.WinError(ctypes.get_last_error())
                raise OSError(f'cannot contain wrapper in a Windows Job Object: {error}')
        finally:
            self._close(process)

    def active(self):
        info = _Accounting()
        if not self._query(self.handle, 1, ctypes.byref(info), ctypes.sizeof(info), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return info.active

    def stop(self):
        if not self.terminating and self.active():
            if not self._terminate(self.handle, 1):
                error = ctypes.WinError(ctypes.get_last_error())
                if self.active():
                    raise error
        self.terminating = True

    def wait_empty(self):
        while self.active():
            time.sleep(_POLL)

    def read(self, fd):
        import msvcrt

        available = W.DWORD()
        if not self._peek(msvcrt.get_osfhandle(fd), None, 0, None, ctypes.byref(available), None):
            error = ctypes.get_last_error()
            if error == 109:  # ERROR_BROKEN_PIPE
                return b''
            raise ctypes.WinError(error)
        return os.read(fd, min(65536, available.value)) if available.value else None

    def close(self):
        if self.handle:
            self._close(self.handle)
            self.handle = None


def _pin(cpu):
    if sys.platform == 'linux':
        os.sched_setaffinity(0, {cpu})
        if os.sched_getaffinity(0) != {cpu}:
            raise RuntimeError(f'could not pin wrapper to CPU {cpu}')
    else:
        api = ctypes.WinDLL('kernel32', use_last_error=True)
        current = _win(api, 'GetCurrentProcess', W.HANDLE)
        set_mask = _win(api, 'SetProcessAffinityMask', W.BOOL, W.HANDLE, ctypes.c_size_t)
        if not set_mask(current(), 1 << cpu):
            raise ctypes.WinError(ctypes.get_last_error())
        if _windows_affinity(api) != 1 << cpu:
            raise RuntimeError(f'could not pin wrapper to CPU {cpu}')


_CHILDREN = Path('/proc/thread-self/children')


def _linux_subreaper():
    libc = ctypes.CDLL(None, use_errno=True)
    prctl = libc.prctl
    prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    prctl.restype = ctypes.c_int
    if prctl(36, 1, 0, 0, 0):  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), 'cannot enable Linux child subreaper')
    _CHILDREN.read_bytes()  # Fail before launch if descendant enumeration is unavailable.


def _linux_clean_children():
    # Orphaned descendants, including those in a new session, reparent here.
    # Do not reap between listing and signaling: an exited child's PID stays ours.
    while True:
        try:
            while os.waitpid(-1, os.WNOHANG | 0x40000000)[0]:  # Linux __WALL
                pass
        except ChildProcessError:
            return
        for value in _CHILDREN.read_bytes().split():
            try:
                os.kill(int(value), signal.SIGKILL)
            except ProcessLookupError:
                pass
        time.sleep(_POLL)


def _error(exc):
    return f'{type(exc).__name__}: {exc}'[:4096]


def _wrapper(cpu, config, status):
    # The parent releases this gate only after capture and containment are ready.
    if os.read(0, 1) != b'1':
        return
    code, error = None, None
    reaper = False
    try:
        argv, cwd, overrides = json.loads(Path(config).read_bytes())
        _pin(cpu)
        if sys.platform == 'linux':
            _linux_subreaper()
            reaper = True
        env = os.environ.copy()
        env.update({k.upper() if sys.platform == 'win32' else k: v
                    for k, v in overrides.items()})
        env.update(dict.fromkeys(_THREAD_ENV, '1'))
        if reaper and select.select([0], [], [], 0)[0]:
            return
        child = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                 shell=False, close_fds=True)
        if reaper:
            while child.poll() is None:
                if select.select([0], [], [], _POLL)[0]:
                    child.kill()
                    break
        code = child.wait()
    except Exception as exc:
        error = _error(exc)
    finally:
        if reaper:
            _linux_clean_children()
    Path(status).write_text(json.dumps([code, error]), encoding='ascii')


class _Capture:
    def __init__(self):
        self.prefix = bytearray()
        self.truncated = False
        self.eof = False

    def drain(self, fd, win):
        progress = False
        for _ in range(4):  # Schedule fairly even for jobs with constant output.
            if self.eof:
                break
            try:
                data = win.read(fd) if win else os.read(fd, 65536)
            except BlockingIOError:
                break
            if data is None:
                break
            if not data:
                self.eof = True
                break
            progress = True
            room = OUTPUT_LIMIT - len(self.prefix)
            self.prefix.extend(data[:room])
            self.truncated |= len(data) > room
        return progress


class _Task:
    def __init__(self, job, cpu, directory, index, host):
        self.job, self.cpu, self.host = job, cpu, host
        self.config = directory / f'{index}.config'
        self.status = directory / f'{index}.status'
        self.proc = self.win = self.start_error = self.deadline = None
        self.ready = self.released = self.timed_out = False
        self.out, self.err = _Capture(), _Capture()
        self.started = time.monotonic()

    def start(self):
        try:
            self.config.write_text(json.dumps([self.job.argv, self.job.cwd, self.job.env]),
                                   encoding='ascii')
            if sys.platform == 'win32':
                self.win = _WindowsJob(self.cpu)
            self.proc = subprocess.Popen(
                [sys.executable, '-I', '-S', str(Path(__file__).resolve()), '--worker',
                 str(self.cpu), str(self.config), str(self.status)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                bufsize=0, close_fds=True, shell=False, start_new_session=self.win is None,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if self.win else 0,
            )
            if self.win:
                self.win.assign(self.proc.pid)
            else:
                os.set_blocking(self.proc.stdout.fileno(), False)
                os.set_blocking(self.proc.stderr.fileno(), False)
            self.ready = True
            if self.job.timeout is not None:
                self.deadline = time.monotonic() + self.job.timeout
            if self.proc.stdin.write(b'1') != 1:
                raise OSError('could not release the worker startup gate')
            self.released = True
        except (OSError, ValueError) as exc:
            self.start_error = _error(exc)
            self.stop()

    def drain(self):
        if not self.ready:
            return False
        out = self.out.drain(self.proc.stdout.fileno(), self.win)
        err = self.err.drain(self.proc.stderr.fileno(), self.win)
        return out or err

    def stop(self):
        if self.proc is not None:
            self.proc.stdin.close()
        if self.win:
            self.win.stop()

    def wait(self):
        if self.proc is not None:
            self.proc.wait()
        if self.win:
            self.win.wait_empty()

    def close(self):
        if self.proc is not None:
            for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                stream.close()
        if self.win:
            self.win.close()
        self.config.unlink(missing_ok=True)
        self.status.unlink(missing_ok=True)

    def finish(self):
        self.stop()
        self.wait()
        while self.drain():
            pass
        code, error = None, self.start_error
        safe = not self.released or self.win is not None
        if self.released:
            try:
                code, error = json.loads(self.status.read_bytes())
                safe = True
            except (OSError, ValueError, TypeError):
                if not (self.win and self.timed_out):
                    error = f'wrapper exited without a cleanup report (exit {self.proc.returncode})'
        if self.ready and not (self.out.eof and self.err.eof):
            safe = not self.released or self.win is not None
            error = error or 'output pipe still has a writer after worker exit'
        if self.timed_out:
            error = f'timed out; {error}' if error else 'timed out'
        elif code not in (0, None) and not error:
            error = f'exit status {code}'
        result = Result(self.job.key, self.cpu, self.host, time.monotonic() - self.started,
                        code, bytes(self.out.prefix), bytes(self.err.prefix),
                        self.out.truncated, self.err.truncated, self.timed_out, error)
        return result, safe


def _validate(jobs):
    checked, keys = [], set()
    for job in jobs:
        if not isinstance(job, Job) or not isinstance(job.key, str) or not job.key:
            raise ValueError('jobs must be Job records with nonempty string keys')
        if job.key in keys:
            raise ValueError(f'duplicate job key: {job.key!r}')
        keys.add(job.key)
        if not isinstance(job.argv, Sequence) or isinstance(job.argv, (str, bytes)):
            raise ValueError(f'{job.key!r}: argv must be a sequence of strings')
        argv = tuple(job.argv)
        if not argv or not argv[0] or any(not isinstance(a, str) or '\x00' in a for a in argv):
            raise ValueError(f'{job.key!r}: invalid or empty argv')
        if sys.platform == 'win32' and argv[0].lower().rstrip(' .').endswith(('.bat', '.cmd')):
            raise ValueError(f'{job.key!r}: Windows batch files require a shell')
        cwd = os.fspath(job.cwd) if job.cwd is not None else None
        if cwd is not None and (not isinstance(cwd, str) or not cwd or '\x00' in cwd):
            raise ValueError(f'{job.key!r}: invalid cwd')
        if job.env is not None and not isinstance(job.env, Mapping):
            raise ValueError(f'{job.key!r}: env must be a mapping of strings')
        env = dict(job.env) if job.env is not None else {}
        if any(not isinstance(k, str) or not k or '=' in k or '\x00' in k
               or not isinstance(v, str) or '\x00' in v for k, v in env.items()):
            raise ValueError(f'{job.key!r}: invalid environment override')
        timeout = job.timeout
        if timeout is not None:
            if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
                raise ValueError(f'{job.key!r}: timeout must be positive finite seconds')
            try:
                timeout = float(timeout)
            except OverflowError:
                timeout = math.inf
            if not math.isfinite(timeout) or timeout <= 0:
                raise ValueError(f'{job.key!r}: timeout must be positive finite seconds')
        checked.append(Job(job.key, argv, cwd, env, timeout))
    return checked


def _shutdown(tasks):
    failure = None
    for task in tasks:
        try:
            task.stop()
        except OSError as exc:
            failure = failure or exc
            if task.win:
                task.win.close()  # Kill-on-close fallback; do not resume scheduling.
                task.win = None
    for task in tasks:
        try:
            task.wait()
        finally:
            task.close()
    if failure:
        raise failure


def run_jobs(jobs: Iterable[Job], workers: int | None = None) -> list[Result]:
    """Validate before launch and return results in input order, without retries.

    None uses every available physical core; otherwise use the first `workers`
    representatives. Child stdin is closed and the five thread variables are
    forced to '1' after env overrides. Elapsed includes setup and cleanup;
    timeout is measured from gate release and checked by the polling scheduler.

    For trusted local jobs: normal descendants inherit affinity; Linux jobs
    must not change it. Descendants are cleaned up even after normal argv exit.
    Linux requires a functioning subreaper and procfs; Windows requires job
    assignment (which an enclosing job may deny). Cleanup waits for contained
    processes to exit, so a timeout is not a hard wall-clock return bound.
    External launches, forced supervisor death, and OS failures are outside
    this contract. The parent is never pinned and caller directories are not
    created, removed, or changed by the scheduler.
    """
    if workers is not None and (isinstance(workers, bool) or not isinstance(workers, int)
                                or workers <= 0):
        raise ValueError('workers must be a positive integer or None')
    jobs = _validate(jobs)
    cpus = physical_cpus()
    if workers is not None and workers > len(cpus):
        raise ValueError(f'workers={workers} exceeds {len(cpus)} available physical cores')
    free = deque(cpus[:workers])
    host = socket.gethostname()
    active = {}
    results = {}
    index = 0
    with tempfile.TemporaryDirectory(prefix='physical-workers-') as temp:
        try:
            while active or index < len(jobs):
                while free and index < len(jobs):
                    task = _Task(jobs[index], free.popleft(), Path(temp), index, host)
                    active[index] = task
                    index += 1
                    task.start()
                if not active:
                    # All lanes lost a Linux cleanup acknowledgement. Never reuse them.
                    for i in range(index, len(jobs)):
                        results[i] = Result(jobs[i].key, None, host, 0.0, None, b'', b'',
                                            False, False, False, 'no safely reusable CPU lane')
                    break
                progress = False
                for i, task in list(active.items()):
                    progress |= task.drain()
                    if task.proc is None or task.proc.poll() is not None:
                        results[i], reusable = task.finish()
                        task.close()
                        del active[i]
                        if reusable:
                            free.append(task.cpu)
                        progress = True
                    elif (task.deadline is not None and not task.timed_out
                          and time.monotonic() >= task.deadline):
                        task.timed_out = True
                        task.stop()
                if not progress:
                    time.sleep(_POLL)
        finally:
            _shutdown(list(active.values()))
    return [results[i] for i in range(len(jobs))]


if __name__ == '__main__':
    if len(sys.argv) != 5 or sys.argv[1] != '--worker':
        raise SystemExit('internal worker entry point; import run_jobs instead')
    _wrapper(int(sys.argv[2]), sys.argv[3], sys.argv[4])
