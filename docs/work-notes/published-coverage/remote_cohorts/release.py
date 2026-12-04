"""Build the exact explicitly tested source closure, without data or external book files."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REL = HERE.relative_to(ROOT).as_posix()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def release(directory):
    pinned = json.loads((HERE / "source-files.json").read_text(encoding="utf8"))
    data = {}
    for name, expected in pinned.items():
        p = (ROOT / name).resolve()
        if not p.is_relative_to(ROOT) or p.suffix not in (".py",".cpp"):
            raise ValueError(("unapproved module",name))
        body = p.read_bytes()
        if sha(body) != expected:
            raise ValueError(("solver source changed; repeat controls",name))
        data[name] = body
    for name in ("worker.py","framing.py"):
        data[REL+"/"+name] = (HERE/name).read_bytes()
    manifest = json.dumps({k:sha(v) for k,v in sorted(data.items())},sort_keys=True,separators=(",",":")).encode()
    tag = sha(manifest)
    data["cohort-manifest.json"] = manifest
    dest = directory / tag
    dest.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(dest/"worker.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name, contents in sorted(data.items()):
            info = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info,contents,compresslevel=6)
    print(json.dumps({"manifest":tag,"zip_sha":sha((dest/"worker.zip").read_bytes()),
                      "size":(dest/"worker.zip").stat().st_size,"members":len(pinned)+2}))
    local = dest / "root"
    for name,contents in data.items():
        path = local / name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(contents)
    return local


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    release(p.parse_args().output)
