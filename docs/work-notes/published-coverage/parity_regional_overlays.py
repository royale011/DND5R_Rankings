"""Resolve a subject's complete paired regional measurements before producing team gains."""
import json
from collections import defaultdict
from pathlib import Path
from library import TMP, write
from run_trial import digest
from setting_damage import obj
from parity_obligations import verify_source_parent,has_residual_rules


def bind(manifests, destination):
    selected = defaultdict(dict)
    for path in manifests:
        document = json.loads(path.read_text("utf8"))
        verify_source_parent(document,path)
        for row in document["tasks"]:
            if row["kind"] != "regionalWindows":
                continue
            lv, env, key = int(row["lv"]), row["env"], row["key"]
            source = (TMP / row["file"]).resolve()
            source.relative_to(TMP.resolve())
            earlier = selected[lv].get((env, key))
            if earlier and not has_residual_rules(path):
                raise ValueError(("overlap needs joint source rules", env, lv, key))
            selected[lv][env, key] = (source, path, earlier[1].parent.name if earlier else "")
    ledger = []

    def resolve(level, original):
        files = {}
        for (env, key), (source, manifest, replaces) in sorted(selected[level].items()):
            if source not in files:
                raw = obj(source)
                signed = obj(source.with_name(f"level-{level}.receipt.json"))
                signature = digest(source)
                recorded=signed["result"] if isinstance(signed,dict) else signed[-1]
                if isinstance(signed,dict) and signed.get("sourceDigest")!=signed["spec"][0]:
                    raise ValueError(("regional source signature differs",source))
                if recorded != signature or any(raw[k] != original[k] for k in ("lv","n","seeds")):
                    raise ValueError(("unmatched paired region", source))
                files[source] = raw, signature
            raw, signature = files[source]
            new = raw["regions"][env]
            rows = original["regions"][env]
            from library import CORE
            controls = (set(CORE) | {"Ref"}) & rows.keys() & new.keys()
            if not {"Ref", "Bard"} <= controls or any(rows[c] != new[c] for c in controls):
                raise ValueError(("different ordinary companions in paired region", env, level, key))
            before, after = rows[key], new[key]
            if len(after) != 8 or any(
                    len(window) != 2 or any(len(rep) != 2 or any(len(mode) != 2 or any(len(obs) != 8 for obs in mode)
                                                              for mode in rep) for rep in window)
                    for window in after):
                raise ValueError(("missing regional outcome", env, level, key))
            rows[key] = after
            ledger.append((env,level,key,sum(a!=b for a,b in zip(before,after,strict=True)),
                           len(controls),manifest.parent.name,replaces,signature,digest(manifest)))
        return original

    def finish(levels):
        if len(ledger) != sum(len(selected[lv]) for lv in levels):
            raise ValueError("some measured regional windows were not joined")
        write(destination/"parity-regional-overlays.csv",
              ["环境","等级","受评身份","八窗中实际改变数","同场对照数","联合实测来源","包含的已测补片","原始采样SHA256","范围SHA256"],ledger)
    return resolve, finish
