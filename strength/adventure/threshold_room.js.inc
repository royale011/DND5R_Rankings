  // Only the version with a loose, lit stone at the exposed edge offers this action.
  // Seeing the doorway does not by itself reveal an item or open a new turn.
  const plan = h.situation.threshold;
  const border = [170,85,5];
  const corner = [172.5,87.5,5];
  const exposed = [152.4,112.4,0];
  const outside = h.action(
    'threshold-compare', ref,
    o => plan === 'edge' && o.actorId === id && able(id) && high() && !room && !identified &&
      at(id) === 'dens/3' && example && lease() && channelFree(id,'main') &&
      clear(border,cells[6]) && segment(corner,exposed) ? [{}] : [],
    ok, ctx => {
      assert.ok(example && holder(stone) === null && at(stone)===nodes[6] && h.situation.object==='loose');
      identified = true;
      now('edge-check',{token:ctx.actionId,source:example,corner,exposed,point:border,feet:rule.distance(border,cells[6])});
    },
  );
  const guarded = h.action(
    'threshold-cover','5etools-src/data/actions.json#/action/11',
    o => plan==='evade' && ableTo(o) && depth===0 && arrived.t===clock() && channelFree(id,'main') ? [{}] : [],
    ok, ctx => {
      pc.dodge=true;
      now('dodge',{token:ctx.actionId,point:pc.point.slice()});
    },
  );
  function pauseInRoom(v) {
    if (plan === 'evade') return find(v,guarded.id);
    if (plan === 'assess' && !identified) return find(v,survey.id);
    return undefined;
  }
