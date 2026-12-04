"""Validate the publication gates, numeric layers, profile referential integrity and file manifest."""
from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import zlib

from .catalog import Catalog
from .schema import digest,VERSION

def verify(output_dir:Path):
    folder=Path(output_dir)
    manifest=json.loads((folder/"resource-manifest.json").read_bytes())
    if manifest["schema"]!=VERSION:raise ValueError("unsupported resource schema")
    for fn,h in manifest["files"].items():
        if digest((folder/fn).read_bytes())!=h:raise ValueError(("resource file checksum",fn))
    with Catalog(folder) as db:
        if db.conn.execute("PRAGMA foreign_key_check").fetchone():raise ValueError("broken resource foreign key")
        ids={r[0] for r in db.conn.execute("SELECT id FROM resource")}
        for src in ("KPCatMouse","KibbleInventor","LifeBetweenSinAndGrace"):
            if db.conn.execute("SELECT 1 FROM publication WHERE source=?",(src,)).fetchone():raise ValueError(("unlicensed community source",src))
        for n in ("Banner of Command","Banner of Life","Dauntless Standard","Everlasting Banner"):
            obj=db.find(n,"item","KibblesWarlordPlayerPack")
            if len(obj)!=1 or not db.coordinates(obj[0]["id"]):raise ValueError(("316 numerical rule missing",n))
        for kind,part,_ in db.conn.execute("SELECT * FROM shard"):
            c=db._part(kind,part)
            if c.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError(("SQLite integrity",kind,part))
            if kind=="rules":
                if c.execute("SELECT 1 FROM coordinate WHERE layer='choice' AND (axis LIKE '%damage%' OR axis LIKE '%AC%' OR axis LIKE '%HP%') LIMIT 1").fetchone():raise ValueError(("outcome treated as freely selectable",part))
                if any(r[0] not in ids for r in c.execute("SELECT DISTINCT resource_id FROM coordinate UNION SELECT DISTINCT resource_id FROM formula")):raise ValueError(("unindexed rule",part))
                if c.execute("SELECT 1 FROM coordinate WHERE unit='' OR literal='' OR denominator<=0 LIMIT 1").fetchone():raise ValueError(("invalid numerical unit",part))
            elif kind=="profiles":
                if c.execute("PRAGMA foreign_key_check").fetchone():raise ValueError(("invalid fixed sheet",part))
                for h,payload in c.execute("SELECT digest,payload FROM state_set"):
                    raw=zlib.decompress(payload)
                    if digest(raw)!=h:raise ValueError(("fixed selection hash",part,h))
                    state=json.loads(raw)
                    if set(state)&{"rank","score","damage","ac","hp","dpr","dc"}:raise ValueError(("outcome in choice layer",h))
                    for st,items in state["selection"].items():
                        if any(i not in ids for i in items):raise ValueError(("unregistered selection",st,h))
                missing=c.execute("SELECT 1 FROM configuration t LEFT JOIN profile p USING(identity,variant,level,profile) WHERE p.profile IS NULL LIMIT 1").fetchone()
                if missing:raise ValueError(("orphan configuration",part))
                if manifest.get('profile_input_source')=='rules':
                    from .cold_cards import in_public_scope
                    from .sources import projects
                    lv=int(part);source_careers=projects()[0]
                    qualified={k for k,v in db.publication_status.items() if v=='included'}
                    if not qualified or not qualified.issubset(source_careers):raise ValueError('missing reviewed roster or printed source in this edition')
                    expected={k for k in qualified if lv<=source_careers[k].limit}
                    measured={r[0] for r in c.execute("select distinct identity from profile where variant='same' and identity not in ('EldritchKnight','ValorTurret')")}
                    if expected!=measured:raise ValueError(('missing or extraneous fresh career',lv,sorted(expected^measured)))
                    # A menu alternative shares its choice's probability with all
                    # its siblings. Count candidate mass once, before summing.
                    invalid=c.execute("""with draws as (select p.identity,p.variant,i.window,i.stock,i.candidate,m.literal
                      from incidence i join profile p on p.n=i.n join local_mass m on m.n=i.mass
                      group by p.identity,p.variant,i.window,i.stock,i.candidate,m.literal)
                      select identity,variant,window,stock,candidate%2 from draws group by identity,variant,window,stock,candidate%2
                      having abs(sum(cast(literal as real))-1.0)>0.00000001 limit 1""").fetchone()
                    if invalid:raise ValueError(('incomplete configuration distribution',lv,tuple(invalid)))
        if len(db.find("Mind Sliver","spell"))<2:raise ValueError("same-name spell versions collapsed")
        slots=db.find("Point buy","abilityInput","MODEL");cs=db.coordinates(slots[0]["id"])
        if not any(r["unit"]=="point" and r["numerator"]==27 for r in cs):raise ValueError("point-buy budget missing")
        if db.conn.execute("SELECT COUNT(*) FROM career WHERE identity='ValorTurret'").fetchone()[0]!=1:raise ValueError("reference build missing")
        # All role-resource relations use exactly one source identity, no rank bins.
        return {"verified":True,"sources":manifest["sources"],"files":len(manifest["files"]),"counts":manifest["counts"]}
