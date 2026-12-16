"""Pin only references and hashes of source rules."""

from .field_profiles import require
from .party_edition import document
from .signal_sources import evidence as old
from .validation import digest


def evidence():
    out = old()
    for file, pointer, label in [
        ("class/class-druid", "classFeature/28", "Wild Resurgence"),
        ("class/class-druid", "subclassFeature/59", "Circle Forms"),
        ("class/class-druid", "subclassFeature/62", "Improved Circle Forms"),
        ("class/class-druid", "subclassFeature/63", "Moonlight Step"),
        ("bestiary/bestiary-xmm", "monster/458", "Violet Fungus Necrohulk"),
        ("trapshazards", "hazard/22", "Falling"),
        ("variantrules", "variantrule/221", "Temporary Hit Points"),
        ("variantrules", "variantrule/115", "Flying"),
        ("variantrules", "variantrule/199", "Simultaneous Effects"),
    ]:
        path = "5etools-src/data/" + file + ".json"
        sha, d = document(path)
        field, i = pointer.split("/")
        item = d[field][int(i)]
        require(
            item["name"] == label and item["source"] in ("XMM", "XPHB"), "changed book"
        )
        out[label] = {
            "file": path,
            "pointer": "/" + pointer,
            "page": item.get("page"),
            "sha256": sha,
            "record": digest(item),
        }
    return out
