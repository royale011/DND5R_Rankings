    function rejoin(pending){
      // Enemies gone. Waiting here cannot make a spell or healing resource
      // available early. The route still needs the guide and the trip home.
      for(const {id,depth,ready,attempt,due} of pending){
        if(!able(actor(id)))return false;
        if(due!==null){
          if(due>s.now)pause(due-s.now);
        }else if(ready){
          pause(6*Math.ceil(2*depth/equipped(id).speed));
        }else{
          staging={below:Object.fromEntries(ids.filter(i=>i!==id).map(i=>[i,{ready:true}]))};
          climbs.set('up/'+id,attempt);
          for(;;){
            if(npc.prone.delete(id))pause(3);
            if(!step(id,'shaft-test'))return false;
            const h=log.at(-1);
            if(h.result==='fall'){
              if(!able(actor(id))||actor(id).hp<=3||h.attempt>deal.retries)return false;
              continue;
            }
            pause(h.result==='slow'?594:6*(Math.ceil(60/equipped(id).speed)-1));
            break;
          }
          staging=null;
        }
        if(light<=s.now)return false;
        pause(6);record('rejoined',{id,from:depth});
      }
      return true;
    }
