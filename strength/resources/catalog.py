"""Public, read-only lookup of source rules, eligible shelves and purchased choices."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sqlite3
import zlib
from functools import lru_cache
from .schema import digest

from .schema import normal

def readonly(path):
    conn=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn

@lru_cache(maxsize=256)
def _checked_file(path,size,modified,expected):
    if digest(Path(path).read_bytes())!=expected:raise RuntimeError(f"resource shard differs from the selected manifest: {Path(path).name}")

class Catalog:
    def __init__(self, output_dir, *, include_historical=False):
        self.directory=Path(output_dir)
        manifest=self.directory/"resource-manifest.json"
        self.manifest_bytes=manifest.read_bytes()
        self.expected=json.loads(self.manifest_bytes)["files"]
        self.conn=self._open("resource-index.sqlite3")
        self.files={}
        self.include_historical=include_historical
        scope=self.directory/"public-scope.csv"
        self.publication_status={}
        if scope.is_file():
            with scope.open(encoding="utf-8-sig",newline="") as fp:
                self.publication_status={r["identity"]:r["status"] for r in csv.DictReader(fp)}

    def admitted_identity(self,identity):
        """The two fully modelled build references are controls, outside the public population count."""
        return (self.include_historical or not self.publication_status or identity in ("EldritchKnight","ValorTurret")
                or self.publication_status.get(identity)=="included")

    def _open(self,filename):
        p=self.directory/filename
        before=p.stat()
        _checked_file(str(p.resolve()),before.st_size,before.st_mtime_ns,self.expected[filename])
        db=readonly(p)
        after=p.stat()
        if before.st_ino!=after.st_ino or before.st_mtime_ns!=after.st_mtime_ns or (self.directory/"resource-manifest.json").read_bytes()!=self.manifest_bytes:
            db.close()
            raise RuntimeError("resource generation changed during open; reopen Catalog")
        return db

    def __enter__(self):
        return self

    def __exit__(self,*_):
        self.close()

    def close(self):
        for shard in self.files.values():shard.close()
        self.conn.close()

    def _part(self,kind,part):
        key=(kind,part)
        if key not in self.files:
            row=self.conn.execute("SELECT filename FROM shard WHERE kind=? AND part=?",key).fetchone()
            if row is None:return None
            from .overlay import NAME,open_level
            self.files[key]=open_level(self,row[0],int(part)) if kind=='profiles' and NAME in self.expected else self._open(row[0])
        return self.files[key]

    def get(self, rid):
        row=self.conn.execute("SELECT * FROM resource WHERE id=?",(rid,)).fetchone()
        return dict(row) if row else None

    def provenance(self,rid):
        from .source_attestations import current
        rows=[dict(r) for r in self.conn.execute("""SELECT a.id,a.file,a.pointer,a.hash,
               f.sha256 AS file_sha256,f.git_revision,f.origin FROM attestation a
               JOIN input_file f ON f.path=a.file WHERE a.id=? ORDER BY a.file,a.pointer""",(rid,))]
        return current(rows,include_historical=self.include_historical)

    def find(self,name,kind=None,source=None):
        conditions=["a.alias=?"];values=[normal(name)]
        for key,val in (("kind",kind),("source",source)):
            if val is not None:conditions.append("r."+key+"=?");values.append(val)
        base="SELECT DISTINCT r.* FROM alias a JOIN resource r ON r.id=a.id WHERE "
        return [dict(r) for r in self.conn.execute(base+" AND ".join(conditions)+" ORDER BY r.source,r.kind,r.qualifier,r.id",values)]

    def coordinates(self,rid,layer=None):
        row=self.get(rid)
        if row is None:return []
        part=self._part("rules",row["kind"])
        params=(rid,layer) if layer is not None else (rid,)
        return [dict(r) for r in part.execute("SELECT * FROM coordinate WHERE resource_id=?"+
              (" AND layer=?" if layer is not None else "")+" ORDER BY axis,pointer",params)]

    def rules(self,rid):
        row=self.get(rid)
        if row is None:return None
        part=self._part("rules",row["kind"])
        return {"coordinate":self.coordinates(rid),
                "formula":[dict(r) for r in part.execute("SELECT * FROM formula WHERE resource_id=? ORDER BY axis,pointer",(rid,))],
                **{t:[dict(r) for r in self.conn.execute(f"SELECT * FROM {t} WHERE resource_id=? ORDER BY id",(rid,))]
                   for t in ("selector","budget")}}

    def dependencies(self,rid,*,reverse=False):
        field="target_id" if reverse else "source_id"
        return [dict(r) for r in self.conn.execute(f"SELECT * FROM dependency WHERE {field}=? ORDER BY relation,source_id,target_id,pointer",(rid,))]

    def effects_of(self,changed_ids,*,include_mentions=False):
        """Return the closure of dependency consumers plus the original IDs."""
        work=list(changed_ids);seen=set(work)
        while work:
            for row in self.dependencies(work.pop(),reverse=True):
                if row["relation"]=="mentions" and not include_mentions:continue
                rid=row["source_id"]
                if rid not in seen:seen.add(rid);work.append(rid)
        return sorted(seen)

    def _career(self,identity,level,variant):
        row=self.conn.execute("SELECT * FROM career WHERE identity=?",(identity,)).fetchone()
        if row is None:raise KeyError(identity)
        if not 1<=level<=row["limit_level"]:raise ValueError(f"{identity} has levels 1–{row['limit_level']}")
        if not self.conn.execute("SELECT 1 FROM shelf WHERE identity=? AND variant=? LIMIT 1",(identity,variant)).fetchone():
            raise ValueError(f"no authorized shelf {variant!r} for {identity}")
        return row

    def shelf(self,identity,level,variant="same"):
        self._career(identity,level,variant)
        q="""SELECT p.*,s.permission FROM shelf s JOIN publication p ON p.source=s.source
             WHERE s.identity=? AND s.variant=? UNION ALL
             SELECT p.*,'official_pool' FROM publication p WHERE p.native=1
             AND NOT EXISTS (SELECT 1 FROM shelf s WHERE s.identity=? AND s.variant=? AND s.source=p.source AND s.permission IN ('full','official_pool'))
             ORDER BY source,permission"""
        return [dict(r) for r in self.conn.execute(q,(identity,variant,identity,variant))]

    def profiles(self,identity,level,variant="same"):
        self._career(identity,level,variant)
        part=self._part("profiles",str(level))
        if part is None:return []
        return [dict(r) for r in part.execute("SELECT profile,state_hash,provenance FROM profile WHERE identity=? AND variant=? AND level=? ORDER BY profile",(identity,variant,level))]

    def profile(self,identity,level,profile,variant="same"):
        self._career(identity,level,variant)
        part=self._part("profiles",str(level))
        if part is None:raise KeyError((identity,level,profile))
        row=part.execute("""SELECT s.payload FROM profile p JOIN state_set s ON p.state_hash=s.digest
            WHERE p.identity=? AND p.variant=? AND p.level=? AND p.profile=?""",(identity,variant,level,profile)).fetchone()
        if row is None:raise KeyError((identity,level,profile))
        return json.loads(zlib.decompress(row[0]))

    def affected_choices(self,rids,*,include_profiles=False,levels=range(1,21)):
        """Return exact fixed-sheet consumers. Ineligible or merely possible purchases are excluded."""
        choices=set(rids);rows=set()
        for lv in levels:
            part=self._part("profiles",str(lv))
            if part is None:continue
            fields="p.identity,p.variant,p.level,t.state"+(",p.profile" if include_profiles else "")
            query=f"""SELECT DISTINCT {fields} FROM local_resource r JOIN state_member m ON r.n=m.resource
                JOIN local_relation t ON t.n=m.relation JOIN local_state s ON s.n=m.state
                JOIN profile p ON p.state_hash=s.hash WHERE r.id=?"""
            for rid in sorted(choices):
                rows.update((rid,*tuple(r)) for r in part.execute(query,(rid,)))
        keys=("id","identity","variant","level","state")+(("profile",) if include_profiles else ())
        return [dict(zip(keys,x)) for x in sorted(rows)]

    def actual_holders(self,rids,*,include_profiles=False,levels=range(1,21)):
        from .interventions import holders
        return [r for r in holders(self,rids,include_profiles=include_profiles,levels=levels) if self.admitted_identity(r["identity"])]

    def observed_users(self,rids,*,levels=range(1,21),owner=None):
        from .interventions import observed
        return [r for r in observed(self,rids,levels=levels,owner=owner) if self.admitted_identity(r["identity"])]

    def eligible_competitors(self,rids,*,levels=range(1,21),variant=None,identities=None,definitions=None):
        from .interventions import competitors
        return competitors(self,rids,levels=levels,variant=variant,identities=identities,definitions=definitions)

    def choices(self,identity,level,variant="same",state=None,profile=None):
        """Conditional eligibility carries its predicate. Owned selections always identify the actual fixed sheet."""
        self._career(identity,level,variant)
        result=[]
        if state in (None,"granted"):
            result.extend({"id":r[0],"state":"granted","level":r[1],"condition":r[2]}
                for r in self.conn.execute("SELECT resource_id,level,condition FROM feature_gate WHERE identity=? AND level<=? ORDER BY level,resource_id",(identity,level)))
        if state in (None,"eligible","conditional"):
            result.extend({"id":r[0],"state":"conditional" if r[3] or r[2] is None else "eligible",
                           "permission":r[1],"level":r[2],"condition":r[3]}
                for r in self.conn.execute("""SELECT id,permission,unlock_level,condition FROM career_spell
                WHERE identity=? AND variant=? AND (unlock_level IS NULL OR unlock_level<=?) ORDER BY id,permission""",(identity,variant,level))
                if state is None or state==("conditional" if r[3] or r[2] is None else "eligible"))
        if state in (None,"available"):
            # Nonspell shelf options remain conditional on the printed per-item
            # selectors and on the character paying acquisition and equipment costs.
            sources={x["source"] for x in self.shelf(identity,level,variant) if x["permission"] in ("full","official_pool")}
            subject=self.conn.execute("SELECT class_name FROM career WHERE identity=?",(identity,)).fetchone()[0]
            opts=self.conn.execute("""SELECT id,kind,source,flags FROM resource WHERE activity='current' AND
                kind IN ('race','subrace','background','feat','item','baseitem','magicvariant','optionalfeature','itemMastery','skill','abilityInput') ORDER BY id""")
            for rid,kind,src,flags in opts:
                if src not in sources:continue
                gate=json.loads(flags)
                if gate.get("minLevel",0)>level or (gate.get("classOnly") and subject not in gate["classOnly"]):continue
                result.append({"id":rid,"state":"available","condition":"printed prerequisites, allocation and acquisition","kind":kind})
        if profile is not None:
            p=self.profile(identity,level,profile,variant)
            for st,rows in p["selection"].items():
                if state is None or state==st:
                    result.extend({"id":rid,"state":st,"profile":profile} for rid in rows)
        elif state in ("learned","known","prepared","equipped","trained","mastered","ritual","once","cantrip","stowed"):
            for p in self.profiles(identity,level,variant):
                s=self.profile(identity,level,p["profile"],variant)
                result.extend({"id":rid,"state":state,"profile":p["profile"]} for rid in s["selection"].get(state,()))
        return result
