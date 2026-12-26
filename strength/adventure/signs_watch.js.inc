  // The referee may know what an action does. Construct the small, immutable
  // public view before the check or effect, and put truth in a separate log.
  const visibleBloodied=(who,id)=>who!==id && able(who) && actor(who).hp*2<=actor(who).p.hp;
  function consider({id, spell, target, afterStrike, components, fees}) {
    if(!fees.length||!visible(MAGE).includes(id))return false;
    const feet=distance(MAGE,id);
    const active=world().spirit==='shell';
    const gate={casting:true,seen:true,path:true,feet,v:!!components.verbal,s:!!components.somatic,
      m:!!components.materials.length,able:mageAble(world()),hand:true,reaction:!world().mage.reactionUsed,slot:true};
    if(!canInterrupt(gate))return false;
    const peers=visible(MAGE).filter(t=>t!==id);
    // Only a public wound and another standing opponent. Not patient identity,
    // exact health, who is a spellcaster, future order or their actions.
    const wounded=peers.filter(t=>!able(t)||visibleBloodied(t,id));
    const cues={guarding:active,afterStrike,witnessedCasualty:wounded.length>0,
      anotherThreat:peers.some(t=>able(t)&&!wounded.includes(t))};
    const onPillar=target!==null&&world().pillars.some(p=>p.id===target);
    const disclosure=['name','target'].includes(POLICY)?POLICY:'quiet';
    const notice=impression(cues,disclosure,disclosure==='name'?spell:disclosure==='target'?onPillar:null);
    const choice=decide(POLICY,notice);
    logAt('notice',{id,gate,notice,choice,truth:{spell,target,onPillar},rank:fees[0]});
    return choice==='counter';
  }
