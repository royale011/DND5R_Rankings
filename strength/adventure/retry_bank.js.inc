      const exitPlan=coverAt(s,W,'bank',by,()=>form.active()&&a.hp>0&&i===45&&!dc&&!watch.visible(i)&&!watch.poison(),()=>{
        assert.ok(use(hide.id));
        const e=hides.at(-1),rec=s.turns().at(-1);
        turns.push([rec.at,45,45,rec.moved,rec.movementBudget]);
        if(!join.first)s.session.advanceTo(s.session.nextOwnTurnAt(W));
        watch.act(i,watch.log.at(-1).round+1);
        assert.ok(a.hp && !watch.visible(i) && !watch.poison());
        return {token:e.id,at:e.at,signal:dc?'success':'failure'};
      });
      assert.ok(exitPlan==='complete'||exitPlan==='out-of-time');
