// Guard an explicitly reviewed ordinary sight line on a declared board. This
// cannot establish geometry, lighting, a special sense, or inability to see.
// Return undefined if the board's proof no longer applies to this exact pair.
const clearConcentration = new Set(['Bless','Spirit Guardians','Fly','Haste','Hold Person','Hold Monster',
  'Hypnotic Pattern','Entangle','Fear','Banishment',"Hunter's Mark"]);
const marked=(a,keys)=>keys.some(k=>a?.[k]||a?.special?.[k]);

export function ordinaryArenaSight(sightRef, lineIsEstablished){
  if(typeof sightRef!=='string'||!sightRef||typeof lineIsEstablished!=='function')throw Error('missing ordinary sight evidence');
  return {sightRef,canSeeAttacker(hit){
    const {day,defender,attacker}=hit;
    if(!defender||!attacker||!day.party.includes(defender)||lineIsEstablished(hit)!==true)return;
    if(marked(defender,['blind','blinded','unconscious','obscured','visionBlocked','splicerBlindUntil'])||
       defender.sight===false||defender.special?.sight===false||
       marked(attacker,['hidden','invisible','obscured','barrier','sealed','shifted','board','parityHellDark'])||
       marked(day,['darkness','fog','smoke','obscured','visionBlocked']))return;
    // The participating base builds' named non-obscuring concentrations are
    // harmless to the declared line. Unbound concentration (including Web or
    // a wall) or secondary concentration needs its own effect/line evidence.
    if(day.party.some(a=>a.con&&!clearConcentration.has(a.con)||a.special?.secondCon))return;
    return true;
  }};
}
