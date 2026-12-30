    // A visible casualty at a quiet post is still a task. Only one
    // rescuer is needed to watch a stable ally. Require a real move for
    // either hand-off, never reward an intention or a remote caretaker.
    function distribute(i,budget){
      const id=ids[i];
      if(recall||sentries.some(r=>r.e.hp>0)||up().length!==2)return false;
      const missing=squad().filter(k=>!able(hero(k)));
      if(missing.length!==1)return false;
      const patient=missing[0],point=spot(patient);
      if(!hero(patient).stable||!up().every(k=>see(k,point)))return false;
      const others=up().filter(k=>k!==id);
      const second=others[0],attending=who=>dist(spot(who),point)<=5;
      const movingToAid=!attending(second)&&!attending(id);
      const keep=attending(id)&&(!attending(second)||board.atPost(spot(second)));
      if(keep)return false;
      const goal=movingToAid?p=>dist(p,point)<=5:p=>board.atPost(p)&&dist(p,point)<=30;
      const plan=route(spot(id),budget,goal,true,id,p=>board.inside(p)!=='kennel'&&dist(p,point)<=30);
      if(plan.need===null)return false;
      if(plan.paid)travel(id,plan,budget,movingToAid?'attend':'relief');
      log('assign',{id,patient,other:second,point,task:movingToAid?'attend':'relief'});
      if(board.atPost(spot(id))&&attending(second)&&note.held===null)note.held=frame.now;
      return true;
    }
