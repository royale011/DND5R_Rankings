  // Installed only in the derived edition. Lane, timings, payments and audit
  // are authority objects. None is an adapter proposal or a public observation.
  #nativeClock = null;
  #nativeLane = null;
  #nativeSerial = 0;
  #nativeFields(extra) {
    return {actionId:`battle${this.#nativeSerial}`, actorId:null, edition:this.#nativeClock.edition,
      sourceRef:this.#nativeClock.sourceRef, adapterId:'native-battle', ...extra};
  }
  #nativeFault(e) {
    const row=this.#nativeFields({at:this.#now,reason:errorText(e)});
    this.#faults.push(row); this.#emit('native-fault',row);
  }
  #clockTo(t) {
    const start=this.#now;
    if(t>start && !this.#closed && this.#nativeClock){
      try { this.#nativeClock.elapse(start,t); }
      catch(e){ this.#nativeFault(e); if(this.#nativeLane)this.#closeNative('clock fault'); throw e; }
    }
    this.#now=t;
  }
  startNative(spec) {
    return this.#write(()=>{
      requireThat(this.#nativeClock,'no native clock installed');
      requireThat(!this.#closed && this.#now<(this.#deadline?.at??Infinity),'deadline reached');
      try {
        requireThat(!this.#nativeLane,'overlapping native encounters');
        // The source reaction and aura helpers can inspect the whole party. No
        // partial lease, and no silently cancelling or duplicating a scene job.
        for(const id of this.#actors.keys())requireThat(!this.#occupiedBy(id,'exclusive'),'joint action timing not bound');
        const lane=this.#nativeClock.open(spec,this.#now,this.#positions());
        this.#nativeLane=lane;this.#nativeSerial++;this.#quotes=new WeakMap();
        this.#emit('native-reservation',this.#nativeFields({actors:[...this.#actors.keys()],channel:'exclusive',
          roundSeconds:6,zone:spec.zone,timingRef:lane.timingRef}));
        return true;
      }catch(e){this.#nativeFault(e);return false;}
    });
  }
  #closeNative(reason) {
    const lane=this.#nativeLane;
    try{lane.close();}catch(e){this.#nativeFault(e);}
    this.#nativeLane=null;this.#quotes=new WeakMap();
    this.#emit('native-release',this.#nativeFields({reason}));
  }
  #recordNativeNPC(event,q,before,step) {
    // Only the synchronous private lane can return these committed events. No
    // Session view, proposal, world schedule or adapter can mint a native payment.
    const {actorId=null, payment=null, adapterId, effects, detail=null}=event;
    const adapter=this.#adapter(adapterId), ownMain=actorId!==null;
    requireThat(this.#verification && (!ownMain || (this.#verification.groups.npc.includes(actorId) &&
      q.boundary.kind==='turn' && payment?.paid===true)), 'unbound native NPC action record');
    const next=this.#stage(effects,adapter);
    this.#emit(ownMain?'completion':'world',this.#nativeFields({actorId,adapterId,sourceRef:adapter.sourceRef,
      adapterSourceRef:adapter.sourceRef, startedAt:this.#now,due:this.#now,elapsed:0,channel:ownMain?'main':null,
      boundary:q.boundary,nativeStep:step.id,payment,before,after:this.#all(),...this.#install(next),effects,detail}));
  }
  #runNative() {
    const lane=this.#nativeLane,before=this.#all();
    try {
      const {npcEvents,...q}=lane.step(this.#now,this.#positions());
      const step=this.#emit('native-step',this.#nativeFields({...q,before,after:this.#all()}));
      for(const e of npcEvents??[])this.#recordNativeNPC(e,q,before,step);
      if(q.done)this.#closeNative('finished');
      else requireThat(seconds(lane.due)&&lane.due>=this.#now,'invalid native wakeup');
    }catch(e){this.#nativeFault(e);this.#closeNative('unscorable');}
  }
