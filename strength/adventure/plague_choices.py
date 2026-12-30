"""Explicit initial level-16 branch, then knowledge-driven real rest choices.

This is a mechanism fixture, not a calibrated population distribution or a
reconstruction of old missing invocation choices. No hidden Bunny fact is used.
"""
from copy import deepcopy

PICKS=tuple(f'{c}:16:0:0:0:0' for c in ('Wizard','Cleric','Warlock','Rogue'))
CANTRIPS={PICKS[0]:['Ray of Frost|XPHB','Mage Hand|XPHB','Minor Illusion|XPHB','Mending|XPHB','Prestidigitation|XPHB'],
 PICKS[1]:['Sacred Flame|XPHB','Guidance|XPHB','Light|XPHB','Spare the Dying|XPHB','Mending|XPHB'],
 PICKS[2]:['Eldritch Blast|XPHB','Mage Hand|XPHB','Minor Illusion|XPHB','Prestidigitation|XPHB']}
GAINS={1:[{'invocation':'Pact of the Tome|XPHB'}],
 2:[{'invocation':'Agonizing Blast|XPHB','cantrip':'Eldritch Blast|XPHB'},
    {'invocation':'Repelling Blast|XPHB','cantrip':'Eldritch Blast|XPHB'}],
 5:[{'invocation':"Devil's Sight|XPHB"},{'invocation':'Eldritch Mind|XPHB'}],
 7:[{'invocation':'Mask of Many Faces|XPHB'}],9:[{'invocation':'Gift of the Protectors|XPHB'}],
 12:[{'invocation':'Visions of Distant Realms|XPHB'}],15:[{'invocation':'Witch Sight|XPHB'}]}
CANTRIP_GAINS={1:['Eldritch Blast|XPHB','Mage Hand|XPHB'],4:['Minor Illusion|XPHB'],10:['Prestidigitation|XPHB']}

def invocation_journal():
    return {'levels':[{'level':i,'gained':deepcopy(GAINS.get(i,[])),'replaced':[]} for i in range(1,17)],
            'cantripHistory':[{'level':i,'gained':CANTRIP_GAINS.get(i,[])[:],'replaced':[]} for i in range(1,17)]}

PREPARATION={
 'Wizard':['Mage Armor','Shield','Magic Missile','Misty Step','Web','Fireball','Hypnotic Pattern','Invisibility','Feather Fall',
 'Counterspell','Dimension Door','Dispel Magic','Wall of Force','Arcane Eye','Forcecage','Greater Invisibility','Wall of Stone',
 'Teleport','Etherealness','Mind Blank','Maze'],
 'Cleric':['Aid','Bless','Command','Cure Wounds','Death Ward','Dispel Magic','Greater Restoration','Heal','Healing Word',
 'Holy Aura','Revivify','Shield of Faith','Silence','Spirit Guardians','Lesser Restoration','Purify Food and Drink',
 'Create Food and Water','Raise Dead']}
TOME={'cantrips':['Guidance|XPHB','Light|XPHB','Fire Bolt|XPHB'],
      'rituals':['Detect Magic|XPHB','Find Familiar|XPHB']}
