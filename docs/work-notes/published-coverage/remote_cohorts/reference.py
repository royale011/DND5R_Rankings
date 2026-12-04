"""Independently reconstruct and price the original card on Windows with the certified C++ job encoder."""
import argparse
import gzip
import json
from pathlib import Path
import sqlite3
import time

from broker import Prices, canon, digest, readonly
from capsule import native, prepare
from dpr.resource_matrix import engine, model
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.retained_support import REGISTRY, registered, witnesses
from native_jobs.encoding import for_jobs, verified_backend
from official_damage_barbs_actions import patched
from official_damage_barbs_alias import SameDice
from official_damage_barbs_full import funded_scopes
from official_damage_barbs_reserved import portfolio
from official_damage_barbs_run import Store
from official_dpr_paladin_effects import certified
from official_dpr_party_policies import paired_capture


def original_card(card, checked_dice=None):
    started = time.perf_counter()
    cpu = time.process_time()
    cls,lv,ln,option,who = (card[k] for k in ("cls","lv","lane","option","who"))
    spec = next((s for s in catalog() if s.key == who),None)
    ports = portfolio(who,lv,measure.make_portfolios(cls,lv,spec,option,native(cls,lv)))
    existing = registered(REGISTRY.stat().st_mtime_ns).get((cls,lv),{}) if REGISTRY.is_file() else {}
    for lane in model.LANES:
        marks = existing.get((who,option,lane))
        if marks:
            ports[lane] = [*ports[lane],*witnesses(cls,lv,lane,ports[lane],marks)]
    scope = funded_scopes(preparation(cls,lv,spec,option),cls,lv,spec,option)
    chain = Prices(card)
    store = Store.__new__(Store)
    store.db = sqlite3.connect(":memory:")
    store.db.execute("CREATE TABLE dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
    extra = [readonly(checked_dice)] if checked_dice is not None else []
    store.priors = [store.db,*extra,*chain.ordinary]
    store.pre_guard = chain.guarded
    store.values, store.alias_stream = {}, None
    def no_roll(jobs,samples,seed):
        raise ValueError(("real missing dice in warm reference",len(jobs),samples,seed))
    store.stream = no_roll
    if chain.aliases_allowed:
        store.alias_stream = store.stream = SameDice(store,no_roll)
    def solve():
        return engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ports,lanes=[ln],party=True,
                                        simulation=store,deployments=scope)[2][ln]
    module = verified_backend()
    if module is None:
        raise ValueError("the local certified C++ encoder is required for this timing comparison")
    try:
        with for_jobs(module),certified(cls),patched(cls,lv,card["own"],card["fee"],True):
            with paired_capture() as receipts:
                amended = solve()
            evidence = receipts[ln]
            baseline = solve() if evidence["changed"] else amended
    finally:
        store.close()
    result = {"value":baseline,"retained":evidence["lost"],"amended":amended if evidence["changed"] else None}
    return {"cpu":time.process_time()-cpu,"wall":time.perf_counter()-started,"card_h":card["hash"],
            "sha256":digest(canon(result)), "native":str(module.__file__)},result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("input",type=Path)
    ap.add_argument("receipt",type=Path)
    a = ap.parse_args()
    card = json.loads(gzip.decompress(a.input.read_bytes()))
    info,_ = original_card(card)
    a.receipt.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(info,ensure_ascii=False))
