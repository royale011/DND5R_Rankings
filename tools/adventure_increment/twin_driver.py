"""Compose the isolated fixed-gate pair trial. Never run a second world on an unverified continuation."""

from pathlib import Path
from pair_plan import RUNNER, sha
from strength.adventure.chain_catalog import require

HERE = Path(__file__).parent


def build(source):
    require(sha(source) == RUNNER, "driver needs a new proof")
    body = source.read_text()
    header = body[: body.index("async function play(query)")]
    header = header.replace(
        "function trackCasts(h,picks){", "function trackCasts(h,picks,peer=null){"
    ).replace(
        "      inside=true;",
        "      if(peer)peer.authorize(i,args);\n      inside=true;",
    )
    require(header.count("peer.authorize") == 1, "nested debit")
    active = body[body.index("async function play(query)") : body.index("const tasks=")]
    active = active.replace(
        "async function play(query){",
        "async function play(query,peer=null){\n  const create=tick();",
    )
    active = active.replace(
        "  const settle=trackCasts(h,picks);",
        """  const linked=peer?parallel(h,peer,query,openSecond(peer)):null;
  const settle=trackCasts(h,picks,linked);
  emitTiming.create+=tick()-create;
  emitTiming.executions++;
  sample={other:false,bag:[]};
  const auditRolls=recordFormation(h.day,logOrder,sample.bag);""",
    )
    active = active.replace(
        """  result.casting=settle(query,begin,end,s.audit(),result);
  return result;""",
        """  const checkAt=tick();
  const events=s.audit();
  result.casting=settle(query,begin,end,events,result);
  const rolls=auditRolls();
  emitTiming.settle+=tick()-checkAt;
  const paired=linked?linked.confirm(t.history,events,result):null;
  sample=null;
  return [[query,result,rolls],...(paired?[[peer,paired,rolls]]:[])];""",
    )
    require(
        "linked.confirm" in active and "return result;" not in active, "lost validation"
    )
    return (
        header
        + (HERE / "actual_dice.inc").read_text()
        + (HERE / "paired.inc").read_text()
        + active
        + (HERE / "twins.inc").read_text()
    )
