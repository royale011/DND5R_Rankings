"""Optional local C++ encoding of the existing physical job keys, with the standard-library fallback."""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import sysconfig
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "job_json.cpp"
WORK = HERE.parents[3] / "tmp/published-coverage/native-jobs"
PROOF = HERE.parent / "official-dpr-job-encoding-bench.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@cache
def binary():
    abi = sys.implementation.cache_tag + "-" + sysconfig.get_platform()
    return WORK / abi / digest(SOURCE) / ("_dprpack" + sysconfig.get_config_var("EXT_SUFFIX"))


def build():
    target = binary()
    if target.is_file():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    compiler = shutil.which("g++" if os.name == "nt" else "c++")
    if compiler is None:
        raise RuntimeError("A local C++17 compiler is needed to build the optional job encoder")
    flags = [compiler, "-std=c++17", "-O3", "-shared", "-I" + sysconfig.get_path("include")]
    libraries = []
    if os.name == "nt":
        flags += ["-static", "-Wl,--no-insert-timestamp"]
        libraries = [str(Path(sys.base_prefix) / "libs" / f"python{sys.version_info.major}{sys.version_info.minor}.lib")]
    else:
        flags += ["-fPIC"]
        if sys.platform == "darwin":
            flags += ["-undefined", "dynamic_lookup"]
    with TemporaryDirectory(dir=target.parent) as tmp:
        built = Path(tmp) / target.name
        subprocess.run([*flags, str(SOURCE), *libraries, "-o", str(built)], check=True)
        if not target.is_file():
            os.replace(built, target)
    return target


def load_extension(path):
    spec = importlib.util.spec_from_file_location("_dprpack", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class JobJSON:
    def __init__(self, module, verify=False, record_use=False):
        self.module = module
        self.verify = verify
        self.checked = 0
        self.record_use = record_use

    def __getattr__(self, name):
        return getattr(json, name)

    def dumps(self, value, *, sort_keys=False, separators=None, ensure_ascii=True, **kwargs):
        if (sort_keys and ensure_ascii and separators == (",", ":") and not kwargs
                and type(value) is dict and "target" in value and "turns" in value):
            result = self.module.dumps(value)
            if result is not NotImplemented:
                if self.verify:
                    if result != json.dumps(value, sort_keys=True, separators=(",", ":")):
                        raise ValueError("C++ changed a physical job's canonical JSON")
                    self.checked += 1
                if self.record_use:
                    self.record_use = False
                    record_first_use(result)
                return result
        return json.dumps(value, sort_keys=sort_keys, separators=separators, ensure_ascii=ensure_ascii, **kwargs)


def record_first_use(encoded):
    marker = binary().parent / "first-production.json"
    if marker.exists():
        return
    try:
        with marker.open('x', encoding='utf8') as f:
            json.dump({'utc':datetime.now(timezone.utc).isoformat(), 'pid':os.getpid(),
                       'job_sha256':hashlib.sha256(encoded.encode('ascii')).hexdigest()}, f)
    except OSError:
        pass  # Saving this optional timing receipt never changes a batch result.


@cache
def verified_backend():
    if sys.implementation.name != 'cpython' or not SOURCE.is_file() or not PROOF.is_file():
        return None
    target = binary()
    receipt = target.parent / "enabled.json"
    if not receipt.is_file() or not target.is_file():
        return None
    try:
        signed = json.loads(receipt.read_bytes())
        if signed != {"source": digest(SOURCE), "binary": digest(target), "evidence": digest(PROOF)}:
            return None
        return load_extension(target)
    except (ImportError, OSError, ValueError):
        return None


@contextmanager
def for_jobs(module=None, *, verify=False):
    """Change only the four physical job producers in this worker, for this call."""
    live = module is None
    if live:
        module = verified_backend()
    if module is None:
        yield None
        return
    from dpr.resource_matrix import engine
    from dpr.resource_matrix.subclasses import measure, party_model, team_opportunity

    encoder = JobJSON(module, verify, record_use=live)
    targets = [m for m in (engine, measure, party_model, team_opportunity) if getattr(m, "json", None) is json]
    try:
        for m in targets:
            m.json = encoder
        yield encoder
    finally:
        for m in targets:
            m.json = json
