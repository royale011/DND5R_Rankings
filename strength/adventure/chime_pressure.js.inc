  // No spell receives a free pass through Dread Counterspell. The
  // body and all paid high slots are those of the original expedition.
  function forceSave(id,name,rank,playerDC) {
    const a=pc(id);
    const conf=rules[name];
    if(!conf||!alive()||legendary<=0||!see(id)||range(id)>conf.range||
       id!==conf.actor||rank<conf.level||!a.prepared.has(name))throw Error('invalid saving throw offer');
    if(playerDC!==8+a.p.pb+a.p.prime)throw Error('wrong caster');
    const previous=legendary;
    const denied=counterspell(id,rank);
    const record={id,round,turn,name,rank,dc:playerDC,prior:previous,beforeHp:hp,denied};
    // Under these two declared defenses, Vecna always resists a failed
    // transformation or banishment, and never lets the last save become
    // a free pass. The direct damage case below can instead deal damage.
    if(conf.concentration)a.con='';
    if(!denied){
      const bonus=Number(row.save?.[conf.stat]??Math.floor((row[conf.stat]-10)/2));
      const die=dice.begin('save',id,name).die(20);
      const failed=die+bonus<playerDC;
      const rays=10+3*(rank-6);
      const tolerate=name==='Disintegrate' && defense==='hold' && legendary===1 && hp>40+6*rays;
      const spend=failed&&!tolerate;
      Object.assign(record,{bonus,stat:conf.stat,die,failed,tolerate,spend});
      if(spend)--legendary;
      if(failed&&!spend){
        if(!tolerate)throw Error('missing resolution');
        const raw=dice.begin('ray',id).sum(rays,6)+40;
        record.damage=raw;
        applyDamage(id,name,[['force',raw,true]]);
      }
    }
    note('challenged',{...record,left:legendary,afterHp:hp});
  }
