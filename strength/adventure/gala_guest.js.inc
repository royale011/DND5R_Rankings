    // A formally dressed guest can go back to the gala without trying
    // to dismiss the officer. This choice precedes any roll for an appeal.
    if(assigned==='comply'){
      if(local(traveler).staff.hand){
        if(!take(p,traveler,'turn-over-suit')||p.stopped())return 'visible armor';
      }
      if(!take(p,traveler,'accept-escort'))return 'still questioned';
    }
