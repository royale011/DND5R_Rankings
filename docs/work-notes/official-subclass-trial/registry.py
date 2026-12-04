"""具名子职选项与共同题的人工映射。每条登记自动核对原始特性身份。"""
from collections import defaultdict
from pathlib import Path
from sourcebook import SUBS,all_features
RULES=defaultdict(list);NOTES=defaultdict(list);MODES={};EXTRA_SPELLS=defaultdict(list);EXPANDED_PICKS={};THIRDS={};SAVANTS={}
def identify(cls,short):
    ids=[k for k,s in SUBS.items() if s.cls==cls and (s.short==short or s.name==short or s.short+"@"+s.source==short)]
    if len(ids)!=1:raise ValueError((cls,short,ids))
    return ids[0]

def declare(cls,short,text,*,modes=(),spells=(),picks=(),third=(),savant=()):
    key=identify(cls,short);s=SUBS[key];features={r["name"] for _,r in s.features}
    if key in NOTES:raise ValueError(("duplicate subject",key))
    MODES[key]=tuple(modes) or ("常规",)
    EXTRA_SPELLS[key]=tuple(spells);EXPANDED_PICKS[key]=tuple(picks)
    if third:THIRDS[key]=tuple(third.split("|"))
    if savant:SAVANTS[key]=tuple(savant)
    for line in text.strip().splitlines():
        name,ops,note=line.strip().split("|",2)
        if name not in features:raise ValueError((key,name,features))
        NOTES[key].append((name,note))
        for part in filter(None,ops.split(";")):
            op,_,val=part.partition("=");val,_,choice=val.partition("@");op,_,more=op.partition(":")
            if choice and choice not in MODES[key]:raise ValueError((key,choice))
            RULES[key].append((name,op,val,choice,int(more or 0)))
    return key

# Source families may be read and tested separately during the corpus run.
import importlib
for mod in ("artificer_rules","martial_rules","divine_rules","arcane_rules","specialist_rules"):
    if Path(__file__).with_name(mod+".py").is_file():
        importlib.import_module(mod).register(declare)


def supplement(cls,short,feature,ops,note):
    key=identify(cls,short)
    if feature not in {r["name"] for _,r in all_features(key)}:raise ValueError((key,feature))
    NOTES[key].append((feature,note))
    for part in filter(None,ops.split(";")):
        op,_,val=part.partition("=");val,_,choice=val.partition("@");op,_,more=op.partition(":")
        RULES[key].append((feature,op,val,choice,int(more or 0)))

if Path(__file__).with_name("supplements.py").exists():importlib.import_module("supplements").register(supplement)
