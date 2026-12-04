"""Versioned DPR physics, resource decisions and personal-seat scoring.

Importing a source roster does not load the simulator, graph, or score reader.
"""
from importlib import import_module as _load
from sys import modules as _modules
from types import ModuleType as _ModuleType

_EXPORTS={
    "build":"imports", "Reader":"score", "score_terms":"score", "score_dependencies":"score",
    "plan":"planner", "replay":"replay", "verify":"verification", "physical":"query",
    "NeedsReplay":"query", "tier_summary":"tiers", "fixed_evidence":"graph", "build_evidence":"graph",
    "choice_outcomes":"printed_choices", "published_edition":"reference", "matches":"matching",
}
__all__=list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value=getattr(_load("."+_EXPORTS[name],__name__),name)
    globals()[name]=value
    return value


def __dir__():
    return sorted(set(globals())|set(_EXPORTS))


class _PublicAPI(_ModuleType):
    def __setattr__(self,name,value):
        # An explicit import of the child module can precede the first public
        # function lookup. Python installs the child on its parent after fully
        # loading it. Preserve the original public function in that one collision.
        if name=="replay" and isinstance(value,_ModuleType) and value.__name__==__name__+".replay":
            value=value.replay
        super().__setattr__(name,value)


_modules[__name__].__class__=_PublicAPI
