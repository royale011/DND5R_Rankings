"""Scoped replacement of hot, repeated operations on normalized game data."""

from dataclasses import replace
from pathlib import Path
import json, hashlib
from strength.adventure.verified_bytes import read_edition
from strength.adventure.aid_edition import seal
from strength.adventure.chain_catalog import require

HERE = Path(__file__).resolve().parent


def piece(f):
    return (HERE / (f + ".inc")).read_text()


def apply(text, prior, next_):
    require(text.count(prior) == 1, ("different shape", prior[:42]))
    return text.replace(prior, next_)


def section(text, head, tail, body):
    return apply(
        text, text[text.index(head) : text.index(tail, text.index(head))], body
    )


def matching(native):
    k = "adventure/last_tree.mjs"
    text = native[k].decode()
    require(
        hashlib.sha256(native[k]).hexdigest()
        in (
            "01894781c76e8a0088781bb4d1789f5059451b89bc81a4f25e8b154cca060fde",
            "74df5650cf1c8613fc89c705b5ec1130d3ad439cef9133839386ce75b210c1c8",
        ),
        "unreviewed snapshot",
    )
    text = apply(
        text,
        "if (saved && same(input, saved.key))",
        "if (saved && accepts(input, saved))",
    )
    text = apply(
        text,
        "saved = {key:structuredClone(input), value:lock(value)};",
        """const key=structuredClone(input);
      saved = {key,shape:reference(key),value:lock(value)};""",
    )
    native[k] = (piece("key") + text).encode()


def improve(files, native, features):
    require(
        features
        <= {
            "court",
            "plain",
            "actors",
            "location",
            "menu",
            "blocks",
            "keys",
            "members",
            "facts",
            "reference",
        },
        "unreviewed combination",
    )
    s = files["session.mjs"].decode()
    if "keys" in features:
        matching(native)
    if "members" in features:
        s = section(s, "  #roster;", "  #able(s)", piece("sessionRows"))
    if "facts" in features:
        k = "adventure/information.mjs"
        a = apply(
            native[k].decode(),
            "  if(admitted.has(x))return x;",
            "  if(x===null||typeof x==='string'||bool(x)||number(x)||admitted.has(x))return x;",
        )
        a = apply(
            a,
            "    return Object.freeze(Object.fromEntries(Object.entries(x).map(([k, v]) => [k, copy(v)])));",
            """    const out={};
    for(const key of Object.keys(x)){
      if(key==='__proto__')Object.defineProperty(out,key,{value:copy(x[key]),enumerable:true});
      else out[key]=copy(x[key]);
    }
    return Object.freeze(out);""",
        )
        native[k] = a.encode()
    if "actors" in features:
        s = section(s, "  #roster;", "  #able(s)", piece("actors"))
    if "plain" in features:
        s = section(
            s, "const vetted=new WeakSet();", "function index(rows", piece("plain")
        )
    if "location" in features:
        s = section(
            s,
            "  #byLedger=new WeakMap();",
            "  preparationToken(",
            """  #latest;
  position(id){
    let store=this.#latest;
    if(!store||store.table!==this.#ledger)store=this.#latest={table:this.#ledger,lookups:new Map()};
    let v=store.lookups.get(id);
    if(v===undefined){
      v=data({...this.#ledger.get(id),at:this.zoneOf(id)});
      store.lookups.set(id,v);
    }
    return v;
  }
""",
        )
    if "menu" in features:
        s = section(
            s,
            "    const attempts = this.#able(own)",
            "    return data({kind: 'proposal'",
            """    const attempts=[];
    if(this.#able(own)){
      for(const a of this.#adapters.values()){
        const proposals=callback(a,'propose')(observation);
        requireThat(Array.isArray(proposals),'propose must return an array');
        for(let k=0;k<proposals.length;k++)if(k in proposals)attempts.push({...proposals[k],adapterId:a.id});
      }
    }
""",
        )
    if "blocks" in features:
        h = files["history.mjs"].decode()
        h = section(
            h,
            "    for(let i=keep*stride;",
            "    const result=state.update",
            (HERE.parent / "adventure_late/chunks.inc").read_text() + "\n",
        )
        files["history.mjs"] = h.encode()
    files["session.mjs"] = s.encode()


def alternative(tasks, dst, features):
    dst.mkdir()
    built = {}
    out = []
    for t in tasks:
        path = Path(t.argv[3])
        if path not in built:
            files = read_edition(path)
            old = json.loads(files["doomvault.json"])["native"]
            native = read_edition(path.parent / old)
            improve(files, native, features)
            nxt = seal(dst, native).name
            built[path] = str(
                seal(
                    dst,
                    {
                        k: v.replace(old.encode(), nxt.encode())
                        for k, v in files.items()
                    },
                )
            )
        out.append(replace(t, argv=[*t.argv[:3], built[path], *t.argv[4:]]))
    return out
