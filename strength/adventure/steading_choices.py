"""Fixed generic initial mechanism branch, selected before the 3A case exists.

No actor's old unknown choices are recovered by this declaration. Existing
ordinary selections, source statistics and species are retained. The current
branch is not a calibrated population prior or a complete subclass/origin model.
"""
from copy import deepcopy
PICKS=tuple(f'{c}:11:0:0:0:0' for c in ('Wizard','Cleric','Warlock','Rogue'))
CANTRIPS={
    PICKS[0]:['Ray of Frost|XPHB','Mage Hand|XPHB','Minor Illusion|XPHB','Mending|XPHB','Prestidigitation|XPHB'],
    PICKS[1]:['Sacred Flame|XPHB','Guidance|XPHB','Light|XPHB','Spare the Dying|XPHB','Mending|XPHB'],
    PICKS[2]:['Eldritch Blast|XPHB','Mage Hand|XPHB','Minor Illusion|XPHB','Prestidigitation|XPHB'],
}
GAINS={
    1:[{'invocation':'Pact of the Tome|XPHB'}],
    2:[{'invocation':'Agonizing Blast|XPHB','cantrip':'Eldritch Blast|XPHB'},
       {'invocation':'Repelling Blast|XPHB','cantrip':'Eldritch Blast|XPHB'}],
    5:[{'invocation':"Devil's Sight|XPHB"},{'invocation':'Eldritch Mind|XPHB'}],
    7:[{'invocation':'Mask of Many Faces|XPHB'}],
    9:[{'invocation':'Gift of the Protectors|XPHB'}],
}
CANTRIP_GAINS={1:['Eldritch Blast|XPHB','Mage Hand|XPHB'],4:['Minor Illusion|XPHB'],10:['Prestidigitation|XPHB']}
TOME_CHOICES={'cantrips':['Guidance|XPHB','Resistance|XPHB','Spare the Dying|XPHB'],
              'rituals':['Detect Magic|XPHB','Find Familiar|XPHB']}
CLERIC_CHOICES={'divineOrder':'Protector','blessedStrikes':'Potent Spellcasting'}

def invocation_journal():
    return {'levels':[{'level':i,'gained':deepcopy(GAINS.get(i,[])),'replaced':[]} for i in range(1,12)],
            'cantripHistory':[{'level':i,'gained':CANTRIP_GAINS.get(i,[])[:],'replaced':[]} for i in range(1,12)]}
