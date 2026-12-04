"""Optional, process-local shortcut for the certified Paladin scorer."""
import hashlib
import inspect
import sys
from functools import lru_cache

SOURCE_HASH = "db08f959f36550e8f877937a598ad23e793d27f241a882ccb210552a4d3dcda5"
ACTOR_KEYS = {"deployedActor", "simulacrumActor", "pet", "classCompanion", "npcCold", "ringFree"}
ORIGIN_KEYS = {
    "selfForm", "ownerForm", "simulacrumActor", "npcInitiative", "deployedActor",
    "pet", "classCompanion", "ownTurn", "ownerTurnReaction", "ownerTurnTrigger",
}
SPECIAL_NAMES = (
    "巨龙威仪药水·成年金龙", "龙类召唤术", "龙灵双召", "无专注龙类伙伴", "龙类伙伴＋本人施法", "野火精魂",
)


def all_owner(turns):
    for turn in turns:
        for event in turn:
            if not ACTOR_KEYS.isdisjoint(event):
                return False
            riders = event.get("onceBonus")
            if isinstance(riders, dict):
                if riders.get("deployedActor"):
                    return False
            elif riders and any(rider.get("deployedActor") for rider in riders):
                return False
    return True


def install(cls):
    """Call once in a single-class worker. Call the returned function before switching classes."""
    if cls != "Paladin":
        return lambda: None
    from dpr.resource_matrix import attribution, engine
    from dpr.resource_matrix.subclasses import actor_origins, measure, party_model
    original_mode, original_job = attribution.actor_mode, attribution.actor_job
    original_mark, original_rough = actor_origins.mark_origins, engine.rough
    required = (attribution.deployed_event, original_mode, original_job, actor_origins.correct_event,
                actor_origins.actor_mode, actor_origins.after_owner, original_mark, original_rough)
    actual = hashlib.sha256(b"\n".join(inspect.getsource(fn).encode() for fn in required)).hexdigest()
    if actual != SOURCE_HASH:
        raise ValueError("Paladin shortcut requires the original source fingerprint")

    def mode(turns):
        return "self" if all_owner(turns) else original_mode(turns)

    def job(spec):
        return spec if all_owner(spec["turns"]) else original_job(spec)

    def mark(owner, level, lane, routes):
        if owner != "Paladin":
            return original_mark(owner, level, lane, routes)
        out = []
        for route in routes:
            if (not any(special in route.name for special in SPECIAL_NAMES)
                    and all(ORIGIN_KEYS.isdisjoint(event) for turn in route.turns for event in turn)):
                out.append(route)
            else:
                out.extend(original_mark(owner, level, lane, [route]))
        return out

    @lru_cache(maxsize=256)
    def face(sides, minimum):
        return sum(max(value, minimum) for value in range(1, sides + 1)) / sides

    def average(pool):
        return sum(count * face(sides, rest[0] if rest else 1) for count, sides, *rest in pool)

    old_average = "    def average(pool):return sum(n*(sum(max(i,m) for i in range(1,s+1))/s) for n,s,*rest in pool for m in [rest[0] if rest else 1])"
    source = inspect.getsource(original_rough)
    if source.count(old_average) != 1:
        raise ValueError("unexpected rough() average")
    scope = {**original_rough.__globals__, "paladin_face_average": average}
    exec(compile(source.replace(old_average, "    average=paladin_face_average"), "<cached die means>", "exec"), scope)
    engine.rough = scope["rough"]
    actor_origins.mark_origins = measure.mark_origins = mark
    attribution.actor_mode = mode
    attribution.actor_job = engine.actor_job = party_model.actor_job = job

    def personal_alias(before, after):
        # Local invocation from a module or from python .../official_damage_personal.py.
        for module in (sys.modules.get("official_damage_personal"), sys.modules.get("__main__")):
            if module is not None and getattr(module, "mark_origins", None) is before:
                module.mark_origins = after

    personal_alias(original_mark, mark)

    def restore():
        engine.rough = original_rough
        actor_origins.mark_origins = measure.mark_origins = original_mark
        attribution.actor_mode = original_mode
        attribution.actor_job = engine.actor_job = party_model.actor_job = original_job
        personal_alias(mark, original_mark)

    return restore
