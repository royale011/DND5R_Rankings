#published=null;
  #slots;
  #row(id){return data({...this.#ledger.get(id), at:this.#place(this.#ledger,id)});}
  #positions(){
    if(!snapshots)return data([...this.#ledger.keys()].map(id=>this.position(id)));
    if(!this.#published){
      this.#slots??=this.#ledger instanceof SlotLedger ? this.#ledger.slot :
        new Map(Array.from(this.#ledger.keys(),(key,index)=>[key,index]));
      this.#published=immutable(Object.freeze(Array.from(this.#ledger.keys(),id=>this.#row(id))));
    }
    return this.#published;
  }
  #update(next,changes){
    this.#ledger=next;
    if(!sparse||!this.#verification){this.#published=null;return;}
    if(changes.length&&this.#published){
      const rows=this.#published.slice();
      for(const delta of changes)rows[this.#slots.get(delta.id)]=this.#row(delta.id);
      this.#published=immutable(Object.freeze(rows));
    }
  }
  // Fast read of a zone; doesn't construct a public position object.
  zoneOf(id){return direct?this.#place(this.#ledger,id):this.position(id).at;}
