"""Validate a counterfactual as one joint intervention and preserve the distinction between scoring and play."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass,field
from pathlib import Path

from .policy import Policy


@dataclass(frozen=True)
class Change:
    op: str
    id: str
    parameters: dict = field(default_factory=dict)
    definition: dict = field(default_factory=dict)

    def as_dict(self):
        out={'op':self.op,'id':self.id}
        if self.parameters:out['parameters']=self.parameters
        if self.definition:out['definition']=self.definition
        return out


@dataclass(frozen=True)
class Scenario:
    policy: Policy
    resources: tuple[Change,...]
    scenes: tuple[Change,...]

    @classmethod
    def from_dict(cls, obj):
        if not isinstance(obj,dict) or set(obj)-{'policy','resources','scenes'}:
            raise ValueError('A scenario contains policy, resources and scenes')

        def parse(items,allowed):
            if not isinstance(items,list):raise ValueError('Changes must be an ordered array')
            changes=[];seen=set()
            for item in items:
                if not isinstance(item,dict) or set(item)-{'op','id','parameters','definition'}:
                    raise ValueError(('unknown intervention fields',item))
                action,ident=item.get('op'),item.get('id')
                if action not in allowed or not isinstance(ident,str) or not ident.strip():
                    raise ValueError(('invalid intervention',action,ident))
                if ident in seen:raise ValueError(('combine changes to the same object in one entry',ident))
                seen.add(ident)
                parameters=item.get('parameters',{});definition=item.get('definition',{})
                if not isinstance(parameters,dict) or not isinstance(definition,dict):raise ValueError(('invalid intervention parameters',ident))
                if action=='add' and not definition:raise ValueError(('a new resource or scene needs a definition',ident))
                if action in ('modify','mix','order') and not parameters:raise ValueError(('no changed value or order',ident))
                if action=='ban' and (parameters or definition):raise ValueError(('ban takes only an object id',ident))
                changes.append(Change(action,ident,parameters,definition))
            return tuple(changes)

        return cls(Policy.from_dict(obj.get('policy',{})),parse(obj.get('resources',[]),{'ban','modify','add'}),
                   parse(obj.get('scenes',[]),{'mix','order','modify','add'}))

    @classmethod
    def read(cls,path:Path | None):
        return cls.from_dict(json.loads(path.read_text('utf8'))) if path else cls.from_dict({})

    def intervention(self):
        return {'resources':[r.as_dict() for r in self.resources],'scenes':[s.as_dict() for s in self.scenes]}

    def key(self,edition):
        # Numeric caches are shared by all policies applied to the same interventions.
        data=json.dumps([edition,self.intervention()],sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))
        return hashlib.sha256(data.encode()).hexdigest()
