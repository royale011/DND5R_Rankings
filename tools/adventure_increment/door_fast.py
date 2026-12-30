"""Optional, independently replayed snapshot optimization for this one sealed fixture."""

from strength.adventure.chain_catalog import require

from gate_turns import swap
from pathlib import Path

HERE = Path(__file__).parent


def speed(text, body):
    s = text("session")
    cut = s.index("function data(x) {")
    end = s.index("function index(", cut)
    s = (
        s[:cut]
        + (HERE / "frozen.inc").read_text()
        + s[cut:end]
        .replace("function data(x)", "function original(x)")
        .replace("Array.from(x, data)", "Array.from(x, original)")
        .replace("data(x[k])", "original(x[k])")
        + s[end:]
    )
    s = swap(s, "  #snapshot(id) {", "  #recent=new Map();\n  #snapshot(id) {")
    s = swap(
        s,
        "const s = data(callback(this.#actor(id).io, 'snapshot')());",
        """const live=callback(this.#actor(id).io, 'snapshot')(),prior=this.#recent.get(id);
    if(fast&&prior&&prior.version===live.version&&equivalent(prior,live))return prior;
    const s=data(live);
    if(fast)this.#recent.set(id,s);""",
    )
    s = swap(
        s,
        "  #all() { return Object.fromEntries([...this.#actors.keys()].map(id => [id, this.#snapshot(id)])); }",
        """  #previous;
  #all(){
    if(!fast)return Object.fromEntries([...this.#actors.keys()].map(id=>[id,this.#snapshot(id)]));
    let v=this.#previous;
    for(const id of this.#actors.keys()){
      const q=this.#snapshot(id);
      if(!v||v[id]!==q){if(!v||v===this.#previous)v={...v};v[id]=q;}
    }
    if(v!==this.#previous)this.#previous=data(v);
    return this.#previous;
  }""",
    )
    s = swap(
        s,
        "  position(id) { return data({...this.#ledger.get(id), at: this.#place(this.#ledger, id)}); }",
        """  #byLedger=new WeakMap();
  position(id){
    if(!fast)return data({...this.#ledger.get(id),at:this.#place(this.#ledger,id)});
    let values=this.#byLedger.get(this.#ledger);
    if(!values)this.#byLedger.set(this.#ledger,values=new Map());
    if(!values.has(id))values.set(id,data({...this.#ledger.get(id),at:this.#place(this.#ledger,id)}));
    return values.get(id);
  }""",
    )
    s = swap(
        s,
        "  #positions() { return data([...this.#ledger.keys()].map(id => this.position(id))); }",
        """  #spatial;
  #positions(){
    if(!fast||this.#spatial?.source!==this.#ledger)this.#spatial={source:this.#ledger,rows:data([...this.#ledger.keys()].map(id=>this.position(id)))};
    return this.#spatial.rows;
  }""",
    )
    s = swap(
        s, "  #recent=new Map();", "  #recent=new Map();\n  #sealed=new WeakMap();"
    )
    s = swap(
        s,
        "    if(fast&&prior&&prior.version===live.version&&equivalent(prior,live))return prior;",
        """    if(fixedSnapshot&&this.#sealed.has(live))return this.#sealed.get(live);
    if(fast&&prior&&prior.version===live.version&&equivalent(prior,live)){
      if(fixedSnapshot&&deeplyFixed(live))this.#sealed.set(live,prior);
      return prior;
    }""",
    )
    s = swap(
        s,
        "    if(fast)this.#recent.set(id,s);",
        "    if(fast)this.#recent.set(id,s);\n    if(fixedSnapshot&&deeplyFixed(live))this.#sealed.set(live,s);",
    )
    body("session", s + "\n" + (HERE / "frozen_state.inc").read_text())
    script = text("native_source")
    script = swap(
        script,
        "export function loadEdition(){",
        """let editionOnce=null;
export function loadEdition(){
  if(editionOnce&&process.env.D5R_ORIGINAL!=='yes')return editionOnce;""",
    )
    script = swap(
        script,
        "  return {address,packet,index};",
        "  return editionOnce={address,packet,index};",
    )
    body("native_source", script)
    parts = (HERE / "last_read.inc").read_text()
    parts = (
        swap(
            parts,
            "key=structuredClone(row);last=fresh;",
            "key=fixedKey(row,fresh);last=fresh;",
        )
        + (HERE / "known_view.inc").read_text()
        + "\n"
    )
    for unit in ("native_payments", "martial_resources", "party_expansion"):
        src = text(unit)
        src = swap(
            src,
            "  function snapshot(){",
            "  const single=forOne();\n  function snapshot(){",
        )
        src = swap(src, "    const state=structuredClone({", "    const candidate=({")
        i = src.index("    return {state,inventoryRevision,version:digest(")
        j = src.index(";", i)
        expression = src[i + 11 : j]
        require(
            expression.startswith("{state,") and expression.endswith(")}"),
            "different snapshot",
        )
        key = expression.split("version:digest(")[1][:-2].replace(
            ",state]", ",candidate]"
        )
        src = (
            src[:i]
            + "    return single("
            + key
            + ",()=>{const state=structuredClone(candidate);return "
            + expression
            + ";})"
            + src[j:]
        )
        body(unit, parts + src)
    src = text("mountain_turns")
    src = swap(
        src,
        "const io={enumerate:()=>[],commit:()=>false,snapshot(){const state=",
        "const snapshotOf=forOne();const io={enumerate:()=>[],commit:()=>false,snapshot(){const state=",
    )
    src = swap(
        src,
        "return {version:JSON.stringify(state),state};}};",
        "return snapshotOf(state,()=>({version:JSON.stringify(state),state:structuredClone(state)}));}};",
    )
    body("mountain_turns", parts + src)
