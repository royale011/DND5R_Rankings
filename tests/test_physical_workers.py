import ctypes
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

from strength import physical_workers as pw


_THREAD_ENV = (
    'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
    'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS',
)


def _python(code, *args):
    return (sys.executable, '-I', '-S', '-c', code, *args)


_WINDOWS_AFFINITY = '''
import ctypes
from ctypes import wintypes as W
api = ctypes.WinDLL('kernel32', use_last_error=True)
current = api.GetCurrentProcess
current.argtypes = []
current.restype = W.HANDLE
get_mask = api.GetProcessAffinityMask
mask_type = ctypes.c_size_t
get_mask.argtypes = [W.HANDLE, ctypes.POINTER(mask_type), ctypes.POINTER(mask_type)]
get_mask.restype = W.BOOL
mask, system = mask_type(), mask_type()
if not get_mask(current(), ctypes.byref(mask), ctypes.byref(system)):
    raise ctypes.WinError(ctypes.get_last_error())
cpus = [i for i in range(mask.value.bit_length()) if mask.value & (1 << i)]
'''


def _parent_affinity():
    if sys.platform == 'linux':
        return sorted(os.sched_getaffinity(0))
    namespace = {}
    exec(_WINDOWS_AFFINITY, namespace)
    return namespace['cpus']


class TopologyTests(unittest.TestCase):
    def test_irregular_grouping_and_restricted_affinity(self):
        ids = {2: (0, 4), 19: (0, 4), 8: (1, 4), 41: (1, 4),
               3: (0, 5), 77: (0, 5), 99: (3, 0)}
        self.assertEqual(pw._one_per_core({19, 41, 8, 77, 99}, ids), (8, 19, 77, 99))
        with self.assertRaisesRegex(RuntimeError, 'missing physical topology'):
            pw._one_per_core({2, 100}, ids)
        with self.assertRaisesRegex(RuntimeError, 'no CPUs'):
            pw._one_per_core(set(), ids)

    def test_windows_native_records(self):
        # Build bytes independently of the ctypes structure, including padding.
        fmt = '=QI4x16x' if ctypes.sizeof(ctypes.c_void_p) == 8 else '=II16x'
        masks = (3, 12, 48, 192, 768, 3072, 12288, 49152)
        data = struct.pack(fmt, 65535, 3)  # Non-core package record.
        data += b''.join(struct.pack(fmt, mask, 0) for mask in reversed(masks))
        self.assertEqual(pw._windows_cores(data, 65535), tuple(range(0, 16, 2)))
        allowed = sum(1 << cpu for cpu in (1, 3, 4, 5, 15))
        self.assertEqual(pw._windows_cores(data, allowed), (1, 3, 4, 15))
        with self.assertRaisesRegex(RuntimeError, 'does not cover'):
            pw._windows_cores(data, 1 << 20)
        with self.assertRaisesRegex(RuntimeError, 'overlapping'):
            pw._windows_cores(data + struct.pack(fmt, 3, 0), 65535)
        with self.assertRaisesRegex(RuntimeError, 'invalid'):
            pw._windows_cores(data[:-1], 65535)

    def test_invalid_settings(self):
        ok = pw.Job('ok', _python('pass'))
        for workers in (0, -1, True, 1.5, '2'):
            with self.subTest(workers=workers), self.assertRaisesRegex(ValueError, 'workers'):
                pw.run_jobs([ok], workers=workers)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            pw.run_jobs([ok, ok])
        for argv in ([], [''], ['bad\x00arg'], 'not a vector'):
            with self.subTest(argv=argv), self.assertRaisesRegex(ValueError, 'argv'):
                pw.run_jobs([pw.Job('bad', argv)])
        for timeout in (0, -1, True, float('nan'), float('inf')):
            with self.subTest(timeout=timeout), self.assertRaisesRegex(ValueError, 'timeout'):
                pw.run_jobs([pw.Job('bad', ok.argv, timeout=timeout)])


