    if(here.room==='13' && t.round<2 && !stoppedHere(here) && find('life-dodge')){
      const request=q.coord==='signal' && t.round===0 && id==='cleric' && q.memory==='51b' && !here.wounded && find('ask-scout');
      if(request){
        assert.ok(spend(request));
        const done=h.contact().some(x=>x.route==='intervention');
        const caster=h.party.actors.find(m=>m.id===id);
        const now=caster.io.snapshot().state;
        let answer='none';
        if(done){
          const room=h.player.view('rogue').observation.visible;
          if(room.room==='11c'&&h.party.actors.find(m=>m.id==='rogue').actor.hp>0){
            const proof=likeness({rogue:q.memory},'rogue',room);
            answer=report(!!proof || sightings.some(s=>s[4]),room.body,!!sightings.find(s=>s[4]));
          }
        }
        // Only the caster receives the reply. A short own-turn gesture
        // conveys it to conscious colleagues still at the same pillar.
        const recipients=done&&answer!=='none'?peers():[];
        reports.push({round:t.round,from:id,via:'Sending',answer,done,remaining:now.di,rests:now.diLongRests,recipients});
        h.end();
        return;
      }
      const order=q.coord==='posted'?(q.initiative.indexOf('rogue')<q.initiative.indexOf(id)?'passed':'pending'):'private';
      const clue=reports.filter(r=>r.recipients.includes(id)).at(-1)?.answer??'none';
      const evidence={round:t.round,plan:q.coord,brief:q.memory==='51b',order,clue,safety:!here.wounded};
      const next=opening(evidence);
      windows.push({id,seen:reports.length,evidence,next});
      if(next==='cover'){
        assert.ok(spend(find('life-dodge')));
        h.end();
        return;
      }
    }
