  // One party on site; never pay an absent courier's companions remotely.
  fieldTask('replace-arrows','village',id=>trip.town?.buyer===id&&trip.town.paid===null&&wholeAtShop(),600,ctx=>{
    need(shop(ctx.startedAt)===ctx.startedAt&&trip.received<=ctx.startedAt,'before acceptance');
    return [];
  },p=>{
    const bill=trip.town;
    need(bill.cp<=bill.available&&bill.units.length>0,'debt');
    for(const unit of bill.units){
      need(held(unit.pack)===unit.holder&&at(unit.holder)==='village'&&stock[unit.name]===unit.before,'absent owner');
      stock[unit.name]=20;
    }
    bill.paid=p.at;bill.start=p.start;bill.balance=bill.available-bill.cp;
  });
  function restock(){
    need(!driver&&trip.received&&wholeAtShop()&&ids.every(i=>here(i,'village')),'absent buyer');
    const units=[];
    for(const [name,holder,pack]of [['arrows','rogue','Arrows (20)'],['reserve','wizard','ref-ammo']]){
      const before=stock[name];
      if(before===undefined||before===20||held(pack)!==holder)continue;
      need(Number.isInteger(before)&&before>=0&&before<20,'invalid supply');
      units.push({name,holder,pack,before,bought:20,leftAtShop:before});
    }
    const cp=item('Arrows (20)').cp*units.length;
    const buyer=ids[0];
    trip.town={buyer,issued:trip.received,available:ids.length*1000,units,cp,paid:null,balance:ids.length*1000};
    if(!units.length)return;
    const next=shop(Math.max(s.now,s.nextOwnTurnAt(buyer)));
    wait(next);
    paidRoad('replace-arrows');
    need(trip.town.paid===s.now,'unpaid');
  }
