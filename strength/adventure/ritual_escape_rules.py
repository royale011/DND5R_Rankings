"""Install opt-in hooks on copies of the two 3E files, not on the parent edition."""
from .native_edition import once


def _patch(file, edits):
    src = file.read_bytes()
    for old, new in edits:
        src = once(src, old, new)
    file.write_bytes(src)


def install(adv):
    _patch(adv/'ritual.mjs', [
        (b"evacuation='near',...extra}={}){", b"evacuation='near',...extra}={},escapeFactory=null){"),
        (b'  const edges=path.map', b'  const escape=escapeFactory?.({evacuation});\n  escape?.map(path);\n  const routeRef=escape?.sourceRef??REF;\n  const edges=path.map'),
        (b'feet,sourceRef:REF}', b'feet,sourceRef:routeRef}'),
        (b"held('intel','scout'),held('dragon-mask','severin')", b"held('intel','scout'),held('dragon-mask','severin'),...(escape?.entities??[])"),
        (b"testRefs,observes:['received','engagement','custody','deployment']", b"testRefs:[...testRefs,...(escape?.testRefs??[])],observes:['received','engagement','custody','deployment',...(escape?.fields??[])]"),
        (b"sourceRef:REF,...data", b"sourceRef:routeRef,...data"),
        (b"    return apply([movement('junction','pens',force,ctx.positions)", b"    if(escape)return apply(escape.columns(ctx),{intercept:false});\n    return apply([movement('junction','pens',force,ctx.positions)"),
        (b'if(engaged)return;', b'if(engaged||escape)return;'),
        (b"e.to==='pens'||e.to==='threshold'", b"e.to==='pens'||escape&&e.to==='winch'&&o.visible.escortDefeated||e.to==='threshold'"),
        (b"['briefing','pens','threshold','temple'].includes(e.to)", b"(['briefing','pens','threshold','temple'].includes(e.to)||escape&&e.to==='winch')"),
        (b"world('escort-walk',ctx=>{\n", b"world('escort-walk',ctx=>{\n    if(escape)return escape.escort(ctx);\n"),
        (b"},(ctx,d)=>{if(d.payload.to==='exit-tunnel')later('escort-walk'", b"},(ctx,d)=>{if(escape)return escape.next(ctx,d);if(d.payload.to==='exit-tunnel')later('escort-walk'"),
        (b"released=true;later('escort-walk',ctx.now+6,{to:'exit-tunnel'});", b"released=true;if(escape)escape.depart(ctx.now);else later('escort-walk',ctx.now+6,{to:'exit-tunnel'});"),
        (b'  const members=binding.picks.map', b'''  const travel=(from,to)=>Math.ceil(6*need(edges.find(e=>e.from===from&&e.to===to),'unbound escape leg').feet/binding.commonerSpeed);
  escape?.bind({action,world,at,holder,custody,ok,no,apply,movement,later,prisoners,ids,force,state,travel});
  const members=binding.picks.map'''),
        (b'ritual:{variant,edition},scene:', b'ritual:{variant,edition,...(escape&&{crosscut:true})},scene:'),
        (b"scout can supply a report for the allied detachment.'},", b"scout can supply a report for the allied detachment.',...escape?.briefing},"),
        (b'return {at:z,...(z===', b'return {at:z,...escape?.sense(z),...(z==='),
        (b"sourceRef:REF+'#allied-withdrawal'", b"sourceRef:escape?routeRef+'#intake-closes':REF+'#allied-withdrawal'"),
        (b"ids.every(id=>at(id)==='temple')&&!state().started", b"(escape?.canStart()??ids.every(id=>at(id)==='temple'))&&!state().started"),
        (b's.nativeActive||stopped()', b"(s.nativeActive&&(!escape||at(id)!=='winch'))||stopped()"),
        (b"if(!st.started)missing.push({part:'*',", b"if(!st.started)missing.push({part:escape?'stop':'*',"),
        (b'...h.coverage.limits,...limits', b'...h.coverage.limits,...(escape?[...limits.slice(0,2),...limits.slice(3,-1),...escape.limits]:limits)'),
    ])

    _patch(adv/'ritual_turns.mjs', [
        (b'{variant,edition,...rest}', b'{variant,edition,crosscut=false,...rest}'),
        (b"const temple=id==='3e-temple'&&zone==='temple', escort=id==='3e-escort'&&zone==='pens';", b'''const temple=id==='3e-temple'&&zone==='temple', escort=id==='3e-escort'&&zone==='pens';
    const at=id=>positions.find(p=>p.id===id)?.at;
    const divided=crosscut&&temple;
    const participants=roster.flatMap((m,i)=>at(m.id)===zone?[i]:[]);'''),
        (b'roster.every(m=>positions.some(p=>p.id===m.id&&p.at===zone))', b"participants.length>0 && roster.every(m=>at(m.id)===zone||divided&&at(m.id)==='winch')"),
        (b"day.choices(roster.map((_,i)=>i)).length", b'day.choices(participants).length'),
        (b'return {arena,foes,options:', b'return {arena,foes,...(divided&&{participants}),options:'),
        (b"          if(!everUnknown)summoned=progress>=10;", b"""          if(!everUnknown)summoned=progress>=10;
          const effect=crosscut&&(summoned?'summoning-completed':!everUnknown&&inadequate===2?'portal-collapsed':null);"""),
        (b"...(permanent?[obs('summoning','site','irrecoverable')]:[])],sample)",
         b"...(permanent?[obs('summoning','site','irrecoverable')]:[]),...(effect?[obs('summoning','portal',effect)]:[])],sample)"),
        (b"'site','flight','guide','control'", b"'site','flight','guide','control','portal'"),
    ])
