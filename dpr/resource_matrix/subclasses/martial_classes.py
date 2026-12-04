"""Official martial subclass dispatch keyed by the verified publication identity."""
from importlib import import_module

MODULES = {
    "Barbarian": "barbarian", "Fighter": "fighter", "Monk": "monk",
    "Ranger": "ranger", "Rogue": "rogue",
}


def family(spec):
    return import_module(".martial_" + MODULES[spec.cls], __package__)


def audit(spec):
    return family(spec).AUDIT[spec.short]


def routes(spec, level, lane, base):
    module = family(spec)
    if spec.short not in module.AUDIT:
        raise ValueError(f"缺少子职来源核算 {spec.cls}/{spec.short}/{spec.source}")
    if level < 3:
        return list(base)
    return module.routes(spec, level, lane, base)