@unittest.skipUnless(sys.platform in ('linux', 'win32'), 'requires Linux or Windows')
class LiveWorkerTests(unittest.TestCase):
    def test_affinity_env_and_cwd(self):
        before = _parent_affinity()
        selected = pw.physical_cpus()[0]
        self.assertIn(selected, before)
        env_before = {key: os.environ.get(key) for key in (*_THREAD_ENV, 'PW_TEST_OVERRIDE')}
        code = 'import json, os, sys\n'
        code += ('cpus = sorted(os.sched_getaffinity(0))\n' if sys.platform == 'linux'
                 else _WINDOWS_AFFINITY)
        code += ('print(json.dumps([cpus, [os.environ.get(k) for k in sys.argv[1:]], '
                 'os.environ.get("PW_TEST_OVERRIDE"), os.getcwd()]))\n')
        # Test the argv process itself and a child it launches, with no pinning in either.
        launcher = ('import subprocess, sys; '
                    'subprocess.run(sys.argv[1:], check=True)')
        probe = _python(code, *_THREAD_ENV)
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / 'caller-owned.txt'
            marker.write_bytes(b'keep')
            jobs = [pw.Job(key, argv, directory, {'OMP_NUM_THREADS': '99', 'PW_TEST_OVERRIDE': 'yes'})
                    for key, argv in [('direct', probe), ('descendant', _python(launcher, *probe))]]
            results = pw.run_jobs(jobs, workers=1)
            for result in results:
                self.assertIsNone(result.error, (result.error, result.stderr))
                self.assertEqual(result.exitcode, 0)
                self.assertEqual(result.cpu, selected)
                cpus, values, override, cwd = json.loads(result.stdout)
                self.assertEqual(cpus, [selected])
                self.assertEqual(values, ['1'] * len(_THREAD_ENV))
                self.assertEqual(override, 'yes')
                self.assertTrue(os.path.samefile(cwd, directory))
            self.assertEqual(marker.read_bytes(), b'keep')
        self.assertEqual(_parent_affinity(), before)
        self.assertEqual({key: os.environ.get(key) for key in env_before}, env_before)

    def test_oversubscription(self):
        with self.assertRaisesRegex(ValueError, 'exceeds'):
            pw.run_jobs([pw.Job('oversubscribed', _python('pass'))],
                        workers=len(pw.physical_cpus()) + 1)

    def test_independent_exact_outputs_and_nonzero(self):
        count = min(2, len(pw.physical_cpus()))
        code = ('import sys; sys.stdout.buffer.write(sys.argv[1].encode("ascii")); '
                'sys.stderr.buffer.write(sys.argv[2].encode("ascii")); sys.exit(int(sys.argv[3]))')
        jobs = [pw.Job(str(i), _python(code, f'job {i} & |', f'err-{i}', '7' if i == 1 else '0'))
                for i in range(4)]
        results = pw.run_jobs(jobs, workers=count)
        self.assertEqual([r.key for r in results], [j.key for j in jobs])
        self.assertEqual(len({r.cpu for r in results[:count]}), count)
        for i, result in enumerate(results):
            self.assertEqual(result.stdout, f'job {i} & |'.encode('ascii'))
            self.assertEqual(result.stderr, f'err-{i}'.encode('ascii'))
            self.assertEqual(result.exitcode, 7 if i == 1 else 0)
            self.assertEqual(result.error is not None, i == 1)
            self.assertFalse(result.stdout_truncated or result.stderr_truncated or result.timed_out)

    def test_bounded_capture_and_failed_launch(self):
        code = ('import sys; n = int(sys.argv[1]); '
                'sys.stdout.buffer.write(b"a" * n); sys.stderr.buffer.write(b"b" * n)')
        with tempfile.TemporaryDirectory() as directory:
            jobs = [pw.Job('large', _python(code, str(pw.OUTPUT_LIMIT + 10000))),
                    pw.Job('missing', (str(Path(directory) / 'no-such-executable'),))]
            large, missing = pw.run_jobs(jobs, workers=1)
        self.assertIsNone(large.error, (large.error, large.stderr[-100:]))
        self.assertEqual(large.stdout, b'a' * pw.OUTPUT_LIMIT)
        self.assertEqual(large.stderr, b'b' * pw.OUTPUT_LIMIT)
        self.assertTrue(large.stdout_truncated and large.stderr_truncated)
        self.assertIsNone(missing.exitcode)
        self.assertIn('FileNotFoundError', missing.error)

    @unittest.skipUnless(sys.platform == 'linux', 'checks Linux subreaping of a new session')
    def test_timeout_reaps_detached_descendant(self):
        child = ('import os, sys, time; from pathlib import Path; '
                 'Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(30)')
        leader = ('import subprocess, sys, time; '
                  'subprocess.Popen(sys.argv[1:], start_new_session=True); time.sleep(30)')
        with tempfile.TemporaryDirectory() as directory:
            pidfile = Path(directory) / 'pid'
            result, followup = pw.run_jobs([
                pw.Job('timeout', _python(leader, *_python(child, str(pidfile))), timeout=2),
                pw.Job('next', _python('print("next")')),
            ], workers=1)
            self.assertTrue(result.timed_out, (result.error, result.stderr))
            self.assertIn('timed out', result.error)
            self.assertFalse(Path('/proc', pidfile.read_text()).exists())
            self.assertEqual(followup.cpu, result.cpu)
            self.assertIsNone(followup.error, followup.stderr)
            self.assertEqual(followup.stdout.splitlines(), [b'next'])


if __name__ == '__main__':
    unittest.main()
