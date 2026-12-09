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
  #runNative() {
    const lane=this.#nativeLane,before=this.#all();
    try {
      const q=lane.step(this.#now,this.#positions());
      this.#emit('native-step',this.#nativeFields({...q,before,after:this.#all()}));
      if(q.done)this.#closeNative('finished');
      else requireThat(seconds(lane.due)&&lane.due>=this.#now,'invalid native wakeup');
    }catch(e){this.#nativeFault(e);this.#closeNative('unscorable');}
  }
