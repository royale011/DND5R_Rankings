"""Build only in a separate directory. A mismatch always invalidates the run."""

import os
import subprocess
import sys
from pathlib import Path

import bench
from milestones import replace
from strength.adventure.aid_edition import seal
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import checksum

from strength.adventure.verified_bytes import read_edition as opened

HERE = Path(__file__).parent
STAMP = "b422b3941d16be9e92ad20d95723620565d0d05cd0854fc0b3a08fe002605d29"


def movement(files, mode, build):
    key = "adventure/streets.mjs"
    body = files[key].decode()
    if "native" in mode:
        binary = build / "route.node"
        if not binary.is_file():
            compile_route(binary)
        files["adventure/route.node"] = binary.read_bytes()
        head = (HERE / "route.inc").read_text()
        body = replace(
            body,
            "    created=true;",
            """    if(half(desired)){
      return compiled(g,mask,[n,prior,Number(rule==='alternating'),gx,gy,desired,
        point.xy[0]-x-offset[0],point.xy[1]-y-offset[1],subject.width,point.width,subject.z??0,point.z??0]);
    }
    created=true;""",
        )
    else:
        head = (
            (HERE / "route.inc")
            .read_text()
            .split("function compiled(")[0]
            .replace("const native=createRequire(import.meta.url)('./route.node');", "")
        )
        body = replace(
            body,
            "    return search(g,mask,rule,prior,gx,gy,desired,(a,b)=>{",
            """    const started=timeNative?process.hrtime.bigint():0;
    const plan=search(g,mask,rule,prior,gx,gy,desired,(a,b)=>{""",
        )
        body = replace(
            body,
            "    },terrain);",
            """    },terrain);
    if(timeNative){roleNs+=Number(process.hrtime.bigint()-started);roleCalls++;}
    return plan;""",
        )
    files[key] = (head + "\n" + body).encode()
    if "array" in mode:
        key = "adventure/aftermath_distance.mjs"
        body = files[key].decode()
        body = replace(
            body,
            "const seen = new Map();",
            "const seen=new Map(),slots=new Array(64*64*16),rows=[];",
        )
        body = replace(
            body,
            "  seen.clear();",
            "  seen.clear();rows.length=0;slots.fill(undefined);",
        )
        body = replace(body, "  return [...seen.values()];", "  return rows.slice();")
        i = body.index("  const row = seen.get(key);")
        j = body.index("  return feet;", i)
        body = (
            body[:i]
            + """  if(x<320&&y<320&&z<80){
    const at=(x/5*64+y/5)*16+z/5;
    const row=slots[at];
    if(row)row[4]++;
    else rows.push(slots[at]=[x,y,z,feet,1]);
  }else{
    const row=seen.get(key);
    if(row)row[4]++;
    else{const v=[x,y,z,feet,1];seen.set(key,v);rows.push(v);}
  }
"""
            + body[j:]
        )
        files[key] = body.encode()


def compile_route(dest):
    include = Path(os.environ.get("NODE_INCLUDE", "/usr/include/node"))
    require((include / "node_api.h").is_file(), "Node-API development headers")
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-fPIC",
            "-shared",
            "-fno-fast-math",
            "-ffp-contract=off",
            "-O3",
            "-I" + str(include),
            str(HERE / "route.cpp"),
            "-o",
            str(dest),
        ],
        check=True,
        timeout=90,
    )


def build(base, target, mode):
    require(checksum(base / "setup.json") == STAMP, "prior not verified")
    require(
        target.resolve().is_relative_to(Path("/tmp")) and not target.exists(),
        "external temp",
    )
    target.mkdir()
    meta = bench.load(base / "setup.json")
    for name, key in list(meta["units"].items()):
        files = opened(base / key)
        if not name.startswith("road/"):
            movement(files, mode, target)
        meta["units"][name] = seal(target, files).name
    for day in bench.DAY:
        script = base / (day + ".mjs")
        require(meta["driver"][day] == checksum(script), "different execution")
        (target / script.name).write_bytes(script.read_bytes())
    meta.update(source=STAMP, study=mode)
    (target / "setup.json").write_bytes(encode(meta))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
