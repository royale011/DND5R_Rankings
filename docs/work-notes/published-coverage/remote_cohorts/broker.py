"""Local read-only prices for a full-resource cohort. Writes only to an independent staging directory."""
from __future__ import annotations

import argparse
from contextlib import contextmanager,suppress
import gzip
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import time
import zlib

from capsule import PUB, ROOT, prepare
from framing import send, receive
from official_damage import CACHE
from official_damage_barbs_cache_audit import reader
from official_damage_barbs_alias import approved,normalize
from official_damage_barbs_inputs import OLD_DICE, SCRATCH
from official_damage_barbs_kernel import program
from official_damage_barbs_run import Store


def canon(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def card_sha(card):
    # World/condition iteration order affects floating-point aggregation.
    return digest(json.dumps(card,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode())


def readonly(path):
    conn = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=15)
    conn.execute("PRAGMA query_only=ON")
    return conn


def existing(connections, keys):
    missing = dict.fromkeys(keys)
    found = {}
    for conn in connections:
        remaining = list(missing)
        for start in range(0, len(remaining), 500):
            chunk = remaining[start:start+500]
            marks = ",".join("?" for _ in chunk)
            for h,raw in conn.execute(f"SELECT h,v FROM dice WHERE h IN ({marks})",chunk):
                found[h] = json.loads(raw)
                del missing[h]
        if not missing:
            break
    return found


class Prices:
    """Exactly the regular published donor chain, plus guarded donors on verified original jobs."""
    def __init__(self, card, cold_sampler=None):
        cls, level, physics = card["cls"], card["lv"], card["dice"]
        if physics != program()[1]:
            raise ValueError("unknown ordinary physics")
        self.ordinary = []
        self.guarded = []
        self.cold = cold_sampler
        self.aliases_allowed = approved(physics)
        self.alias_hits = 0
        sources = []
        head = SCRATCH / ("dice-"+physics[:16]) / f"{cls}-{level}.sqlite3"
        if head.is_file():
            self.ordinary.append(readonly(head))
            sources.append(head)
        shared = reader(physics,level)
        if shared is not None:
            self.ordinary.append(shared)
            sources.append(SCRATCH / ("shared-dice-"+physics) / f"level-{level}.sqlite3")
        old = CACHE / ("dice-"+OLD_DICE) / f"{cls}-{level}.sqlite3"
        if old.is_file():
            self.ordinary.append(readonly(old))
            sources.append(old)
        self.source_bytes = sum(p.stat().st_size for p in sources)
        kernel = SCRATCH / ("kernel-"+physics[:16])
        text = (kernel / "simulate.mjs").read_text(encoding="utf8")
        guard = "dmg[t]+prior[t]>=hp ||\n         "
        if text.count(guard) == 1:
            for prior in SCRATCH.glob("kernel-*"):
                path = SCRATCH / ("dice-"+prior.name[7:]) / f"{cls}-{level}.sqlite3"
                if prior == kernel or not path.is_file() or not (prior/"simulate.mjs").is_file():
                    continue
                if (prior/"simulate.mjs").read_text(encoding="utf8") != text.replace(guard,""):
                    continue
                if any(not (prior/n).is_file() or (prior/n).read_bytes() != (kernel/n).read_bytes()
                       for n in ("martial.mjs","dunamancy.mjs")):
                    continue
                self.guarded.append(readonly(path))

    def close(self):
        for conn in self.ordinary + self.guarded:
            conn.close()

    def quote(self, keys):
        chain = ([self.cold.db] if self.cold is not None else []) + self.ordinary
        return existing(chain,keys)

    def prove_misses(self, jobs, keys, samples, seed):
        # The code on the authenticated worker is bound by the deployed manifest.
        # Verify the actual row locally before accepting any guard-dependent hit.
        prefix = f"{samples}/{seed}/".encode()
        from missing import encoded
        for h,job in zip(keys, jobs, strict=True):
            raw = encoded(job)
            if hashlib.blake2b(prefix+raw,digest_size=16).digest() != h:
                raise ValueError("hash/physical event disagreement")
        safe = [h for h,job in zip(keys,jobs,strict=True) if Store.untouched_hp(job)]
        found = existing(self.guarded,safe)
        aliases = {}
        if self.aliases_allowed:
            safe_set = set(safe)
            for h,job in zip(keys,jobs,strict=True):
                if h in found or not any(e.get("scc") or e.get("sccBurn") for turn in job["turns"] for e in turn):
                    continue
                normal = normalize(job)
                aliases[h] = (hashlib.blake2b(prefix+encoded(normal),digest_size=16).digest() if normal is not job else h)
            values = self.quote(aliases.values())
            guarded = existing(self.guarded,[a for h,a in aliases.items() if h in safe_set and a not in values])
            for h,a in aliases.items():
                if a in values:
                    found[h] = values[a]
                    self.alias_hits += 1
                elif h in safe_set and a in guarded:
                    found[h] = guarded[a]
                    self.alias_hits += 1
        if len(found) != len(keys) and self.cold is not None:
            cold = {}
            for h,j in zip(keys,jobs,strict=True):
                if h not in found:
                    paid_h = aliases.get(h,h)
                    cold[paid_h] = normalize(j) if paid_h!=h else j
            confirmed = self.cold.resolve(cold,samples,seed)
            with self.cold.db:
                for h in keys:
                    if h not in found:
                        found[h] = confirmed[aliases.get(h,h)]
                        self.cold.put(h,found[h])
        if len(found) != len(keys):
            raise ColdTickets(len(keys)-len(found),len(keys),len(found),samples,seed)
        return [found[key] for key in keys]


class ColdTickets(Exception):
    """The regular queue may continue this lane. This transport never invents missing draws."""


@contextmanager
def child(command,stderr):
    proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,bufsize=1024*1024)
    try:
        yield proc
    finally:
        if proc.poll() is None:proc.kill()
        proc.wait()
        for pipe in (proc.stdin,proc.stdout):
            # On Windows a failed SSH child can leave a buffered write after
            # deadline expiry. Preserve the original protocol exception.
            with suppress(OSError):pipe.close()


