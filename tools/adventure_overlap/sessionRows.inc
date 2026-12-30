  #completeRows;
  #constantOrder;
  #all(){
    const keys=this.#constantOrder??=Object.freeze([...this.#actors.keys()].sort());
    const previous=this.#completeRows;
    let current;
    for(let i=0;i<keys.length;i++){
      const id=keys[i], v=this.#snapshot(id);
      if(!current&&(!previous||previous[id]!==v)){
        current=Object.create(null);
        for(let j=0;j<i;j++)current[keys[j]]=previous[keys[j]];
      }
      if(current)current[id]=v;
    }
    if(!current&&previous)return previous;
    return this.#completeRows=data(current??{});
  }
