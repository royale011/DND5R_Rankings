"""Independent 109-term function presentation and numerical gates for the named portfolios."""
from contextlib import closing
from functools import lru_cache
import gzip
import json
from pathlib import Path
import sqlite3
from .core import *
from .store import FunctionStore,ReplayRequired,connection
from .named_scenes import addr
from .gates import functional,damage_and_joint,decide
from strength.damage.store import unpack as damage_payload

NAME="function-builds.sqlite3"


def identifier(key,variant):return key+"|"+variant


class ManuscriptReader(FunctionStore):
    def __init__(self,root,key,variant):
        super().__init__(root)
        self.key=key;self.variant=variant;self.alias=identifier(key,variant)
        self.names[self.alias]={"id":-1,"name":self.alias,"class_name":"named manuscript","cap":20,"official":0,"public":0}
        db=self.root/NAME
        self.books=connection(db) if db.is_file() else None
    def close(self):
        self._raw.cache_clear();self._parent.cache_clear();FunctionStore._data.cache_clear();self._data.cache_clear()
        self.meta.close()
        if self.current:self.current.close()
        if self.books:self.books.close()
        for d in self.shards.values():d.close()
    def _cohort(self,name,lv):
        if name==self.alias:return 1
        return super()._cohort(name,lv)
    @lru_cache(maxsize=128)
    def _data(self,co,name,lv,env,mode):
        if name!=self.alias:return super()._data(co,name,lv,env,mode)
        if mode not in (0,2) or env!="standard":raise ReplayRequired({"build":name,"missing":"variant-specific ordered encounter inputs"})
        row=self.books.execute("SELECT scene,controlled FROM build WHERE identity=? AND variant=? AND level=?",(self.key,self.variant,lv)).fetchone() if self.books else None
        if row:
            data,ctl=(json.loads(gzip.decompress(v)) for v in row)
        else:
            file=addr(self.key,self.variant,lv);other=file.with_suffix(".controlled.gz")
            if not file.is_file() or not other.is_file():raise ReplayRequired({"build":self.key,"variant":self.variant,"level":lv,"missing":"actual jointly measured scenes and 44 controlled questions"})
            data=json.loads(gzip.decompress(file.read_bytes()));ctl=json.loads(gzip.decompress(other.read_bytes()))
            from .kernel import materialize
            from .named_scenes import program_for
            from strength.damage.named_cards import card
            if data["physical"]!=materialize(self,program_for(card(self.root,self.key,lv,self.variant))).name:
                raise ReplayRequired({"build":self.key,"level":lv,"missing":"the currently declared complete character has a different action program"})
        if data["errors"] or data["samples"]!=512:raise ValueError(("not a confirmed build",self.key,lv))
        sd,sf,sc=super()._data(1,REF,lv,"standard",0);ds={};fs={}
        sid="manuscript:"+data["input_sha"]
        for *coord,seats in data["absolute"]:
            result=seats["candidate"];m=result["mean"]
            if coord[0]=="day":
                ix=tuple(coord[1:]);base=sd[ix]
                ds[ix]={**base,"success":m[0],"combat":m[1],"civil":m[2],"primary_rate":m[3],"secondary_rate":m[4],"both_rate":m[5],
                         "rests":m[6],"spent":m[7],"margin":100*(m[0]-base["success"]),"policy":result["policy"],"source":sid}
            else:
                ix=tuple(coord[1:-1]);j=coord[-1]
                r=fs.setdefault(ix,{**sf[ix],"source":sid,"policy":result["policy"]});r[("a","b")[j]]=m[0]
        ct={**sc,"source":"manuscript:"+ctl["inputs"],"mode":0,"panel_ref":None,"panel_bard":None}
        for tag in ("panel","ward","alarm","civil","joint"):ct[tag]=ctl[tag]
        return ds,fs,ct


def terms(root,key,variant,level,environment,team):
    with ManuscriptReader(root,key,variant) as b:return b.score_terms(b.alias,level,environment,team)


def rates(root,key,variant,level):
    with ManuscriptReader(root,key,variant) as b:return b.controlled_rates(b.alias,level)


def calculate_gate(root,key,variant,t,environment,normal,*,build_dir=None):
    from dpr.resource_matrix.model import CN
    from strength.damage.named_engine import RESULTS
    from strength.damage.named_defender import current
    path=Path(build_dir or root)/RESULTS
    if not path.is_file():raise ReplayRequired({"build":key,"tier":t,"missing":"source-card N values for the qualifying damage lane"})
    with ManuscriptReader(root,key,variant) as b,closing(connection(path)) as harm:
        levels=[lv for lv in range(1,21) if tier(lv)==t]
        visible=dict(normal);all_levels=[];certs=[]
        for lv in levels:
            own=b.books.execute('SELECT source_card FROM build WHERE identity=? AND variant=? AND level=?',(key,variant,lv)).fetchone()
            if not own:raise ReplayRequired({'build':key,'level':lv,'missing':'functional source card for the declared advancement'})
            proofs={}
            for lane,payload,source,result in harm.execute("SELECT lane,payload,source_card,result FROM lane WHERE identity=? AND variant=? AND level=?",(key,variant,lv)):
                if own[0]!=source or not current(harm,key,variant,lv,lane,source,result):continue
                visible[b.alias,lv,CN[lane]]=damage_payload(payload)["N"]["attributed"]/100;proofs[lane]=result
            if sum(k[0]==b.alias and k[1]==lv for k in visible)!=6:raise ReplayRequired({"build":key,"variant":variant,"level":lv,"missing":"six signed personal N measurements"})
            all_levels.append(functional(b,b.alias,lv,mode=0)+damage_and_joint(b,b.alias,lv,mode=0,n_rates=visible))
            certs.append({'level':lv,'source_card':own[0],'physical_lanes':proofs})
        result=decide(all_levels)
        return {**result,"evidence":list(zip(levels,all_levels,strict=True)),"identity":key,"variant":variant,"tier":t,
                "environment":environment,"regional_share":0,"price":"the exact named printed career; compared with all thirteen ordinary classes",
                'level_physics':certs}


def gate(root,key,variant,t,environment):
    from .named_gates import stored,base_inputs
    cached=stored(root,key,variant,t,environment)
    if cached is not None:return cached
    normal,_=base_inputs(root)
    return calculate_gate(root,key,variant,t,environment,normal)
