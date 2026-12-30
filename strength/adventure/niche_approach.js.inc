      const assess=deal.rim;
      const dim=['blind','embers','warm'].includes(assess?.mode);
      const peek=dim||assess?.mode==='show';
      // The tail is allowed to signal readiness. The leader never receives
      // anyone's hidden future treatment, initiative, or exact HP.
      let report=null;
      if(assess&&via.shade&&reason==='together'&&light>=s.now+336){
        const from=s.now;
        if(dim)need(step(head,'rim-hide'),'unpaid Hide');
        if(assess.mode!=='direct'&&assess.mode!=='show')need(step(head,'rim-listen'),'unpaid Search');
        const members=order.map(id=>{
          const a=actor(id);
          return {id,fit:2*a.hp>a.p.hp,aid:!!(id==='cleric'&&a.slots[0]>0&&a.prepared.has('Healing Word'))};
        });
        const before=observe({seed:deal.seed,listen:deal.listen,noise:via.noise,glow:via.glow,
             contact:s.now,external:npc.interior().warned||trip.threat==='overdue'});
        let edge=null;
        if(peek){
          // A scout must physically reach the mouth. No free sight from a
          // token on the upper map while the PC is five feet below it.
          const start=s.now;
          need(step(head,'rim-peek'),'unpaid approach');
          via.below[head].depth=0;
          edge={from:start,to:s.now,feet:10};
        }
        const world=npc.rimState(),i=ids.indexOf(head),p=equipped(head);
        const study=inspectRim({seed:deal.seed,grid:deal.grid,head,
            perception:p.mod.Perception,stealth:p.mod.Stealth,
            mail:selected(picks[level][i]).armor==='Scale Mail',
            ...world,cues:before,members,mode:assess.mode,policy:assess.policy});
        report={from,end:s.now,edge,above:world.guards.length,study,
          body:body(),lamp:light,order:[...order],heights:order.map(id=>via.below[id].depth)};
        record('rim-decision',report);
        if(study.route==='back')return 'rim-withdraw';
      }
      const leave=report?.edge?.from??s.now;
      if(!report?.edge&&!step(head,'cross-lip'))return 'lip-open';
      if(report?.edge)record('expose',{id:head,object:via.kind,uncover:via.shade,feet:10,paidAtRim:true});
      if(via.glow!==null&&leave===via.when)via.glow=null;
      via.below[head].depth=0;
      via.contact=s.now;
      via.cues=observe({seed:deal.seed,listen:deal.listen,noise:via.noise,glow:via.glow,
         contact:via.contact,external:npc.interior().warned||trip.threat==='overdue'});
      if(report){
        for(const id of report.study.found)if(!via.cues.aware.includes(id))via.cues.aware.push(id);
        // A witness can warn the scout. Passive 14 is still only an
        // anti-surprise threshold in the absence of a successful sighting.
        via.rim={lead:head,alert:report.study.view.seen.some(t=>t.waiting)};
      }
