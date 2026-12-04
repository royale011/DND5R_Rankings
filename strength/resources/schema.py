"""Storage contract for source-qualified choices, rule operands and fixed sheets."""
from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import json
from urllib.parse import quote

VERSION = 1
ACTORS = ("actor", "target", "ally", "deployment", "object", "environment")
SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE publication (source TEXT PRIMARY KEY, category TEXT NOT NULL, title TEXT NOT NULL,
    native INTEGER NOT NULL CHECK(native IN (0,1))) WITHOUT ROWID;
CREATE TABLE input_file (path TEXT PRIMARY KEY, sha256 TEXT NOT NULL, git_revision TEXT, origin TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE resource (id TEXT PRIMARY KEY, kind TEXT NOT NULL, source TEXT NOT NULL REFERENCES publication,
    name TEXT NOT NULL, qualifier TEXT NOT NULL, layer TEXT NOT NULL CHECK(layer IN ('choice','rule','availability','derived')),
    owner TEXT NOT NULL, activity TEXT NOT NULL, locator TEXT NOT NULL, hash TEXT NOT NULL,
    file TEXT NOT NULL REFERENCES input_file, pointer TEXT NOT NULL, page TEXT, flags TEXT NOT NULL) WITHOUT ROWID;
CREATE INDEX resource_source_kind ON resource(source,kind);
CREATE INDEX resource_hd ON resource(hash);
CREATE TABLE alias (alias TEXT NOT NULL, id TEXT NOT NULL REFERENCES resource, reason TEXT NOT NULL,
   PRIMARY KEY (alias,id,reason)) WITHOUT ROWID;
CREATE TABLE alias_evidence (id TEXT NOT NULL REFERENCES resource, alias TEXT NOT NULL, file TEXT NOT NULL REFERENCES input_file,
    pointer TEXT NOT NULL, PRIMARY KEY(id,alias,file,pointer)) WITHOUT ROWID;
CREATE TABLE attestation (id TEXT NOT NULL REFERENCES resource, file TEXT NOT NULL REFERENCES input_file, pointer TEXT NOT NULL,
   hash TEXT NOT NULL, PRIMARY KEY(id,file,pointer)) WITHOUT ROWID;
CREATE TABLE dependency (source_id TEXT NOT NULL REFERENCES resource, target_id TEXT NOT NULL REFERENCES resource,
   relation TEXT NOT NULL, pointer TEXT NOT NULL, PRIMARY KEY(source_id,target_id,relation,pointer)) WITHOUT ROWID;
CREATE INDEX dependency_reverse ON dependency(target_id,relation);
CREATE TABLE unresolved_reference (source_id TEXT NOT NULL REFERENCES resource, relation TEXT NOT NULL, reference TEXT NOT NULL,
   pointer TEXT NOT NULL, PRIMARY KEY(source_id,relation,reference,pointer)) WITHOUT ROWID;
CREATE TABLE selector (id TEXT PRIMARY KEY, resource_id TEXT NOT NULL REFERENCES resource, kind TEXT NOT NULL, policy TEXT NOT NULL,
   gate TEXT NOT NULL, expression TEXT NOT NULL, pointer TEXT NOT NULL) WITHOUT ROWID;
CREATE INDEX selector_resource ON selector(resource_id);
CREATE TABLE budget (id TEXT PRIMARY KEY, resource_id TEXT NOT NULL REFERENCES resource, period TEXT, payment TEXT NOT NULL,
   exclusivity TEXT, condition TEXT NOT NULL, pointer TEXT NOT NULL) WITHOUT ROWID;
CREATE INDEX budget_resource ON budget(resource_id);
CREATE TABLE career (identity TEXT PRIMARY KEY, class_name TEXT NOT NULL, name TEXT NOT NULL, base_source TEXT NOT NULL,
  origin TEXT NOT NULL, limit_level INTEGER NOT NULL CHECK(limit_level BETWEEN 1 AND 20),
  object_id TEXT REFERENCES resource, family TEXT NOT NULL, scope_status TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE shelf (identity TEXT NOT NULL REFERENCES career, variant TEXT NOT NULL, source TEXT NOT NULL REFERENCES publication,
   permission TEXT NOT NULL, PRIMARY KEY(identity,variant,source,permission)) WITHOUT ROWID;
CREATE TABLE feature_gate (identity TEXT NOT NULL REFERENCES career, level INTEGER NOT NULL, resource_id TEXT NOT NULL REFERENCES resource,
   condition TEXT NOT NULL, PRIMARY KEY(identity,level,resource_id,condition)) WITHOUT ROWID;
CREATE INDEX gate_resource ON feature_gate(resource_id);
CREATE TABLE spell_owner (id TEXT NOT NULL REFERENCES resource, class_name TEXT NOT NULL, source TEXT NOT NULL,
   basis TEXT NOT NULL, PRIMARY KEY(id,class_name,source,basis)) WITHOUT ROWID;
CREATE TABLE spell_print (name TEXT PRIMARY KEY, id TEXT NOT NULL REFERENCES resource, rank INTEGER NOT NULL CHECK(rank BETWEEN 0 AND 9)) WITHOUT ROWID;
CREATE TABLE career_spell (identity TEXT NOT NULL REFERENCES career, variant TEXT NOT NULL, id TEXT NOT NULL REFERENCES resource,
    permission TEXT NOT NULL, unlock_level INTEGER, condition TEXT NOT NULL,
    PRIMARY KEY(identity,variant,id,permission,condition)) WITHOUT ROWID;
CREATE TABLE shard (kind TEXT NOT NULL, part TEXT NOT NULL, filename TEXT NOT NULL, PRIMARY KEY(kind,part)) WITHOUT ROWID;
CREATE TABLE rank_exclusion (identity TEXT PRIMARY KEY, reason TEXT NOT NULL) WITHOUT ROWID;
"""
RULE_SCHEMA = """
CREATE TABLE coordinate (resource_id TEXT NOT NULL, axis TEXT NOT NULL,
 layer TEXT NOT NULL CHECK(layer IN ('choice','rule','availability','derived')),
 owner TEXT NOT NULL CHECK(owner IN ('actor','target','ally','deployment','object','environment')),
 numerator INTEGER NOT NULL, denominator INTEGER NOT NULL CHECK(denominator>0), literal TEXT NOT NULL, unit TEXT NOT NULL,
 pointer TEXT NOT NULL, basis TEXT NOT NULL, PRIMARY KEY(resource_id,axis,owner,pointer)) WITHOUT ROWID;
CREATE TABLE formula (resource_id TEXT NOT NULL, axis TEXT NOT NULL, owner TEXT NOT NULL,
 expression TEXT NOT NULL, inputs TEXT NOT NULL, unit TEXT NOT NULL, pointer TEXT NOT NULL,
 PRIMARY KEY(resource_id,axis,owner,pointer)) WITHOUT ROWID;
"""

PROFILE_SCHEMA = """
CREATE TABLE state_set (digest TEXT PRIMARY KEY, payload BLOB NOT NULL) WITHOUT ROWID;
CREATE TABLE local_state (n INTEGER PRIMARY KEY, hash TEXT NOT NULL UNIQUE REFERENCES state_set);
CREATE TABLE local_resource (n INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE);
CREATE TABLE local_relation (n INTEGER PRIMARY KEY, state TEXT NOT NULL UNIQUE);
CREATE TABLE state_member (resource INTEGER NOT NULL REFERENCES local_resource, relation INTEGER NOT NULL REFERENCES local_relation,
 state INTEGER NOT NULL REFERENCES local_state, PRIMARY KEY(resource,relation,state)) WITHOUT ROWID;
CREATE TABLE profile (n INTEGER PRIMARY KEY,identity TEXT NOT NULL, variant TEXT NOT NULL, level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 20),
 profile TEXT NOT NULL, state_hash TEXT NOT NULL REFERENCES state_set, provenance TEXT NOT NULL,
 UNIQUE(identity,variant,level,profile));
CREATE TABLE local_mass(n INTEGER PRIMARY KEY,literal TEXT NOT NULL UNIQUE);
CREATE TABLE incidence(n INTEGER NOT NULL REFERENCES profile,window INTEGER NOT NULL,stock INTEGER NOT NULL,
 candidate INTEGER NOT NULL,member INTEGER NOT NULL,mass INTEGER NOT NULL REFERENCES local_mass,
 PRIMARY KEY(n,window,stock,candidate,member)) WITHOUT ROWID;
CREATE VIEW configuration AS SELECT p.identity,p.variant,p.level,p.profile,i.window,i.stock,i.candidate,i.member,m.literal AS admitted_mass
 FROM incidence i JOIN profile p ON p.n=i.n JOIN local_mass m ON m.n=i.mass;
CREATE INDEX profile_state ON profile(state_hash);
"""

def pack(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),allow_nan=False)

def digest(data):
    return sha256(data if isinstance(data,bytes) else pack(data).encode("utf8")).hexdigest()

def resource_id(kind,source,name,qualifier=""):
    """Stable through repagination. The source and feature's full owner are constituents."""
    return "/".join(["r1",*(quote(str(x),safe="") for x in (kind,source,name)),
                     *([quote(qualifier,safe="")] if qualifier else [])])

def normal(name):
    return " ".join(str(name).replace("’","'").replace("–","-").casefold().split())

def coordinates_row(rid,axis,val,unit,pointer,layer="rule",owner="actor",basis="printed"):
    if isinstance(val,bool) or not isinstance(val,(int,float,str)):
        raise TypeError(f"not a scalar: {val!r}")
    frac=Fraction(str(val))
    return (rid,axis,layer,owner,frac.numerator,frac.denominator,str(val),unit,pointer,basis)
