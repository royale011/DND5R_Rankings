"""A closed experimental packet. Preserve ordered, distinct RNG states on every job."""

import ctypes as C
import json, os, shutil, sys, subprocess, hashlib, struct
from pathlib import Path
from array import array

HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, what):
    if not ok:
        raise ValueError(what)


def prepare(work):
    # Build a *new* kernel in a private working directory; keep history immutable.
    check(sys.byteorder == "little" and array("I").itemsize == 4, "word layout")
    check(
        sha((HERE / "cases.json").read_bytes())
        == "fb6600f08dc1715102c742a4a74a3d70bec6f329cae69d39a54f9afb52154ce2",
        "unreviewed inputs",
    )
    orig = HERE / "local_dice"
    p = json.loads((HERE / "prior.json").read_bytes())
    for name, expected in p["priorSources"].items():
        if name != "fixtures.json.gz":
            check(
                Path(name).name == name and sha((orig / name).read_bytes()) == expected,
                "adapter changed",
            )
    d = work / "pilot"
    shutil.copytree(orig, d)
    base = (d / "roll_shared.h").read_bytes()
    check(
        sha(base) == "f461cd61cf53260af77557497bd25dcba99635399c4c7a125570977a37605c3c",
        "wrong template",
    )
    anchor = b"        u32 react=j[8]"
    check(base.count(anchor) == 1, "unknown reaction")
    variant = base.replace(anchor, (HERE / "ice.inc").read_bytes() + b"\n" + anchor)
    (d / "roll_shared.h").write_bytes(variant)
    sys.path.insert(0, str(work))
    from pilot import plan
    from pilot.opencl import Runtime
    from pilot.gpu import Session

    return plan, Runtime, Session, sha(variant + b"\n" + (d / "roll.cl").read_bytes())


class CPU:
    def __init__(self, work, n):
        self.work = work
        self.n = n
        check(1 <= n <= 16, "physical limit")
        exe = work / ("dice.dll" if os.name == "nt" else "dice.so")
        self.compiler = shutil.which("g++")
        self.flags = [
            "-O3",
            "-std=c++17",
            "-pthread",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-fno-fast-math",
            "-ffp-contract=off",
            "-shared",
        ]
        self.flags += (
            ["-static-libgcc", "-static-libstdc++"] if os.name == "nt" else ["-fPIC"]
        )
        subprocess.run(
            [
                self.compiler,
                *self.flags,
                "-I",
                str(work / "pilot"),
                str(HERE / "dice_cpu.cpp"),
                "-o",
                str(exe),
            ],
            check=True,
            timeout=60,
        )
        self.library = C.CDLL(str(exe))
        p = C.c_void_p
        w = C.c_size_t
        for name, ret, args in [
            ("team_create", p, [C.c_int]),
            ("team_close", None, [p]),
            ("team_run", C.c_int, [p, p, w, p, w]),
            ("starts", None, [C.c_uint32, C.c_uint32, C.c_uint32, p]),
        ]:
            fn = getattr(self.library, name)
            fn.argtypes = args
            fn.restype = ret
        self.team = self.library.team_create(n)
        check(self.team, "no CPU team")

    def execute(self, data):
        n = struct.unpack_from("<I", data, 4)[0] // 16 * 15
        out = C.create_string_buffer(n * 8)
        check(
            self.library.team_run(self.team, data, len(data) // 4, out, n),
            "invalid integer packet",
        )
        return out.raw

    def close(self):
        if self.team:
            self.library.team_close(self.team)
            self.team = None
        if os.name == "nt":
            import _ctypes

            _ctypes.FreeLibrary(self.library._handle)


def ice_packet(plan, cpu, jobs, n, seed):
    check(n == 8192 and jobs, "outside attack experiment")
    # Reuse only the save compiler. A temporary empty first turn prevents
    # mistaking this for an isolated, analytically evaluated save.
    saves = []
    for j in jobs:
        check(
            set(j) <= {"salt", "boon", "luck", "turns", "target"}
            and not j.get("boon")
            and not j.get("luck"),
            "uncovered actor",
        )
        [[attack, save]] = j["turns"]
        check(
            attack
            == dict(
                kind="attack",
                dice=[[1, 10, 1]],
                bonus=7,
                edge=True,
                castSpell="Ice Knife",
                flat=0,
            ),
            "different attack",
        )
        target = j["target"]
        check(
            target["ac"] == 15
            and target["hp"] == 71
            and target["count"] == save["targets"] in (1, 3)
            and target["saves"]["dex"] == 2,
            "different target",
        )
        check(
            set(save)
            <= {
                "castSpell",
                "kind",
                "stat",
                "dc",
                "targets",
                "half",
                "dice",
                "scc",
                "teamSaveDisadvMask",
            }
            and save["castSpell"] == "Ice Knife"
            and save["kind"] == "save"
            and save["dice"] == [[4, 6, 1]]
            and save["stat"] == "dex"
            and not save["half"],
            "different secondary",
        )
        saves.append(dict(j, turns=[[], [save]]))
    body = plan.emit(saves, n, seed)
    v = array("I", body)
    pos = 5 + sum(v[1:4])
    offset = v[3] // 3
    dice = array(
        "I",
        (x for d in (1, 2) for triple in plan.walker(((d, 10, 1),)) for x in triple),
    )
    check(len(dice) == (11 + 21) * 3, "unexpected dice pool")
    v[pos:pos] = dice
    v[3] += len(dice)
    pos += len(dice)
    starts = {}
    for i, j in enumerate(jobs):
        base = 5 + 16 * i
        v[base + 2] = 1
        v[base + 4] = v[base + 5]
        v[base + 14] = offset + 1
        v[base + 15] = offset + 11
        tag = (j["salt"], j["target"]["count"])
        if tag not in starts:
            data = (C.c_uint32 * 256)()
            cpu.library.starts(seed, *tag, data)
            starts[tag] = array("I", data)
        check(v[base + 13] == 256, "wrong block width")
        at = pos + 4 * v[base + 12] + 3
        v[at : at + 4 * 256 : 4] = starts[tag]
    return v.tobytes()


def encode(plan, cpu, cases, names):
    group = [cases[name] for name in names]
    check(len({(v["trials"], v["seed"]) for v in group}) == 1, "different RNG schedule")
    n = group[0]["trials"]
    seed = group[0]["seed"]
    jobs = [j for v in group for j in v["jobs"]]
    if names[0] in ("ticket1", "new0", "new1"):
        frame = ice_packet(plan, cpu, jobs, n, seed)
    else:
        frame = plan.emit(jobs, n, seed)
    return frame, jobs, n


def verify(plan, cases, names, data, jobs, n):
    check(len(data) == len(jobs) * 120, "truncated")
    rows = plan.results(data, jobs, n)
    at = 0
    for key in names:
        part = cases[key]
        width = len(part["jobs"])
        check(
            json.dumps(rows[at : at + width], separators=(",", ":"), allow_nan=False)
            == json.dumps(part["values"], separators=(",", ":"), allow_nan=False),
            "unrounded results changed " + key,
        )
        at += width
    check(at == len(jobs), "job order")
