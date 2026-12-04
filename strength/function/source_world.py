"""Translate the printed monsters/spells and the project's twenty authored days into a world."""
from copy import deepcopy
from functools import cache
import gzip,json,sys
from .core import PUB,packed

@cache
def definition(cohort):
    # Initialise paths to the original public rule modules, including the 13 official class tables.
    from strength.resources.sources import projects
    projects()
    import prepare
    if cohort==0:return prepare.inputs.world_definition()
    if cohort==1:return prepare.expanded_world(deepcopy(definition(0)))
    if cohort==2:return definition(1)
    if cohort==3:
        from valda_selective import SELECT,FULL
        w=deepcopy(definition(1));w['publishedTables'][SELECT]=deepcopy(w['publishedTables'][FULL]);return w
    if cohort==4:
        from warlord_pack import BOOK,assets
        w=deepcopy(definition(1))
        for n,rule in assets('spell').items():
            row={'level':rule['level'],'conc':any(v.get('concentration',False) for v in rule.get('duration',[])),
                 'ritual':bool(rule.get('meta',{}).get('ritual')),'time':rule['time'][0],'source':BOOK,'material':rule.get('components',{}).get('m')}
            prev=w['spells'].get(n,{**row,'officialBase':False})
            w['spells'][n]={**prev,'permissionBooks':{**prev.get('permissionBooks',{}),BOOK:row}}
        return w
    raise ValueError(('unknown funded publication world',cohort))

def compressed(cohort):
    return gzip.compress(packed(definition(cohort)).encode(),compresslevel=3,mtime=0)
