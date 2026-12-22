    postAt(point){
      need(board.atPost(point)&&!enteredPost,'crossing required');
      return sentries.filter(t=>t.e.hp>0&&board.line(point,t.xy.slice(0,2),true,true)).map(t=>({
        id:t.id,mod:-1,point:t.xy.slice(0,2),weapon:t.name==='Goblin Boss'?'javelin':'bow'
      }));
    },
    scoutArrival(v){need(!advance&&!enteredPost,'already seen');advance=v;},
    newApproach(){need(!advance&&!enteredPost,'not a fresh approach');freshLook=true;},