class Staging:
    """A local lease/result journal; it never opens a published score database."""
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=30)
        self.db.execute("""CREATE TABLE IF NOT EXISTS leases
            (h TEXT PRIMARY KEY, input_sha TEXT NOT NULL, token TEXT NOT NULL, expires INTEGER NOT NULL,
             payload_sha TEXT, payload BLOB) WITHOUT ROWID""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts
            (h TEXT PRIMARY KEY, meta BLOB NOT NULL) WITHOUT ROWID""")

    def begin(self, card, lifetime=900):
        h, input_sha = card["hash"], card_sha(card)
        now = int(time.time())
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT input_sha,expires,payload_sha FROM leases WHERE h=?", (h,)).fetchone()
            if row and (row[0] != input_sha or row[2] is not None):
                raise ValueError("existing different envelope or a completed lease")
            if row and row[1] > now:
                raise ValueError("another live worker owns this lane")
            token = secrets.token_hex(16)
            self.db.execute("INSERT OR REPLACE INTO leases VALUES (?,?,?,?,NULL,NULL)",
                            (h,input_sha,token,now+lifetime))
        return token,input_sha

    def accept(self, card, outcome, *, code="local-control", oracle=None, accelerator=None):
        expected = {k: card[k] for k in ("hash","rules","dice","policy")}
        if (any(outcome[k] != v for k,v in expected.items()) or outcome.get("type") != "done"
                or outcome.get("code") != code or outcome.get("accelerator") != accelerator):
            raise ValueError("receipt does not belong to this scope")
        payload = outcome["payload"]
        if set(payload) != {"value","retained","amended"} or not isinstance(payload["retained"],list):
            raise ValueError("invalid policy evidence")
        required = {"N","own","base","scarce","rich","withoutAlly","gains","deployments","target","finalists"}
        for result in (payload["value"],payload["amended"]):
            if result is not None and not required <= result.keys():
                raise ValueError("incomplete score result")
        if payload["amended"] is not None:
            for view in ("N","own"):
                for field in ("pct","attributed"):
                    if payload["value"][view][field] != payload["amended"][view][field]:
                        raise ValueError("a party-only correction changed a personal projection")
        value_sha = digest(canon(payload))
        if value_sha != outcome["sha256"] or oracle is not None and value_sha != oracle:
            raise ValueError("returned value differs from its certified projection")
        h = card["hash"]
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT input_sha,token,expires,payload_sha FROM leases WHERE h=?", (h,)).fetchone()
            if not row or row[0] != card_sha(card) or row[0] != outcome["input_sha"] or row[1] != outcome["lease"]:
                raise ValueError("unknown or replaced lease")
            if row[3] is not None:
                if row[3] != value_sha:
                    raise ValueError("conflicting second delivery")
                return False
            if row[2] < time.time():
                raise ValueError("expired lease")
            raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
            self.db.execute("UPDATE leases SET payload_sha=?,payload=? WHERE h=?", (value_sha,zlib.compress(raw,3),h))
            metadata={k:v for k,v in outcome.items() if k!="payload"}
            self.db.execute("INSERT INTO receipts VALUES (?,?)",(h,zlib.compress(canon(metadata),3)))
        return True

    def release(self, card, token):
        with self.db:
            self.db.execute("DELETE FROM leases WHERE h=? AND token=? AND payload_sha IS NULL",(card["hash"],token))


