      if(!arrived.has(id)&&queued){
        const stage=line.indexOf(id),prior=line[stage-1],b=shaftState.below[id];
        need(stage>0&&b,'member not staged');
        if(!arrived.has(prior)){
          witness('wait-in-shaft',{id,prior,stage});return true;
        }
        if(b.gaveUp)return true;
        if(b.due!==null&&frame.now<b.due){
          if(!b.reported){witness('still-climbing',{id,due:b.due});b.reported=true;}
          return true;
        }
        if(b.due!==null){b.depth=5;b.ready=true;b.due=null;}
        const rise=prone.has(id)?Math.floor(p.speed/2):0;
        if(rise){prone.delete(id);witness('stand',{id,feet:rise});}
        if(!b.ready){
          const test=passage(deal.seed,id,++b.attempt,p.mod.Athletics);
          if(test.damage){
            a.hit(test.damage,day.rd[i]);prone.add(id);
            b.gaveUp=b.attempt>deal.retries||a.hp<=3;
            witness('late-climb',{...test,after:health(a),gaveUp:b.gaveUp});
            return true;
          }
          if(test.result==='slow'){
            b.due=frame.now+600;
            witness('late-climb',{...test,due:b.due});return true;
          }
          b.ready=true;
          witness('late-climb',{...test});
        }
        const step=deployment(area,deal.grid,summit,pc[i],blocked(),activeEnemies().map(t=>t.xy),!deal.tight);
        const debt=2*b.depth,feet=debt+(step?.used??0);
        let spent=0;
        if(feet+rise>p.speed&&step&&feet+rise<=2*p.speed){
          const bonus=i===3&&day.lv>=2&&a.bonus;
          own(i,id,'Dash',ref(bonus?'Cunning Action':'Dash'),()=>({id,feet,bonus:!!bonus}),bonus?'bonus':'main');
          if(bonus)a.bonus=false;else dashed=true;
        }else if(!step||feet+rise>p.speed){
          spent=Math.min(Math.max(0,debt-10),10*Math.floor((p.speed-rise)/10));
          b.depth-=spent/2;
          witness(step?'close-gap':'blocked-shaft',{id,stage,spent,rise,depth:b.depth,
             atMouth:activeEnemies().filter(t=>!distCell(t.xy,summit)).map(t=>t.id)});
          return true;
        }
        pc[i]=step.path.at(-1);b.depth=0;
        arrived.add(id);
        witness('emerge',{id,stage,position:pc[i],path:step.path,feet,speed:p.speed,prior,dashed,debt,rise});
      }
      need(arrived.has(id),'inactive climber acted');
