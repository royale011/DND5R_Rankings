"""Primary publication inputs and an isolated, scratch-free execution workspace."""
from contextlib import closing
from functools import cache
from pathlib import Path
import csv
import json
import os
import shutil
import sqlite3
import subprocess

from .store import ROOT, digest, file_sha

RULE_ROOTS=("5etools-src","5etools-unearthed-arcana","5etools-homebrew","5etools-cn","DND5e_chm","DND2014_legacy")
PROGRAM_ROOTS=("dpr","strength","tools","docs/work-notes/published-coverage","docs/work-notes/tier-adventure-days",
               "docs/work-notes/functional-pilot","docs/work-notes/base-class-trial","docs/work-notes/official-subclass-trial",
               "docs/work-notes/overall-score-trial")
POLICY_NAMES=(
 "official-barbs-dpr-eligibility.csv.gz","dpr-retained-actions.csv","valda-selective-loadouts.csv","setting-damage-opportunity-priors.csv.gz",
 "warlord-pack-assets.json","warlord-banners.json","warlord_rules.json",
 "source-effects-target-sizes.json","specialist-target-facts.json","parity-forms.json","parity-targets.json",
 "remote_cohorts/choice-order-controls.json",
)


def authored_files(root):
    root=Path(root)
    from .rebuild_code import programs
    doc=programs(root);records=doc["git_files"]
    if len(set(records))!=len(records) or sorted(n for group in doc["groups"].values() for n in group)!=sorted(records):
        raise ValueError("published solver list disagrees with its classified file set")
    for name in records:
        rel=Path(name);p=root/rel
        if rel.is_absolute() or ".." in rel.parts or p.suffix not in (".py",".mjs",".inc") or not p.is_file():
            raise FileNotFoundError(("missing approved DPR algorithm source",p))
        yield p


def selected_controls(root):
    root=Path(root);files=set()
    for f in (root/"strength/damage").glob("*.json"):
        files.add(f.relative_to(root).as_posix())
    for name in POLICY_NAMES:
        f=root/"docs/work-notes/published-coverage"/name
        if f.is_file():files.add(f.relative_to(root).as_posix())
        elif name in ("official-barbs-dpr-eligibility.csv.gz","dpr-retained-actions.csv","valda-selective-loadouts.csv","setting-damage-opportunity-priors.csv.gz",
                       "warlord-pack-assets.json","warlord-banners.json","warlord_rules.json"):
            raise FileNotFoundError(("missing funded choice or source book policy",f))
    for name in ADDITIONAL:
        if (root/name).is_file():files.add(name)
    for file in (root/"data/strength/inputs/build-manuscripts").glob("*"):
        if file.suffix in (".md",".json"):files.add(file.relative_to(root).as_posix())
    return sorted(files)

ADDITIONAL=(
 "docs/work-notes/tier-adventure-days/cards.json",
)


def seed(shared=None):
    """Consumer-compatible English/Chinese names. Membership is determined by the live signed catalog."""
    supplied=shared or os.environ.get("DND5R_DPR_SHARED")
    return _seed(str(Path(supplied).resolve()) if supplied else None,os.environ.get("DND5R_SOURCE_ONLY_ROSTER")=="1")


@cache
def _seed(supplied,source_only):
    from tools.rebuild_official_review_checklist import Row
    names=Path(__file__).with_name("rebuild-labels.json")
    aliases=json.loads(names.read_bytes())
    if not supplied:
        receipt=json.loads(Path(__file__).with_name("rebuild-seed.json").read_bytes())
        if file_sha(names)!=receipt["labels_sha256"]:raise ValueError("damaged publication roster or translated aliases")
        # A bare source checkout does not need 52 GB of old outcomes, or even
        # an editorial checklist, to identify the frozen version's printings.
        pointer=ROOT/"data/strength/current.json"
        if not source_only and pointer.is_file():
            published=json.loads(pointer.read_bytes())["release"]
            if published!=receipt["release"]:
                from strength.release import hydrate
                supplied=hydrate(patterns=("public-scope.csv","resource-index.sqlite3"),version=published)
        if not supplied:
            return list({(a[0],a[1]):Row("[x]",a[0],a[2],a[1]) for a in aliases.values()}.values())
    base=Path(supplied)
    conn=sqlite3.connect((base/"resource-index.sqlite3").resolve().as_uri()+"?mode=ro",uri=True);conn.row_factory=sqlite3.Row
    try:
        people={r["identity"]:dict(r) for r in conn.execute("SELECT * FROM career")};rows=[]
        with (base/"public-scope.csv").open(encoding="utf-8-sig",newline="") as h:
            for r in csv.DictReader(h):
                if r["status"]!="included":continue
                who=r["identity"];p=people[who];raw=p["name"];cls=p["class_name"]
                if who.startswith("Wizard/Theurgy/"):continue
                en=raw if r["role"]=="base" else cls+" - "+raw
                src=aliases.get(who,[en,r["source"],raw])[1]
                # A translated title can be a component of a witnessed route label;
                # it never creates a career or grants it a feature.
                old=aliases.get(who,[en,src,(cls+" - "+raw if r["role"]!="base" else raw)])
                rows.append(Row("[x]",old[0],old[2],old[1]))
        return list({(r.name_en,r.source):r for r in rows}.values())
    finally:conn.close()

