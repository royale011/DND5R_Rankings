"""Support-cost controls. Only the amount paid on an actual emergency lay changes."""

from strength.adventure import lily_rights
from strength.adventure.chain_catalog import require

if __package__:
    from . import lily_backup as rescue
else:
    import lily_backup as rescue

ELIGIBLE = (0, 266, 305, 337, 463)
CONFIG = {
    "watch": ("watch", False),
    "watch1": ("watch", True),
    "press": ("continue", False),
    "press1": ("continue", True),
    "stop": ("stop", False),
    "once": ("oneRisk", False),
    "care": ("care", False),
}


def variant(rule):
    tag, point = CONFIG[rule]

    def derive(volume, script, folder):
        dest, d = rescue.overlay(tag)(volume, script, folder)
        patch = lily_rights.prior.sim.race.sim.patch
        scene = folder / "scene"
        patch(
            scene / "lily_recovery.mjs",
            [
                (
                    "    const size = kind === 'lay' ? Math.min(a.stock.lay, b.card.hp - b.hp) : 1;",
                    f"""    const size=kind==='lay'&&!(b.hp===0 && {str(point).lower()}) ? Math.min(a.stock.lay,b.card.hp-b.hp):1;
    if(kind==='lay'){{assert.ok(a.card.levels.Paladin===5 && size>0&&size<=a.stock.lay);this.note('touch',a.id,b.id,b.hp,size,a.stock.lay);}}""",
                )
            ],
        )
        patch(
            d,
            [
                (
                    "waitSeconds:y.at-site.now,",
                    """waitSeconds:y.at-site.now,
      emergency:nth('touch').filter(e=>!e[4]).reduce((sum,e)=>sum+e[5],0),
      ordinary:nth('touch').filter(e=>e[4]>0).reduce((sum,e)=>sum+e[5],0),
      deliberate:requests.filter(e=>e[3]===1).length,
      minLay:nth('touch').filter(e=>!e[4]&&e[5]===1).length,
      peakCount:rescued.length**2,""",
                )
            ],
        )
        return dest, d

    return derive


def run(people, volume, doses, work, n, rule, seed=53000000):
    require(rule in CONFIG and seed in (53000000, 56000000), "source or seed")
    rescue.focus.lily_deal.run(
        people,
        volume,
        doses,
        work,
        n,
        focus=ELIGIBLE,
        seed=seed,
        limit=4,
        overlay=variant(rule),
    )
