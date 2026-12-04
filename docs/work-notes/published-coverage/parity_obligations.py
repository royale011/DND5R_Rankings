"""Enumerate the legal level, setting and confirmation coordinates independent of job completion."""
from collections import defaultdict
from functools import cache
from pathlib import Path
from library import HERE,CORE,read
from prepare import readzip
import json
from library import TMP


def verify_source_parent(document,manifest):
    common="f756531312ea179d91"
    if document.get("parentEngine")==common:return
    predecessors={TMP/"parity-residual/affected.json":TMP/"specialist-actions/affected.json",
                  TMP/"parity-residual/final/affected.json":TMP/"parity-residual/affected.json"}
    parent=predecessors.get(manifest.resolve())
    if parent:
        earlier=json.loads(parent.read_text("utf8"))
        if earlier.get("engine") and document.get("parent")==earlier["engine"]:
            verify_source_parent(earlier,parent);return
    raise ValueError(("unmatched parent of the action replay",manifest))


def source_manifest(directory):
    return directory/("final/affected.json" if directory.name=="parity-residual" else "affected.json")


def has_residual_rules(manifest):
    return manifest.resolve().is_relative_to((TMP/"parity-residual").resolve())


@cache
def expected(root,group):
    local=defaultdict(set)
    parents={r["受评身份与真实书架"]:r["使用同书目的本职对照"] for r in read(HERE/"matched-books.csv")}
    for r in read(HERE/"setting-shares.csv.gz"):
        if float(r["场景内采用率"])<=0:continue
        k=r["人物"];lv=int(r["等级"]);env=r["环境"]
        local[lv,env].update((k,k+" [关联出版物]"))
        if group=="shelves":
            local[lv,env].update(parents[alt] for alt in (k,k+" [关联出版物]") if alt in parents)
    jobs=set();controls={"Ref",*CORE}
    for lv in range(1,21):
        actors=set(readzip(root/group/f"level-{lv}.json.gz")["families"])-controls
        settings=["standard"]
        if group!="selective":
            settings.extend(env for (l,env),allowed in local.items() if lv==l and actors&allowed)
        for env in settings:
            modes=["day0","day1","field0"]
            if group!="selective" and env=="standard":modes+=["harm0","harm1"]
            jobs.update((env,mode,lv) for mode in modes)
    return jobs


def label(root,group):
    marker=root/group/"batches/resolved/coverage.json"
    if not marker.is_file():raise ValueError(("source corrections must be reconciled",group,marker))
    return "resolved"
