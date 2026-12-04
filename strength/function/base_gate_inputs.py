"""Read the signed thirteen common opponents without waiting for unrelated damage cells."""
from collections import defaultdict
import json
import math
from pathlib import Path

from dpr.resource_matrix.model import CN,LANES
from strength.damage.store import digest
from .core import CORE,rows,sha


RECEIPT="damage-13-base-ready.json"
PERSONAL="damage-13-base-personal.csv.gz"
FIXED="damage-13-base-fixed.csv.gz"


def read(root,edition):
    root=Path(root)
    note=json.loads((root/RECEIPT).read_bytes())
    if (not note.get("complete") or set(note["base_classes"])!=set(CORE) or note["edition"]!=edition or
            note["rows"]!=1560 or note["actual_levels"]!=20 or not note.get("recomputed_personal_gate_from_each_fixed_choice") or
            note.get("unverified_funding_collisions")!=0):
        raise ValueError("The thirteen ordinary reference seats are not yet certified in the current edition")
    for name in (PERSONAL,FIXED):
        if sha(root/name)!=note["products"][name]["sha256"]:raise ValueError(("signed base source changed",name))
    accepted={};signatures=[]
    for r in rows(root/PERSONAL):
        key=r["identity"],int(r["level"]),r["lane"]
        if key in accepted:raise ValueError(("duplicate base damage cell",key))
        accepted[key]=(float(r["n"]),float(r["own"]))
        signatures.append((*key,r["proof"]))
    expected={(k,lv,lane) for k in CORE for lv in range(1,21) for lane in LANES}
    if set(accepted)!=expected or digest(sorted(signatures))!=note["fixed_input_signature"]:
        raise ValueError("Base damage identities, levels, lanes or source proofs changed")
    choices=defaultdict(list);profiles=set()
    for r in rows(root/FIXED):
        key=r["identity"],int(r["level"]),r["lane"];profile=(*key,r["profile"])
        if profile in profiles or key not in expected:raise ValueError(("unrecognized or duplicate funded profile",profile))
        profiles.add(profile);w=float(r["weight"])
        if w<0 or not math.isfinite(w):raise ValueError(("invalid funded weight",profile,w))
        choices[key].append((w,w*float(r["n"]),w*float(r["own"])))
    if set(choices)!=expected or len(profiles)!=note["fixed"]:raise ValueError("Incomplete fixed loadouts for the ordinary reference classes")
    for key,pos in choices.items():
        if abs(math.fsum(v[0] for v in pos)-1)>1e-10 or tuple(math.fsum(v[j] for v in pos) for j in (1,2))!=accepted[key]:
            raise ValueError(("Weighted normal and own results disagree with the physical proof",key))
    evidence={"base_input_receipt_sha256":sha(root/RECEIPT),"base_fixed_input_signature":note["fixed_input_signature"],
              "base_personal_sha256":note["products"][PERSONAL]["sha256"],"base_fixed_sha256":note["products"][FIXED]["sha256"],
              "base_funded_coordinates":len(profiles),"base_personal_coordinates":len(accepted)}
    return {(k,lv,CN[lane]):v[0]/100 for (k,lv,lane),v in accepted.items()},evidence
