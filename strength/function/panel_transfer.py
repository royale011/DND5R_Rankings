"""One immutable, independently transferable set of signed SCC panels per actual level."""
import argparse
from pathlib import Path
import json
import os
import tempfile
import zipfile
from .core import sha
from .scc_panels import read


def pack(source,output):
    source=Path(source);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    for lv in range(1,21):
        mark=source/"levels"/f"level-{lv}.json.gz"
        if not mark.is_file():continue
        unit=output/f"level-{lv:02}.zip"
        if unit.is_file():continue
        facts=read(mark)
        if not facts["complete"]:raise ValueError(mark)
        listing=[mark,source/"scope"/mark.name,*sorted((source/"cards"/f"L{lv:02}").glob("*.json.gz"))]
        with tempfile.NamedTemporaryFile(dir=output,delete=False) as f:temp=Path(f.name)
        try:
            with zipfile.ZipFile(temp,"w",compression=zipfile.ZIP_STORED) as z:
                manifest={p.relative_to(source).as_posix():sha(p) for p in listing}
                for p in listing:z.write(p,p.relative_to(source).as_posix())
                z.writestr("index.json",json.dumps({"source":facts["source"],"level":lv,"entries":manifest},sort_keys=True))
            os.replace(temp,unit)
        finally:temp.unlink(missing_ok=True)
    return [p.name for p in sorted(output.glob("level-*.zip"))]


def extract(index,dest):
    import hashlib
    from strength.storage import atomic_bytes
    dest=Path(dest);base=dest.resolve()
    for arc in sorted(Path(index).glob("level-*.zip")):
        with zipfile.ZipFile(arc) as z:
            m=json.loads(z.read("index.json"))
            if set(z.namelist())!={"index.json",*m["entries"]}:raise ValueError(("unexpected SCC files",arc))
            for name,hash_ in m["entries"].items():
                path=(base/name).resolve()
                if not path.is_relative_to(base) or len(Path(name).parts)<2:raise ValueError(("wrong SCC destination",name))
                if path.is_file() and sha(path)==hash_:continue
                data=z.read(name)
                if hashlib.sha256(data).hexdigest()!=hash_:raise ValueError(("corrupt SCC transfer",arc,name))
                atomic_bytes(path,data)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("operation",choices=("pack","extract"));p.add_argument("source",type=Path);p.add_argument("target",type=Path)
    a=p.parse_args()
    if a.operation=="pack":print(pack(a.source,a.target))
    else:extract(a.source,a.target)
