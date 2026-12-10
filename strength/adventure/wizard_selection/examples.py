"""Conditional, authored support examples. No population weights or score fit."""
import json
from pathlib import Path
from .validate import Rules, Selection

def u(name):
    return name+'|XPHB'

# The order is an explicit sensitivity choice informed by the cited discussions,
# not a measured frequency, a compulsory list, or a result of combat scoring.
PROFILES = {
 'control_for_martials': {
  'subclass':'Diviner', 'support':['c10','c7','budget'],
  'condition':'队伍主要由武器角色组成；另一来源未承诺提供侦察仪式或主要控制；无已知外部文本供应。',
  'levels':[
   ['Shield','Mage Armor','Sleep','Feather Fall','Comprehend Languages','Find Familiar'],
   ['Detect Magic','Unseen Servant'], ['Web','Misty Step'], ['Invisibility','Rope Trick'],
   ['Hypnotic Pattern',"Leomund's Tiny Hut"], ['Slow','Fly'], ['Polymorph','Dimension Door'],
   ['Arcane Eye','Water Breathing'], ['Wall of Force','Telekinesis'], ["Rary's Telepathic Bond",'Counterspell']],
  'savant':{3:['Augury','See Invisibility'],5:['Clairvoyance'],7:['Divination'],9:['Scrying']},
  'savant_extra3':'Detect Thoughts',
  'prepared':['Shield','Mage Armor','Web','Misty Step','Hypnotic Pattern','Slow','Fly','Polymorph','Dimension Door','Arcane Eye','Wall of Force','Telekinesis','Counterspell','See Invisibility','Feather Fall'],
 },
 'damage_with_other_control': {
  'subclass':'Evoker', 'support':['budget','c7','beginner','rule:spellcasting'],
  'condition':'已有队友承担部分控制，选择若干输出及机动；未假定每环都要新的输出术。初始六道沿XPHB推荐，护盾术延至二级取得。',
  'levels':[
   ['Detect Magic','Feather Fall','Mage Armor','Magic Missile','Sleep','Thunderwave'],
   ['Shield','Find Familiar'], ['Web','Misty Step'], ['Mirror Image','Invisibility'],
   ['Fly','Hypnotic Pattern'], ['Counterspell',"Leomund's Tiny Hut"], ['Dimension Door','Polymorph'],
   ['Greater Invisibility','Rope Trick'], ['Wall of Force',"Rary's Telepathic Bond"], ['Synaptic Static','Dispel Magic']],
  'savant':{3:['Scorching Ray','Shatter'],5:['Fireball'],7:['Wall of Fire'],9:['Cone of Cold']},
  'savant_extra3':'Chromatic Orb',
  'prepared':['Shield','Mage Armor','Magic Missile','Misty Step','Scorching Ray','Mirror Image','Fly','Hypnotic Pattern','Counterspell','Dimension Door','Polymorph','Wall of Force','Synaptic Static','Dispel Magic','Fireball'],
 },
 'defence_and_utility': {
  'subclass':'Abjurer', 'support':['c10','c7','budget','guide'],
  'condition':'较重视自身防护与通用支援；预计学派本身会在十级给出独立始终准备，但不退还之前实际付出的入书选择。',
  'levels':[
   ['Shield','Mage Armor','Magic Missile','Sleep','Detect Magic','Comprehend Languages'],
   ['Find Familiar','Feather Fall'], ['Web','Misty Step'], ['Mirror Image','See Invisibility'],
   ['Hypnotic Pattern',"Leomund's Tiny Hut"], ['Dispel Magic','Fly'], ['Dimension Door','Polymorph'],
   ['Water Breathing','Arcane Eye'], ['Wall of Force','Telekinesis'], ['Slow',"Rary's Telepathic Bond"]],
  'savant':{3:['Alarm','Protection from Evil and Good'],5:['Counterspell'],7:['Banishment'],9:['Remove Curse']},
  'savant_extra3':'Arcane Lock',
  'prepared':['Shield','Mage Armor','Web','Misty Step','Hypnotic Pattern','Mirror Image','See Invisibility','Fly','Dimension Door','Polymorph','Wall of Force','Telekinesis','Slow','Banishment','Protection from Evil and Good'],
 },
}

def build_prefix(rules, name, level=10, interpretation='initial-two', money_gp=None, savant_overrides=None):
    p=PROFILES[name]
    s=Selection(rules,policy={'allowed_books':['XPHB'],'sample_date':'2026-12-10','history_mode':'initial-reconstruction'},
                subclass=p['subclass'],savant_level3=interpretation,money_gp=money_gp)
    if type(level) is not int or not 1<=level<=10:
        raise ValueError('these support examples stop at10; the rule validator extends to17')
    for lv,candidates in enumerate(p['levels'][:level],1):
        chosen=s.recommend(lv,[u(x) for x in candidates])
        savant=[u(x) for x in (savant_overrides or p['savant']).get(lv,[])]
        if lv==3 and interpretation=='initial-two-plus-new-slot':
            savant.append(u(p['savant_extra3']))
        s.level({'id':name+':level'+str(lv),'at':(lv-1)*86400,'wizard_level':lv,
                 'ordinary':chosen,'savant':savant})
    return s

def build_profile(rules, name, interpretation='initial-two'):
    p=PROFILES[name];s=build_prefix(rules,name,interpretation=interpretation)
    s.prepare_initial({'id':name+':initial-preparation','at':s.state['now'],
                       'ordinary':[u(x) for x in p['prepared']]})
    out=s.snapshot()
    out.update(profile=name,condition=p['condition'],support_refs=p['support'],
               ordering_status='authored conditional sensitivity example, not observed frequency',
               weight=None,other_build_choices='not sampled or modified; no species/origin/feat grant is inferred')
    return out

def make_examples(root):
    r=Rules(root)
    return {'schema':'wizard-joint-support-v1','population_weights':None,'formal_score':None,
            'examples':[build_profile(r,n,v) for n in PROFILES
                        for v in ['initial-two','initial-two-plus-new-slot']]}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    Path(a.out).write_text(json.dumps(make_examples(a.root),ensure_ascii=False,indent=2)+'\n')
