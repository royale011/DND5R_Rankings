"""Use the same pre-gala caster, with a paid level-one Mage Armor on the actual runner."""

from pathlib import Path

from . import gemstone_audit as ledger
from . import gemstone_batch as gem
from . import gemstone_service as service
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
SPELL = "4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7"
SEATS = {"base": "Ref", "skip": "Wizard", "ward": "Wizard"}


def build(root, plan, staff):
    p = (service.code if staff else gem.build)(root, plan)
    require(
        p.name == ledger.EDITIONS["service" if staff else "gallery"][plan],
        "changed encounter",
    )
    f = opened(p)
    page = f["museum.mjs"].decode()
    start = page.index("  party=openParty(")
    end = page.index("  need(party.actors.every", start)
    change(
        f,
        "museum.mjs",
        [
            (
                "const {openParty}=await",
                """const {createCastingInventory}=await load('casting_inventory');
const {endTurn}=await import(pathToFileURL(resolve(nativeDir,'runtime/standard/tier-adventure-days/trial/healing.mjs')).href);
const {openParty}=await""",
            ),
            (page[start:end], (HERE / "gala_armor.js.inc").read_text() + "\n"),
            ("(face+3>=13)===(damage>0)", "(face+3>=armorTicket.ac)===(damage>0)"),
            (
                "(face+3>=ac)===(damage>0)",
                "ac===armorTicket.ac&&clock()<armorTicket.ends&&(face+3>=ac)===(damage>0)",
            ),
            ("foot:balance(),watchDuty:", "ward:armorTicket,foot:balance(),watchDuty:"),
        ],
    )
    return seal(root / "museum-code", f)


def driver(plan, staff):
    return (service.driver if staff else gem.driver)(plan).replace(
        "foot:r.foot,", "ward:r.ward,foot:r.foot,"
    )


def starts(cards):
    for plan in ("grasp", "none"):
        for alt in (False, True):
            for q in gem.gate.seat.candidates():
                for n in range(gem.gate.seat.batch.RUNS):
                    source = gem.gate.prefix.trial(
                        q, n, cards, alt, climbs=64, inspire=plan
                    )
                    yield (
                        (q["seed"], n, "alternating" if alt else "square", plan),
                        q,
                        source,
                    )


def group(key, role, q):
    staff = "relief" in q["expedition"]
    tag = ("ward-" if role == "ward" else "") + ("service" if staff else "gallery")
    return tag + "-" + key[-1]
