"""Join a voluntary pre-roll decision and a real, paid ally response in T17."""

from pathlib import Path

from strength.adventure import lily_rights
from strength.adventure.chain_catalog import require

if __package__:
    from . import lily_aim as focus
else:
    import lily_aim as focus
HERE = Path(__file__).parent
STYLES = (
    "capacity",
    "care",
    "watch",
    "ready",
    "continue",
    "later",
    "stop",
    "oneRisk",
    "last",
)


def overlay(rule, cover="edge"):
    require(rule in STYLES and cover in ("edge", "protect"), "unknown pressure")

    def apply(volume, script, folder):
        dest, d = focus.inputs(cover)(volume, script, folder)
        patch = lily_rights.prior.sim.race.sim.patch
        scene = folder / "scene"
        (scene / "lily_backup.mjs").write_bytes((HERE / "lily_backup.mjs").read_bytes())
        patch(
            scene / "lily_visit.mjs",
            [
                (
                    "import { enhance,",
                    "import {willing,hit as suffered} from './lily_backup.mjs';\nimport { enhance,",
                ),
                (
                    "const unhurt = (a) => a.hp > 24;",
                    "const unhurt = (who,a) => willing(who,a);",
                ),
                (
                    "const a = crew.find(unhurt);",
                    "const a = crew.find(actor=>unhurt(who,actor));",
                ),
                ("if (crew.some(unhurt))", "if (crew.some(actor=>unhurt(who,actor)))"),
                (
                    "  if(support)enhance(who,crew,a);",
                    """  if(support)enhance(who,crew,a);
  if(!unhurt(who,a)){who.note('committed-last-aid');return false;}
  who.note('agreed-to-try',a.id,a.hp,a.card.hp,who.observed??0);""",
                ),
                (
                    "    a.hp -= hit;\n    a.rev++;\n    who.used.injury += hit;",
                    "    suffered(who,a,hit);",
                ),
                (
                    "  let beforeLong = null;",
                    "  if(mode==='nextDay')mode='recoverable';let beforeLong=null;",
                ),
            ],
        )
        # Rank the choice to use Enhance Ability after reserving a sole
        # affordable rescue. Never pay a slot or retreat on a failed quote.
        patch(
            scene / "lily_augment.mjs",
            [
                (
                    "export function enhance(",
                    "import {willing as passes} from './lily_backup.mjs';\nexport function enhance(",
                ),
                (
                    "  const paid = session.cast(actor, 'Enhance Ability', 2);",
                    """  if(session.plan!=='capacity'){
    const [r,source]=session.options(actor,'Enhance Ability',2)[0];
    const balance=source==='slot'?actor.slots:actor.stock;
    const index=source==='slot'?r-1:source;
    assert.ok(balance[index]>0);
    const shadow={...actor,slots:actor.slots.slice(),stock:{...actor.stock}};
    (source==='slot'?shadow.slots:shadow.stock)[index]--;
    assert.equal(balance[index],(source==='slot'?shadow.slots:shadow.stock)[index]+1);
    const projected=Object.create(session);
    projected.actors=crew.map(a=>a===actor?shadow:a);
    if(!passes(projected,worker===actor?shadow:worker)){
      session.note('reserve-healing',actor.id);return false;
    }
  }
  const paid = session.cast(actor, 'Enhance Ability', 2);""",
                ),
            ],
        )
        mode = rule if rule != "later" else "watch"
        patch(
            scene / "lily_panel.mjs",
            [
                (
                    "  who.forecast=site.forecast;",
                    f"  who.plan='{mode}';who.beforeNext={str(rule != 'later').lower()};assert.ok(who.actors.every(t=>t.card.hp>=32));who.forecast=site.forecast;",
                )
            ],
        )
        patch(
            d,
            [
                ("let ep, forecast, trail;", "let ep, forecast, trail, help;"),
                (";trail=null;", ";trail=null;help={};"),
                (
                    "    trail = trace(y, cards, ep, engine, seed, road);",
                    """    const t=y.trace;
    const nth=k=>t.filter(e=>e[1]===k);
    assert.equal(nth('committed-last-aid').length,0);
    const requests=nth('agreed-to-try'),rescued=nth('recovered-immediately');
    assert.equal(requests.length,y.spent.tried);
    help={tryBelow:requests.filter(e=>e[3]<=24).length,
      knownBelow:requests.filter(e=>e[3]<=e[5]).length,
      rescue:rescued.length,saves:rescued.filter(e=>e[3]==='0').length,
      worker:rescued.filter(e=>e[2]==='0').length,
      held:nth('reserve-healing').length,groups:Number(rescued.length>0),
      repeated:Number(rescued.length>1),several:Number(rescued.length>=5),
      onLow:rescued.filter(e=>2*e[5]<=cards[Number(e[2])].hp).length,
      wounds:rescued.filter(e=>e[4]==='Cure Wounds').length,
      word:rescued.filter(e=>e[4]==='Healing Word').length,
      lay:rescued.filter(e=>e[4]==='lay').length,
      spark:rescued.filter(e=>e[4]==='spark').length,
      light:rescued.filter(e=>e[4]==='light').length,
      focus:rescued.filter(e=>e[4]==='focus').length,
      waitSeconds:y.at-site.now,
      short:y.spent.short,remains:y.snapshot.filter(e=>e.hp>0).reduce((n,e)=>n+e.hp,0)};
    trail = trace(y, cards, ep, engine, seed, road);""",
                ),
                (
                    "        entry.usage??={};",
                    """        entry.support??={};
        for(const k of Object.keys(help))entry.support[k]=(entry.support[k]??0)+help[k];
        entry.usage??={};""",
                ),
            ],
        )
        return dest, d

    return apply


def run(
    people,
    volume,
    doses,
    work,
    n,
    rule,
    cover="edge",
    *,
    ids=focus.CASES,
    seed=53000000,
):
    focus.lily_deal.run(
        people,
        volume,
        doses,
        work,
        n,
        focus=ids,
        seed=seed,
        limit=7,
        overlay=overlay(rule, cover),
    )
