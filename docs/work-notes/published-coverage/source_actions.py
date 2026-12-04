"""Hand-adjudicated operations from printed class and subclass features."""
from functools import cache


@cache
def install():
    """Register once per process, after the shared catalogue has been loaded."""
    from mechanisms import register
    from source_actions_first import register_rules
    from source_actions_settings import register_rules as register_settings
    from source_actions_chassis import register_rules as register_chassis
    from source_actions_extra import register_rules as register_extra
    from source_actions_domains import register_rules as register_domains
    register_rules(register)
    register_settings(register)
    register_chassis(register)
    register_extra(register)
    register_domains(register)
