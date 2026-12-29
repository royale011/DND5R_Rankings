// Only the session creates accepted values. A frozen wrapper around an external
// mutable value is not a receipt. The registry never owns a session.
const proven=new WeakSet();
const {mode}=JSON.parse(process.env.TRIAL_CASE);
const snapshots=mode!=='base';
const sparse=mode==='sparse'||mode==='tiny'||mode==='direct';
const small=mode==='tiny';
const direct=mode==='direct';
function immutable(v) {
  if (v && typeof v==='object') proven.add(v);
  return v;
}
class Four{
  constructor(m){
    this.ids=[...m.keys()];
    this.rows=[...m.values()];
    this.size=this.ids.length;
  }
  get(k){return this.rows[this.ids.indexOf(k)];}
  has(k){return this.ids.includes(k);}
  keys(){return this.ids.values();}
  values(){return this.rows.values();}
  [Symbol.iterator](){return this.entries();}
  *entries(){for(let j=0;j<this.size;j++)yield [this.ids[j],this.rows[j]];}
}
class SlotLedger{
  constructor(prior){
    if(prior instanceof SlotLedger){
      this.slot=prior.slot;this.rows=prior.rows.slice();this.held=prior.held;
    }else{
      this.rows=[...prior.values()];
      this.slot=new Map(this.rows.map((v,i)=>[v.id,i]));
      this.held=this.rows.filter(e=>e.holder!==null).length;
    }
    this.edits=new Set();
  }
  get(k){return this.rows[this.slot.get(k)];}
  has(k){return this.slot.has(k);}
  keys(){return this.slot.keys();}
  values(){return this.rows.values();}
  set(k,v){
    const i=this.slot.get(k);
    if(i===undefined||v.id!==k)throw Error('unexpected insertion');
    this.held+=Number(v.holder!==null)-Number(this.rows[i].holder!==null);
    this.rows[i]=v;
    this.edits.add(i);
    return this;
  }
  *[Symbol.iterator](){for(const v of this.rows)yield [v.id,v];}
  *changed(previous){
    if(this.held||previous.held){
      // A holder may have moved; the entire custody chain is observable.
      yield* this;
    }else{
      for(const i of [...this.edits].sort((a,b)=>a-b)){
        const v=this.rows[i];yield [v.id,v];
      }
    }
  }
}