def replay(command, card, journal, *, code="local-control", oracle=None, stderr=None, started=None,cold_sampler=None,lifetime=900,accelerator=None):
    start = started if started is not None else time.perf_counter()
    host_cpu = time.process_time()
    token,input_sha = journal.begin(card,lifetime=lifetime)
    source = Prices(card,cold_sampler)
    stats = {"requests":0,"queried":0,"returned_physical_events":0,"query_cpu":0.,"query_wall":0.,"frames":[],
             "sent_bytes":0,"received_bytes":0,"initial_frame":0,"local_donor_db_bytes":source.source_bytes}
    try:
        with child(command,stderr) as proc:
            try:
                stats["initial_frame"] = send(proc.stdin, {"type":"start","lease":token,"input_sha":input_sha,"code":code,"accelerator":accelerator,"card":card})
                stats["sent_bytes"] = stats["initial_frame"]
                while True:
                    frame, size = receive(proc.stdout)
                    stats["received_bytes"] += size
                    if frame["type"] == "done":
                        break
                    if frame["type"] != "price" or not isinstance(frame["h"],list) or len(frame["h"]) > 1000000:
                        raise ValueError("unexpected price request")
                    seed = card["sample"][2]
                    if (frame["n"],frame["seed"]) not in ((256,seed),(2048,seed^142173),(8192,seed^142173)):
                        raise ValueError(("unregistered draw",frame["n"],frame["seed"]))
                    keys = [bytes.fromhex(h) for h in frame["h"]]
                    if any(len(h) != 16 for h in keys) or len(set(keys)) != len(keys):
                        raise ValueError("malformed or duplicated job key")
                    stats["requests"] += 1
                    stats["queried"] += len(keys)
                    cpu, wall = time.process_time(), time.perf_counter()
                    values = source.quote(keys)
                    stats["query_cpu"] += time.process_time()-cpu
                    stats["query_wall"] += time.perf_counter()-wall
                    missing = [i for i,k in enumerate(keys) if k not in values]
                    stats["frames"].append({"draws":frame["n"],"seed":frame["seed"],"tickets":len(keys),
                                            "missing_at_regular_lookup":len(missing),"ordered_keys":digest(b"".join(keys))})
                    stats["sent_bytes"] += send(proc.stdin, {"type":"prices","values":[values.get(k) for k in keys],"missing":missing})
                    if missing:
                        jobs,size = receive(proc.stdout)
                        stats["received_bytes"] += size
                        if jobs.get("type") != "uncached" or len(jobs["rows"]) != len(missing):
                            raise ValueError("missing physical events")
                        final = source.prove_misses(jobs["rows"],[keys[i] for i in missing],frame["n"],frame["seed"])
                        stats["returned_physical_events"] += len(final)
                        stats["sent_bytes"] += send(proc.stdin, {"type":"resolved","values":final})
                if proc.wait(timeout=15) or not journal.accept(card, frame, code=code, oracle=oracle, accelerator=accelerator):
                    raise ValueError("worker failed, or result was already staged")
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
    except BaseException:
        journal.release(card,token)
        raise
    finally:
        stats["alias_hits"] = source.alias_hits
        source.close()
    stats.update(host_cpu=time.process_time()-host_cpu, elapsed=time.perf_counter()-start,accelerator=accelerator,
                 answer=frame["sha256"], worker=frame["timing"])
    return stats,frame


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Replay a warm official lane into a separate scratch lease journal")
    ap.add_argument("card", type=Path)
    ap.add_argument("journal", type=Path)
    ap.add_argument("--solver-root", type=Path, default=ROOT)
    ap.add_argument("--oracle", help="canonical answer SHA256 from a previous independently signed control")
    a = ap.parse_args()
    c = json.loads(gzip.decompress(a.card.read_bytes()))
    store = Staging(a.journal)
    manifest = a.solver_root / "cohort-manifest.json"
    code = digest(manifest.read_bytes()) if manifest.is_file() else "local-control"
    script = a.solver_root / "docs/work-notes/published-coverage/remote_cohorts/worker.py"
    cmd = [sys.executable, "-I","-B","-S","-X","utf8",str(script),str(a.solver_root)]
    try:
        print(json.dumps(replay(cmd,c,store,code=code,oracle=a.oracle)[0],ensure_ascii=False))
    finally:
        store.db.close()
