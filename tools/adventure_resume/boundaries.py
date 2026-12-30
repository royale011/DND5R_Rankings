"""First point that can change the decision when only the use of slots changes."""

import branch
import trials

from strength.adventure.chain_catalog import require

edit = branch.edit


def prepare(cache, site, out):
    # The transition graph is the same. Only the scheduling predicate changes.
    out.mkdir(parents=True, exist_ok=True)
    require(site.resolve() == out.resolve(), "use one sealed runtime")
    for day in ("doors", "2E"):
        text = branch.script(cache, day)
        text = edit(
            text,
            "if(name==='turn'&&id==='cleric'&&choice?.route==='slot'&&",
            "if(delta.count()>offset&&name==='turn'&&id==='cleric'&&choice?.route==='slot'&&",
        )
        text = edit(
            text,
            "if(mark)assert(mark.live&&(!mark.reading||mark.pos===mark.cut)",
            "if(mark&&mark.reading)assert(mark.live&&mark.pos===mark.cut",
        )
        text = edit(
            text,
            "   if(resume){",
            """   if(source&&!source.edge){
     assert.equal(mode,'orders');
     assert(!('orders'in source.prior.first));
     assert(!source.prior.paid.length);
     send(folder+'/orders.gz',{...source.result,journal:{...source.prior,mode}});
     rates.push([mode,0,0]);
     continue;
   }
   if(resume){""",
        )
        text = edit(
            text,
            "assert.equal(source.edge.at,result.journal.tests[0][1]);",
            """source.result=result;
     const event=result.journal.first.orders;
     assert.equal(!!source.edge,event!==undefined);
     if(source.edge){
       assert.equal(source.edge.at,result.journal.tests[event][1]);
       assert.equal(source.edge.offset,event);
     }""",
        )
        text = edit(
            text,
            " const start={at:p.result().at,actors:actors(),log:hash(day.session.audit()),cause:stop};",
            """ const approachEnd=p.result().at;
 const start=recordStage('approach-report',()=>({at:approachEnd,actors:actors(),log:hash(day.session.audit()),cause:stop}));""",
        )
        text = edit(
            text,
            "const aims=day.result().history.filter(e=>e.kind==='open-space');",
            "const aims=recordStage('approach-aims',()=>day.result().history.filter(e=>e.kind==='open-space'));",
        )
        (site / (day + "-order.mjs")).write_text(text)


def run(world, dest, ids):
    return trials.one(world, dest, ids, ("parent", "orders"), extension="-order")
