"""两段已具名的工作共用一张十级战士卡，枚举 d20、战术思维和动作如潮。"""
from fractions import Fraction
from functools import cache


def checked_action(dc, bonus, winds, success, failure):
    """看到检定结果后可挽回；失败不扣回气，选择时还不知道 d10。"""
    passed = success(winds)
    failed = failure(winds)
    saved = success(winds - 1) if winds else failed
    value = Fraction(0)
    for die in range(1, 21):
        gap = dc - (bonus + die)
        if gap <= 0:
            value += passed
        elif gap <= 10 and winds:
            rescue = Fraction(11 - gap, 10)
            value += max(failed, rescue * saved + (1 - rescue) * failed)
        else:
            value += failed
    return value / 20


def day_share(surge_enabled, short_rest, starting_winds=4):
    if not 0 <= starting_winds <= 4:
        raise ValueError("十级战士的回气上限为四次")
    fire_weight = Fraction(65, 100)
    gems_weight = 1 - fire_weight

    @cache
    def vault(attempts, winds):
        if not attempts:
            return Fraction(0)
        return checked_action(20, 7, winds, lambda _: gems_weight,
                              lambda stock: vault(attempts - 1, stock))

    @cache
    def fire(actions, tasks, surge, winds):
        if not actions or not tasks:
            refreshed = min(4, winds + int(short_rest))
            late_surge = surge_enabled if short_rest else surge
            keep = vault(1 + int(late_surge), refreshed)
            if tasks and surge:
                return max(keep, fire(1, tasks, False, winds))
            return keep
        choices = []
        for dc in tasks:
            remaining = tuple(t for t in tasks if t != dc)

            def success(stock):
                return fire_weight / 3 + fire(actions - 1, remaining, surge, stock)

            def failure(stock):
                return fire(actions - 1, tasks, surge, stock)

            choices.append(checked_action(dc, 8, winds, success, failure) if dc else success(winds))
        return max(choices)

    return fire(3, (0, 12, 15), surge_enabled, starting_winds)
