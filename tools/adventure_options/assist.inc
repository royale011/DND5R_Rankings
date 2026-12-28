  // Verbal assistance on the same abutment. Check the helper's real
  // proficiency, hearing, action, position and next turn.
  let helpTurn=null;
  const helper='cleric';
  const canAssist=id=>id!==helper&&canTalk(helper)&&canTalk(id)&&member(helper).actor.p.trained.has('Persuasion');
  action('offer-help','213',o=>o.actorId===helper&&!helpTurn&&heardPrice(o)&&!tried&&
    canAssist(o.briefing.authorizer)?[{target:o.briefing.authorizer}]:[],
    ()=>({channel:'main',duration:0,occupancy:6,payment:null}),ctx=>{
      const id=ctx.attempt.target,t=turn.currentTurn(helper);
      check(t&&canAssist(id)&&!tried&&!helpTurn,'no time to assist');
      return ok([],[{skill:'Persuasion',turn:t.id,target:id,at:clock(),sourceRef:'XPHB:actions#/action/21'}]);
    },(ctx,d)=>{helpTurn=d.information[0];});
  const assist=id=>!!helpTurn&&helpTurn.target===id&&turn.lastOwnTurn(helper)?.id===helpTurn.turn&&
      canAssist(id)&&!tried;
