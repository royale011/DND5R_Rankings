    #lastFall=new Map();
  observeKnockout(id,at){
    check(at===this.now()&&this.#health(id).hp===1&&!this.#actor(id).active,'invalid collapse');
    this.#lastFall.set(id,at);
    this.#emit('forced-rest-start',id,{kind:'short',site:'junction'});
  }
  admitKnockout(id,at){
    // Keep the interval observed while the rest of the group was fighting.
    // No voluntary turn can backdate a period. The final live knockout
    // must be the same one under which this actor was continuously unable to act.
    check(this.#lastFall.get(id)===at&&this.#health(id).hp===1&&this.now()-at<HOUR,'missing final knockout');
    this.#lastFall.delete(id);
    this.begin(id,'short',{site:'junction',activity:'sleep'});
    const r=this.#actor(id).active;
    r.startedAt=at;r.slept=r.rested=r.segmentRested=r.at-at;
  }
