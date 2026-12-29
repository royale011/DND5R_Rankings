  // Read every source. Only share the immutable, normalized output when
  // the ordered roster and all snapshots are exactly the same objects.
  #lastAll;
  #roster;
  #all(){
    const ids=this.#roster??=Object.freeze([...this.#actors.keys()]);
    const prior=this.#lastAll;
    let changed=!prior;
    const rows=new Array(ids.length);
    for(let i=0;i<ids.length;i++){
      const item=rows[i]=this.#snapshot(ids[i]);
      if(!changed&&item!==prior.rows[i])changed=true;
    }
    if(!changed)return prior.output;
    const output=data(Object.fromEntries(ids.map((id,i)=>[id,rows[i]])));
    this.#lastAll={rows,output};
    return output;
  }
