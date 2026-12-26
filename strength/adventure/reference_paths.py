"""Where the selected ordinary actor actually gets a short-rest benefit."""

from pathlib import Path
from types import SimpleNamespace

from strength.storage import ROOT

from .chain_catalog import require
from .field_profiles import packet_rows
from .landro_return import Stream
from .live_pilot import sha
from .relay_march import Rest
from .relay_profile import Profile
from .rescue_targets import Casualty
from .watch_recovery import Care

HERE = Path(__file__).parent
BANK = ROOT / "docs/work-notes/ironrot-bank-20261219/allocation.csv"
# These are audit boundaries, not guesses that all other cases cost zero.
SITES = {
    "1A": (
        "both",
        "town_dice.py town_ledger.py scout_verify.py",
        "路口、击昏、营地或囚室按实际休息核对。",
    ),
    "1B": (
        "long",
        "seagrow_rescue.py fungi.mjs",
        "菌洞主路线完成过夜长休。未用短休代替。",
    ),
    "1E": (
        "separate",
        "survival_gate.py recovery_episode.mjs expedition_policy.mjs stone_tooth.mjs",
        "普通替补沿用 outfitted。另有山门短休对照，参加者与此组不同。",
    ),
    "2A": (
        "combat",
        "aftermath_town.py giants.mjs",
        "城镇交战和急救。未接入受伤替补短休。",
    ),
    "2D": (
        "before",
        "aid_edition.py harbor_teams.py storm.mjs storm_cove_policy.mjs cove_briefing.mjs",
        "火场后的停歇早于洞中交战。另有法师研读对照。",
    ),
    "4A": (
        "combat",
        "aftermath_ice.py icecrown_finish_policy.mjs",
        "前室和追击连续结算。未在两室间休息。",
    ),
    "4D": (
        "dedicated",
        "aftermath_shop.py daystart_route.mjs daystart_hooks.js.inc cordon_muster.js.inc",
        "前段由游荡者受伤，另计伤者的治疗祷言收益和实际花骰。",
    ),
    "4E": (
        "before",
        "ritual_sides.py dismantle.mjs dismantle_policy.mjs",
        "同调和外洞短休。阳台反击只打实际施法者，普通替补没有该施法路径。",
    ),
    "pyarados": (
        "pool",
        "watch_day.py watch_recovery.py relay_march.py relay_profile.py",
        "民团主组有 13d8。spareDice 留作无骰对照。",
    ),
    "colossus": (
        "pool",
        "reclaim_pause.py relay_march.py relay_profile.py",
        "取件前各用本人的骰池。expended 另列。",
    ),
}
# No ordinary seat is bound by these scenario entry points. A call to a
# short-rest authority in a class-only test is not evidence of a Ref payment.
OTHER_ENTRY = {
    "1C": ("museum.mjs", True),
    "1D": ("raid_retreat.mjs", False),
    "2B": ("machines.mjs", True),
    "2C": ("memory_hearing.mjs", False),
    "2E": ("doomvault.mjs", True),
    "3A": ("steading.mjs steading_guide.mjs", True),
    "3B": ("plague_cavern_policy.mjs", True),
    "3C": ("allies_fleet.mjs", False),
    "3D": ("breach.mjs", False),
    "3E": ("ritual.mjs ritual_escape.mjs", False),
    "4B": ("parley.mjs", True),
    "4C": ("evacuation_column.mjs", False),
}
for name, (path, has_period) in OTHER_ENTRY.items():
    SITES[name] = (
        "entry-rest" if has_period else "entry",
        path,
        ("入口包含短休处理。" if has_period else "此入口未见受伤替补的短休处理。")
        + "尚无该入口的整日普通替补花骰记录。",
    )
LEVELS = {
    "1A": "1/2",
    "1B": "2",
    "1E": "3",
    "2A": "5",
    "2D": "10",
    "4A": "19",
    "4D": "17",
    "4E": "20",
    "pyarados": "13",
    "colossus": "13",
}


def audit_bank():
    import csv

    with BANK.open(encoding="utf-8-sig") as f:
        groups = list(csv.DictReader(f))
    keys = list(dict.fromkeys(t["key"] for t in groups))
    require(set(SITES) <= set(keys), "task roster changed")
    for key in keys:
        rows = [v for v in groups if v["key"] == key]
        status, source, detail = SITES.get(
            key,
            (
                "open" if rows[0]["status"] == "reference" else "candidate",
                "",
                "本次未确认新版整段的受伤替补短休。",
            ),
        )
        paths = source.split()
        if key in OTHER_ENTRY:
            import re

            text = "\n".join((HERE / t).read_text() for t in paths)
            require(
                not re.search(
                    r"""['"]Ref['"]|Ref:[0-9]|ordinary_seat|bindReference|referenceRow""",
                    text,
                ),
                "review new reference seat",
            )
            require(
                bool(
                    re.search(
                        r"""['"]short-rest['"]|\.begin\(.*'short'|restAll\(""", text
                    )
                )
                == OTHER_ENTRY[key][1],
                "review new recovery",
            )
        yield {
            "key": key,
            "levels": "/".join(r["level"] for r in rows),
            "examined": LEVELS.get(key, ""),
            "condition": status,
            "review": detail,
            "files": source,
            "sha256": " ".join(sha((HERE / f).read_bytes()) for f in paths),
        }


class Patient:
    def __init__(self, slot, p, gap, profile):
        self.i = slot
        self.name = "Ref"
        self.card = SimpleNamespace(stats=p["stat"])
        self.life = Casualty(p["hp"], p["hp"] - gap, False, character=True)
        self.pact_left = 0
        if profile:
            self.profile = Profile((8,) * 13, 0, 0)

    def check(self):
        require(
            0 < self.hp <= self.life.maximum
            and not self.life.dead
            and not getattr(self, "pact_left", 0),
            "bad reference seat",
        )

    def level(self, cls):
        return 0

    @property
    def awake(self):
        return self.hp > 0

    @property
    def hp(self):
        return self.life.hp


def check_pool():
    p = packet_rows("Ref", 13, None)[0]["profile"]
    require(
        (p["hitDieCount"], p["hitDieFaces"], p["stat"][2]) == (13, 8, 2),
        "ordinary inputs",
    )
    for arm in ("watch", "reserve", "relay", "profile"):
        for gap in (0, 1, 2, 3, 25, p["hp"] - 1):
            for seed in range(721, 737):
                crew = [Patient(i, p, gap, arm == "profile") for i in range(4)]
                care = (
                    Care(crew, seed, reserve_hd=arm == "watch")
                    if arm in ("watch", "reserve")
                    else Rest(crew, seed)
                )
                spent = 0
                total = 0
                for player in crew:
                    left = 0 if arm == "reserve" else 13
                    hp = player.hp
                    while hp < p["hp"] and left:
                        hp = min(
                            p["hp"],
                            hp
                            + Stream(seed).number(f"after/hit/{player.i}/{left}", 8)
                            + 2,
                        )
                        spent += 1
                        left -= 1
                    care.rest(player)
                    total += hp
                    require(
                        care.hd[player.i] == left
                        and hp == player.hp
                        and care.count["spentDice"] == spent,
                        "unpaid rest",
                    )
                require(
                    care.count["restoredHP"] == total - 4 * (p["hp"] - gap),
                    "healing ledger",
                )
                yield {
                    "arm": arm,
                    "gap": gap,
                    "seed": seed,
                    "spent": spent,
                    "gained": care.count["restoredHP"],
                }
