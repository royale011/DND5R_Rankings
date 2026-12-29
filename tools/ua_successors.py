"""Follow explicit UA cross-references from currently reviewed printings.

Never retire a review, import its grade or select a successor automatically.
An unresolvable reference is reported separately and requires inspection.
"""

import json
from pathlib import Path


def identity(entry):
    return (
        entry.get("shortName", entry["name"]),
        entry["className"],
        entry.get("classSource", "PHB"),
        entry["source"],
    )


def candidates(root, rows):
    folder = Path(root) / "5etools-unearthed-arcana"
    authorized = {(r.name_en, r.source) for r in rows if r.checked == "- [x]"}
    inventory = {}
    for kind in ("class", "subclass", "collection"):
        for src in sorted((folder / kind).glob("*.json")):
            body = json.loads(src.read_text(encoding="utf-8-sig"))
            for item in body.get("subclass", []):
                if not all(item.get(key) for key in ("name", "className", "source")):
                    continue
                inventory.setdefault(identity(item), []).append(item)
    found = []
    for values in inventory.values():
        for old in values:
            parent = old["className"]
            label = parent + " - " + old["name"]
            if (label, old["source"]) not in authorized:
                continue
            for ref in old.get("reprintedAs", []):
                uid = ref.get("uid") if isinstance(ref, dict) else ref
                if not isinstance(uid, str):
                    continue
                parts = tuple(uid.split("|"))
                if len(parts) != 4 or not parts[-1].startswith(("UA", "XUA")):
                    continue
                variants = inventory.get(parts, [])
                if len(variants) != 1 or len(values) != 1 or parent != parts[1]:
                    found.append(
                        {
                            "previous": label,
                            "source": old["source"],
                            "next": uid,
                            "kind": "inspect",
                        }
                    )
                    continue
                item = variants[0]
                name = parent + " - " + item["name"]
                if (name, item["source"]) in authorized:
                    continue
                found.append(
                    {
                        "previous": label,
                        "source": old["source"],
                        "next": name,
                        "target": item["source"],
                        "kind": "revision",
                    }
                )
                if parent == "Cleric":
                    mapping = "Wizard - Theurgy - " + old["name"]
                    base = "UAWizardRevisited + "
                    if (mapping, base + old["source"]) in authorized:
                        found.append(
                            {
                                "previous": mapping,
                                "source": base + old["source"],
                                "next": "Wizard - Theurgy - " + item["name"],
                                "target": base + item["source"],
                                "kind": "mapping",
                            }
                        )
    return sorted(
        found, key=lambda v: (v["kind"], v["previous"], v["source"], v["next"])
    )


def audit_lines(items):
    for v in items:
        kind = {
            "inspect": "待核引用",
            "revision": "待核 UA 修订",
            "mapping": "待核领域映射",
        }[v["kind"]]
        yield f"{kind}　{v['previous']} [{v['source']}] → {v['next']}" + (
            f" [{v['target']}]" if "target" in v else ""
        )
