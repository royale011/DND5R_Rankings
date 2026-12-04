"""Select source-only discovery for one resource generation and restore the caller's settings."""
from contextlib import contextmanager
from pathlib import Path
import os,sys
from . import sources
@contextmanager
def source_only(identity_file=None):
    env={'DND5R_SOURCE_ONLY_ROSTER':'1','DND5R_RESOURCE_ARCHIVES':'1','DND5R_DPR_SHARED':None,
         'DND5R_RESOURCE_IDENTITY_FILE':str(Path(identity_file).resolve()) if identity_file else None}
    old={k:os.environ.get(k) for k in env}
    def apply(values):
        for k,v in values.items():
            if v is None:os.environ.pop(k,None)
            else:os.environ[k]=v
        sources.projects.cache_clear()
        from .cold_cards import modules
        modules.cache_clear()
        if 'library' in sys.modules:
            import library
            library.registry.cache_clear();library.catalogue.cache_clear()
    apply(env)
    try:yield
    finally:apply(old)
