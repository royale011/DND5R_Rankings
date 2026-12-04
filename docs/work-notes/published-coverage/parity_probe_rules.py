"""Turn a fixed source permission into a candidate only on tasks that meet its conditions."""
from functools import lru_cache
from fractions import Fraction as F
from itertools import product
from parity_utility import field_options


@lru_cache(maxsize=65536)
def rules(card):
    return field_options(card)


def check_options(card,skill_name,ability,dc,floor,action,ready,roll):
    from parity_joint_skills import single_candidates
    for rule in rules(card):
        task, name = rule["task"], rule["feature"]
        yield from single_candidates(card,rule,ability,action,ready,roll)
        if task == "addToActionCheck" and action and rule["action"] == action or (
                task == "addToFailedCheck" and name == "Swagger Streak" and ability in rule["abilities"]):
            number, die = rule.get("number", 1), rule["die"]
            additions = [sum(x) for x in product(range(1,die+1), repeat=number)]
            yield sum(roll(v) for v in additions)/len(additions), name
        elif task == "addToFailedCheck" and rule.get("flatAbility") and ability in rule["abilities"]:
            yield roll(card.stat(rule["flatAbility"])+card.rank), name
        elif task == "oneAllyOrSelfD20Die" and ready and "ability" in rule["tests"]:
            die=rule["die"]
            yield sum(roll(i) for i in range(1,die+1))/die, name
        elif task == "abilityCheckFloor":
            if rule.get("ability")==ability or (rule.get("requires")=="actualProficiencyBonusApplied" and card.trained(skill_name)):
                yield roll(threshold=max(floor,rule["face"])), name
        elif task == "halfProficiency" and not card.trained(skill_name):
            yield roll(rule["amount"]), name
        elif task == "replaceD20BeforeRoll" and card.trained(skill_name):
            yield F(int(rule["value"]+card.mod(skill_name,ability)>=dc)), name


def saving_options(card,attr,dc,reason,limited):
    from mechanics import check,adv
    mod=card.save_mod(attr)
    for rule in rules(card):
        task,name=rule["task"],rule["feature"]
        if task=="saveAdvantage" and ((reason=="fear" and rule.get("requires")=="charmedOrFrightened")
                                     or (reason=="spell" and rule.get("requires")=="saveAgainstSpell")):
            yield adv(check(dc,mod)),name
        elif task=="saveAdvantageAndFailedReroll":
            from parity_joint_skills import paid_save_reroll
            single=check(dc,mod);initial=adv(single) if attr in rule["advantage"] else single
            yield paid_save_reroll(single,initial,limited),name
        elif task=="addToFailedSave" and limited:
            die=rule["die"];yield sum(check(dc,mod+i) for i in range(1,die+1))/die,name
        elif task=="rerollFailedSave" and limited:
            yield adv(check(dc,mod)),name
        elif task=="concentration" and reason=="focus" and rule.get("damageCannotBreak"):
            yield F(1),name
        elif reason=="fear" and (task=="frightenedImmunity" or task=="conditionImmunity" and "frightened" in rule["conditions"]):
            yield F(1),name
        elif task=="oneAllyOrSelfD20Die" and limited and card.ready and "save" in rule["tests"]:
            die=rule["die"];yield sum(check(dc,mod+i) for i in range(1,die+1))/die,name