seed.cache_clear=_seed.cache_clear

def audit(root=ROOT):
    root=Path(root)
    return {"schema":"damage-rebuild-inputs/1",
            "algorithm":[p.relative_to(root).as_posix() for p in sorted(authored_files(root))],
            "acquisition_and_encounter_inputs":selected_controls(root),
            "public_primary_sources":list(RULE_ROOTS),
            "upstream_shared":["public-scope.csv","resource-index.sqlite3"],
            "additional_for_changed_resource":["resource-interventions.sqlite3 (when present in source catalog)","resource facets requested by Catalog.get"],
            "additional_for_manuscript":["data/strength/inputs/build-manuscripts/sources.json and its attested texts", "rule shards of the new resource catalog"],
            "optional_reuse":["exact full action menus and decision receipts of the signed release","new output's full joint physical job cache"],
            "not_inputs":["old work queues, host allocations, worker checkpoints, predecessor score tables, all project tmp contents"]}


def source_state(shared,root=ROOT):
    """Bind a run to its actual source revisions, including local printed-source edits."""
    root=Path(root);shared=Path(shared);trees={}
    for name in RULE_ROOTS:
        tree=(root/name).resolve()
        def git(*args):return subprocess.check_output(["git","-C",str(tree),*args],stderr=subprocess.PIPE)
        head=git("rev-parse","HEAD").decode().strip()
        edits=set()
        for cmd in (("diff","--name-only","-z","HEAD","--"),("ls-files","--others","--exclude-standard","-z")):
            edits.update(os.fsdecode(x) for x in git(*cmd).split(b"\0") if x)
        changes={r:file_sha(tree/r) if (tree/r).is_file() else "removed" for r in sorted(edits)
                 if Path(r).suffix.lower() in (".json",".htm",".html",".csv",".md")}
        trees[name]={"commit":head,"working_changes":changes}
    index=shared/"resource-index.sqlite3"
    extra=shared/"resource-manifest.json"
    return {"trees":trees,"registered_scope":file_sha(shared/"public-scope.csv"),"resource_index":file_sha(index),
            "resource_manifest":file_sha(extra) if extra.is_file() else None}


def workspace(output_dir,*,source=ROOT):
    """Copy small project algorithms, read-only primary trees, and their registered policy inputs.

    No scratch tree, prior numeric publication, Markdown checklist or old worker
    state is copied. Processes started from this directory create their own scratch.
    """
    source=Path(source).resolve();dest=Path(output_dir).resolve()
    if dest==source or dest.is_relative_to(source/"data/strength"):raise ValueError("separate empty workspace required")
    if dest.exists() and any(dest.iterdir()):raise ValueError("the clean workspace must be empty")
    dest.mkdir(parents=True,exist_ok=True);files={}
    for f in [*authored_files(source),*(source/r for r in selected_controls(source))]:
        rel=f.relative_to(source);t=dest/rel;t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,t)
        files[rel.as_posix()]=file_sha(t)
    for label in RULE_ROOTS:
        origin=source/label
        if not origin.is_dir():raise FileNotFoundError(origin)
        link=dest/label
        try:link.symlink_to(origin,target_is_directory=True)
        except OSError:
            if os.name!="nt":raise
            # Only pathname interpolation is involved. PowerShell's -Target and
            # -Path receive argv rather than constructed executable commands.
            subprocess.run(["powershell","-NoProfile","-NonInteractive","-Command",
                            "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:DPR_LINK -Target $env:DPR_ORIGIN | Out-Null"],
                           env={**os.environ,"DPR_LINK":str(link),"DPR_ORIGIN":str(origin)},check=True)
        if link.resolve()!=origin:raise ValueError(("primary source mounted at unexpected location",link,origin))
    receipt={"schema":"damage-clean-workspace/1","files":files,"source_roots":list(RULE_ROOTS),
             "contains_parent_tmp":False,"contains_previous_results":False}
    (dest/"damage-clean-workspace.json").write_text(json.dumps(receipt,sort_keys=True,indent=2),"utf8")
    return {"location":str(dest),"files":len(files),"code_and_inputs_sha256":digest(files),
            "source_roots":list(RULE_ROOTS),"old_scratch_copied":False,"previous_results_copied":False}
