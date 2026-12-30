// One documented preparation turn, after the last rest and before meeting
// Syranna. The control spends the same six seconds. No time is removed from
// a running initiative track. No free re-cast inside the scenario.
const side=process.env.PRELUDE;
need(['none','old','new'].includes(side)&&level===9,'unknown prelude');
const owner=member('wizard').actor;
const before={level,printing:side==='new'?newSource:oldSource,intelligence:owner.p.stat[3],
              hitDice:owner.hd,uses:side==='new'?owner.p.pb:0,bonus:true,spend:2,incapacitated:!owner.hp};
need(owner.p.cls==='Wizard'&&owner.p.pb===4&&owner.hd===level&&owner.temp===0&&owner.bonus,'wrong wizard');
const random=new Dice(createHash('sha256').update(JSON.stringify(['imaskar/prelude',seed,level])).digest().readUInt32LE());
const grant=side==='none'?null:invigorate(before,{feet:0,willing:true,visible:true,temp:owner.temp},n=>random.die(n));
if(side!=='none'){
  need(grant&&grant.accepted&&!grant.after.bonus,'unpaid prelude');
  owner.hd=grant.after.hitDice;
  owner.temp=grant.temp;
}
const prelude={side,seconds:6,hp:owner.hp,before,grant};
