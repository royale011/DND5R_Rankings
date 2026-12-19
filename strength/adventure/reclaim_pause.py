"""One actual pause in the secured weapon room. No hidden long rest."""

from collections import Counter

from .chain_catalog import require
from .reclaim_scene import mask, settle
from .relay_march import Rest


def arcane(p):
    """One use with a present book. Recover a defensive first slot,
    then expensive eligible spells. No look ahead to the shutdown roll.
    """
    levels = p.level("Wizard")
    if not levels:
        return 0
    require(levels == 13 and not getattr(p, "recovery_used", False), "check wizard career")
    budget = 7
    for n in (1, 5, 4, 3, 2, 1):
        j = n - 1
        if j >= len(p.slots):
            continue
        while n <= budget and p.slots[j] < p.slots0[j]:
            p.slots[j] += 1
            p.refilled.append(n)
            budget -= n
            if budget == 6:
                break
    p.recovery_used = budget < 7
    p.check()
    return 7 - budget


def pause(game, policy, aid):
    """One shared clock. Only those presently awake can participate.
    Treating an owner, carrying remains or casting a spell cannot
    simultaneously complete an ordinary short rest.
    """
    require(policy in ("ready", "hour", "urgent", "prayer", "noBook", "expended"), "unknown pause")
    log = Counter()
    if not game.steps["mouth"] or any(p.life.dying for p in game.party):
        return log
    if not game.steps["engine"] and not game.traps_over:
        return log
    require(not getattr(game, "paused", False) and not game.picked, "late or duplicate rest")
    game.paused = True
    settle(game)
    crew = [p for p in game.party if p.awake]
    if not crew:
        return log
    # The L27 regroup point is in the cleared room. Access before
    # dealing with the rod requires every survivor in this area.
    require(all(p.hp and not p.focus for p in crew), "cannot rest")
    critical = any(p.hp * 2 <= p.life.maximum for p in crew)
    if policy == "urgent" and not critical:
        return log
    actions = aid.actions if aid else []
    for p in crew:
        p.divine = int(p.level("Cleric") == 13 and p.i not in {a[2] for a in actions if not a[5]})
        if not aid or not aid.rule.divine:
            p.divine = 0
    care = Rest(crew, "landro/" + str(game.seed))
    # A deliberate choice to pause after Glaive, not the L10 vision.
    if policy in ("ready", "prayer"):
        # Reuse the same six-round care protocol as the militia mission.
        care.treat("prayer" if policy == "prayer" else "treat")
        game.tick += care.rounds
        require(
            care.count["prayer"] + sum(a[5] == 0 for a in actions)
            <= sum(p.level("Cleric") == 13 for p in game.party),
            "intervention spent twice",
        )
    else:
        game.tick += 600
        log["rest"] = 1
        for p in crew:
            p.inspired = None
            p.spent = False
            p.reset()
            require(len(p.profile.dice) == 13, "missing personal Hit Dice")
            if policy == "expended":
                # Stress: same hour, no remaining Hit Dice. Keep class recovery.
                from dataclasses import replace

                original = p.profile
                p.profile = replace(original, dice=())
                care.rest(p)
                p.profile = original
            else:
                care.rest(p)
            if policy != "noBook":
                log["arcane"] += arcane(p)
    log["healed"] = care.count["restoredHP"]
    log["prayer"] = care.count["prayer"]
    log["dice"] = care.count["spentDice"]
    log["pact"] = care.count["pact"]
    log["resters"] = mask(p for p in crew if p.i in care.targets)
    require(
        log["dice"] <= 13 * len(crew) and (not log["rest"] or log["resters"] == mask(crew)), "absent rest"
    )
    # The same embedded projectile still slows a revived survivor. At
    # the first safe moment, spend an action to remove it; use the same
    # addressed damage as the original branch.
    for p in crew:
        if p.bolt and p.hp > 8:
            game.tick += 1
            p.bolt = False
            p.speed += 10
            log["clearedBolt"] += 1
            game.wound(p, game.rng.dice(f"bolt/remove/{p.i}", 2, 4), "extraction", "slashing")
            require(p.hp, "severe injury")
        p.spent = False
        p.check()
    return log
