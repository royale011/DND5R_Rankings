"""Origin-specific casting, summons, and Wild Magic. Percentages come from the engine."""
from ..model import attack, auto, cantrip, dice, primary, proficiency, save, spell_data
from .hybrid_common import basic, budgets, candidates, native_route, prepare, repeat, rounds, victims


AUDITS = {
    "Aberrant":"心灵法表实际提供哈达之臂／哈达之欲、异怪召唤；6级以同环术法点施指定法术，18级扭曲爆发为动作。",
    "Clockwork":"7级构装召唤、9级原生力场墙。14级序列意识占附赠，攻击d20最低10；首轮与天生术法互斥。",
    "Divine Soul":"牧师法表补充灵体卫士、天界召唤与天界光柱；神恩眷顾只救一次失手，2d4在选用后即消耗。",
    "Draconic":"元素亲和对匹配元素加一次魅力，按每套固定元素分别比较。18级可解除龙类召唤术专注，免费每日一次。",
    "Lunar":"月火圣焰可攻击两个相邻敌人；18级新月附赠对30尺内敏捷失败的群体3d10，无位替换术法点。",
    "Shadow":"按RHW正式版。6级凶兆之兽用附赠和3术法点施二环野兽召唤，可免专注；5尺内敌人对本人施法豁免劣势。",
    "Spellfire":"3／14级咒火迸发仅在实际花术法点的动作或附赠时触发，至多每轮一次，30尺内1d4／1d8。",
    "Storm":"6级风暴之心以1环以上雷电或雷鸣法术触发10尺内固定群伤；远端施法若要利用此特性，归近距。14级反击须被近战命中。",
    "Wild Magic":"混沌之潮可在先攻消耗后保证首次带位施法狂涌；14级允许二选一，18级可每日一次选择结果。定向狂涌比较闪电、最大化及额外动作。",
}


def _spells(r):
    return r.loadout in ("施法","职业戏法") and not r.access.gear and not r.portable_area


def _slotted(r):
    return _spells(r) and ("环）" in r.name or "环)" in r.name) and "·三轮" not in r.name and "＋" not in r.name


def _casting_action(r):
    return _spells(r) and not any(word in r.name for word in
                 ("Dragon's Breath","火焰刀","活化物体","灾厄","物体","变形术","毕格比","魔手","Summon","召唤"))


def _cold(e, i, precast=False):
    """Innate Sorcery takes the bonus action the new pet or stance would spend."""
    if i or precast or e.get("pet"):
        return dict(e)
    if e["kind"]=="save":
        return dict(e,dc=e["dc"]-1)
    if e["kind"]=="attack":
        return dict(e,edge=False)
    return dict(e)


ELEMENTS = {
    "火":("火焰箭","火球术","燃烧之手","火焰风暴","Scorching Ray","流星爆","Dragon's Breath","火焰刀","火墙术"),
    "酸":("Acid Splash","Tasha's Caustic Brew","强酸球","Vitriolic Sphere"),
    "冷":("寒冰锥","Ice Storm","Ice Knife"),"电":("闪电束","连锁闪电"),
    "毒":("毒云术","致病射线","Ray of Sickness")
}


def _affinity(level,base):
    result=[]
    for r in base:
        if not _spells(r) or "·三轮自行维持" in r.name or ("＋" in r.name and "＋两轮戏法" not in r.name):
            continue
        for kind,prefixes in ELEMENTS.items():
            if not r.name.startswith(prefixes):continue
            seq=[]
            for i,t in enumerate(r.turns):
                row=list(t)
                if i==0 or not r.conc and "＋两轮戏法" not in r.name:
                    for j,e in enumerate(row):
                        if e.get("pet") or e.get("weapon"):continue
                        if e["kind"]=="attack":
                            row[j]=dict(e,onceBonus=dict(flat=primary(level),key="元素亲和"))
                        else:
                            row[j]=dict(e,flat=e.get("flat",0)+primary(level))
                        break
                seq.append(row)
            if seq!=r.turns:
                result.append(prepare(r,kind+"系元素亲和",seq,"固定亲和元素，每次新施法只提高一次伤害掷骰。"))
    return result


def _shadow(level,lane,base):
    nturn=rounds(lane)
    nk=victims(lane)
    mod,pb=primary(level),proficiency(level)
    near=lane.startswith("close")
    # Cast at level two: this ability expends SP and no slot, so cannot upcast.
    pet=attack(dice(1,8),6,mod+pb,pet=True,edge=near)
    variants=[]
    for r in candidates(base,_casting_action,level=level,lane=lane,limit=12):
        for pre in (False,True):
            seq=[]
            for i,t in enumerate(r.turns):
                row=[]
                for e in t:
                    cast=_cold(e,i,pre)
                    if cast["kind"]=="save" and not cast.get("pet"):cast["saveDisadv"]=True
                    row.append(cast)
                if nk==1 and not lane.endswith("burst"):row.append(pet)
                seq.append(row)
            variants.append(prepare(r,"凶兆之兽"+("（预先召唤）" if pre else "（同轮召唤）"),
                seq,"3术法点、附赠、无环位；每场各用3点。召唤至目标附近，不占专注。选定的紧邻目标在兽5尺内；本人与兽夹击才给陆兽优势。",
                spend=level<12,warn=pre,reach=min(r.reach,90)))
    return variants


def _dragon(level,lane,base):
    # Spell at its minimum level through a free cast, or an actually available
    # higher slot. Only the one-hour ordinary concentration route may persist longer.
    if lane.endswith("burst"):return []
    near=lane.startswith("close")
    count=victims(lane)
    mod,pb=primary(level),proficiency(level)
    out=[]
    for spend,pool in budgets("Sorcerer",level,lane):
        for rank in sorted({5,pool[0]}):
            bite=attack(dice(1,6),rank+4,mod+pb,count=rank//2,pet=True)
            breath=save(dice(2,6),8+mod+pb,"dex",targets=count,pet=True)
            summon=[breath] if count>1 else [bite,breath]
            if near and count>1:continue
            for pre in (False,True):
                if not pre and near and count==1 and rounds(lane)==1:continue
                owner=[basic("Sorcerer",level,near)] if count==1 else []
                turns=([owner+summon] if pre else [summon])+[owner+summon for _ in range(rounds(lane)-1)]
                out.append(native_route("无专注龙类伙伴"+("（预警）" if pre else "（冷启）"),turns,
                     5 if near and count==1 else 60,"动作施放，灵体立即行动。五环免费限每日一次，持续两场另付一枚五环位；高环明付。",spend=spend,warn=pre))
                # Pre-summoned, freely paid 5th-rank dragon leaves the owner's
                # high slot intact and doesn't compete with a new concentration spell.
                if pre and rank==5:
                    for r in candidates(base,_casting_action,level=level,lane=lane,limit=3):
                        out.append(prepare(r,"龙类伙伴＋本人施法",[t+summon for t in r.turns],
                            "预先以最低五环形态召龙且放弃法术专注；本人的动作、环位与专注仍可使用。",
                            spend=True,warn=True,reach=min(r.reach,60)))
    return out


def _wild(level,lane,base):
    out=[]
    count=victims(lane)
    near=lane.startswith("close")
    for r in candidates(base,_casting_action,level=level,lane=lane,limit=10):
        if level>=6:
            seq=[]
            for t in r.turns:
                done=False; row=[]
                for e in t:
                    if not done and e["kind"]=="save" and not e.get("pet"):
                        row.append(dict(e,savePenaltyDie=4))
                        done=True
                    else:row.append(e)
                seq.append(row)
            if seq!=r.turns:
                out.append(prepare(r,"左右逢源",seq,"反应＋1术法点，每轮最多对一个目标的豁免减1d4；多目标的其余豁免照常。",spend=True))
        if not _slotted(r) or len(r.turns)!=1:
            continue
        near30=min(r.reach,30)
        can=basic("Sorcerer",level,near)
        if count>1:
            can=save(dice(cantrip(level),6),9+primary(level)+proficiency(level),
                     "con" if near else "dex",half=False,targets=count)
        for in_area in (True,False) if not near and r.reach>=60 else (True,):
            # d100 outcomes have 25 equally wide intervals. The d10 on 57-60
            # is a separate roll; the fireball sample is one out of ten.
            effects={14:can,15:save(dice(8,6),9+primary(level)+proficiency(level),
                                 "dex",targets=count,triggerChance=.10)}
            if in_area:
                effects.update({22:auto(dice(1,10),targets=count),23:auto(dice(4,10),targets=count)})
            from ..engine import rough
            from ..model import targets
            priority=sorted(effects,key=lambda f:rough(native_route("比较",[[effects[f]]],30,""),
                            targets()[level,lane])*effects[f].get("triggerChance",1), reverse=True)
            additions=[dict(effect,tableFace=face,tableKey="首轮狂涌",tableSides=25,
                         tableOrder=priority if level>=14 else []) for face,effect in effects.items()]
            out.append(prepare(r,"首轮狂涌投表", [r.turns[0]+additions],
                     "先攻消耗混沌之潮，首次带位施法后抽25个等权结果；14级两投择优。计额外动作、近距两种直接群伤及随机火球术；其他随机法术、DM控制盟友和未来回合效果保留为未计项。",
                     reach=near30 if in_area else min(r.reach,60)))
        if level<18:continue
        shock=auto(dice(4,10),targets=count)
        out.append(prepare(r,"定向狂涌·闪电",[r.turns[0]+[shock]],
                           "每日一次，带位施法后指定89–92，30尺内最多三个目标各受4d10。",spend=True,reach=near30))
        out.append(prepare(r,"定向狂涌·额外动作",[r.turns[0]+[can]],
                           "带位施法后选53–56，额外动作用戏法，保持每回合只消耗一个施法位。",
                           spend=True,reach=min(r.reach,60) if not near else r.reach))
        seq=[]
        for t in r.turns:
            row=[]
            for e in t:
                if e.get("pet") or not e.get("dice"):
                    row.append(e);continue
                row.append(dict(e,dice=[[n,sides,sides] for n,sides,*rest in e["dice"]]))
            seq.append(row)
        if seq!=r.turns:
            out.append(prepare(r,"定向狂涌·预定最大伤害",seq,"此前一分钟内支付一个法术位，施法后选29–32；下一伤害法术的骰取最大。",spend=True,warn=True))
    return out


def sorcerer(spec,level,lane,base):
    if level<3:return base
    name=spec.short
    near=lane.startswith("close")
    count=victims(lane)
    nturn=rounds(lane)
    pb,mod=proficiency(level),primary(level)
    dc=8+pb+mod
    out=list(base)
    if name=="Aberrant" and level>=6:
        # Psionic Sorcery spends exactly the printed spell level, not points
        # equal to an arbitrary upcast slot. Use both encounters' real SP.
        allowance=level//2
        if near:
            e=save(dice(2,6),dc+1,"str",targets=count,castSpell="Arms of Hadar")
            out.append(native_route("心灵术法·哈达之臂",repeat([e],lane),10,
                "每次一术法点施展基础一环；每场至多三点，两场均可支付。"))
        elif count==1:
            e=save(dice(3,6),dc+1,"wis",castSpell="Dissonant Whispers")
            out.append(native_route("心灵术法·不谐低语",repeat([e],lane),60,
                "以一术法点施展，不使用环位。仅计目标自身一次豁免，不代收队友借机攻击。"))
        if not near and level>=7 and allowance>=4 and not lane.endswith("burst"):
            claws=attack(dice(1,8),7,mod+pb,pet=True,count=2)
            whisper=save(dice(2,6),dc,"wis",half=False,targets=count,pet=True)
            summon=[whisper]+([claws] if count==1 else [])
            out.append(native_route("心灵术法·夺心魔异怪", [summon]+[summon+([basic("Sorcerer",level,False)] if count==1 else [])
                for _ in range(nturn-1)],90,"动作＋4术法点施展四环异怪召唤，仍须专注；同调内低语与触手均在其回合行动。",conc=True))
    if name=="Wild Magic":out.extend(_wild(level,lane,base))
    if name=="Shadow" and level>=6:out.extend(_shadow(level,lane,base))
    if name=="Draconic" and level>=6:
        out.extend(_affinity(level,base))
        if level>=18:out.extend(_dragon(level,lane,base))
    if name=="Lunar" and not near and count>1:
        out.append(native_route("月火·圣火术",[[save(dice(cantrip(level),8),dc+1,"dex",half=False,targets=2)]],60,
                  "术士戏法两个邻接目标；远程三目标的第三只完整保留生命。"))
    if name=="Lunar" and level>=18 or name=="Aberrant" and level>=18:
        if name=="Lunar":
            extra=save(dice(3,10),dc,"dex",half=False,targets=count)
            for r in candidates(base,_casting_action,level=level,lane=lane):
                seq=[[_cold(e,0) for e in r.turns[0]]+[extra],*r.turns[1:]]
                out.append(prepare(r,"新月现象",seq,"每日一次或5术法点，30尺内敏捷豁免全免；当轮附赠已用。",
                                   spend=True,reach=min(r.reach,30)))
        else:
            e=save(dice(3,10),dc,"str",targets=count)
            if not near:out.append(native_route("扭曲爆发",[[e]]+[[basic("Sorcerer",level,False)] for _ in range(nturn-1)],
                        30,"魔法动作、每日一次或5术法点，原点30尺范围。",spend=1))
    if name=="Clockwork" and level>=14 or name=="Divine Soul":
        for r in candidates(base,_casting_action,level=level,lane=lane,limit=5):
            seq=[]
            for i,t in enumerate(r.turns):
                tr=[]
                for e in t:
                    if e["kind"]=="attack" and not e.get("pet"):
                        if name=="Clockwork":tr.append(dict(_cold(e,i),rollFloor=10))
                        else:tr.append(dict(e,boostMissDie=[2,4],boostMissUses=1,boostMissPayOnMiss=True))
                    else:tr.append(_cold(e,i) if name=="Clockwork" else e)
                seq.append(tr)
            if seq!=r.turns:
                out.append(prepare(r,"序列意识" if name=="Clockwork" else "神恩眷顾",seq,
                        "序列意识用附赠启动，或短休神恩眷顾在失手后一次加2d4；相应资源实际计入。",spend=True))
    if name=="Spellfire":
        for r in candidates(base,_casting_action,level=level,lane=lane):
            if count>1 or not any(t for t in r.turns):continue
            e=auto(dice(1,8 if level>=14 else 4))
            seq=[list(t)+([e] if i<max(1,level//2) else []) for i,t in enumerate(r.turns)]
            out.append(prepare(r,"咒火迸发",seq,"动作施法时选择细微法术花1术法点，触发额外伤害；每轮一次，30尺内。",spend=level<6,reach=min(r.reach,30)))
    if name=="Storm" and near and level>=6:
        for r in base:
            if not _spells(r) or not r.name.startswith(("雷鸣波","Thunder Step","震音护盾")):continue
            seq=[]
            for i,t in enumerate(r.turns):
                fresh=(i==0 or not r.conc and "·三轮分摊法术位" in r.name)
                seq.append(list(t)+([auto([],level//2,targets=count)] if fresh else []))
            out.append(prepare(r,"风暴之心",seq,"实际开始施展1环以上雷鸣法术时，10尺内指定敌人受固定半等级伤害。",reach=min(10,r.reach)))
        from ..engine import native
        # At 10 feet ranged attack rolls suffer no adjacency penalty. A caster may
        # place a distant burst so its edge catches the two close enemies while the
        # caster remains outside it. Heart of the Storm requires this close position.
        distant=native("Sorcerer",level,lane.replace("close","ranged"))
        source=lambda r: _slotted(r) or (rounds(lane)>1 and _casting_action(r) and not r.conc and
                                  any(e.get("castSpell") for tr in r.turns for e in tr))
        for r in candidates(distant,source,level=level,lane=lane,limit=20):
            sequence=[]; any_cast=False; metamagic=False
            # Reduce the far template's three-target formation to the two actual
            # close targets; the target object will also clip dice events at two.
            for tr in r.turns:
                valid=[]
                for e in tr:
                    spell=spell_data().get(e.get("castSpell"))
                    if not spell or not spell[0]["level"]:continue
                    kinds=set(spell[0].get("damageInflict",()))
                    if kinds & {"thunder","lightning"}:valid.append(False)
                    elif kinds & {"acid","cold","fire","poison"}:valid.append(True)
                seq=[dict(e,targets=min(count,e.get("targets",1))) for e in tr if e.get("target",0)<count]
                if valid:
                    seq.append(auto([],level//2,targets=count))
                    metamagic|=all(valid)
                    any_cast=True
                sequence.append(seq)
            if not any_cast:continue
            out.append(prepare(r,"转化超魔＋风暴之心" if metamagic else "风暴之心", sequence,
                   "本人须距受风暴之心影响的两敌10尺内。原法术照常用位和动作；非雷电法术另花1术法点转化一种合适伤害类型。",
                   reach=10))
        if count==1 and nturn>1 and level>=14:
            e=auto([],level,triggerChance=.45)
            for r in candidates(base,_casting_action,level=level,lane=lane):
                out.append(prepare(r,"风暴之怒",[t+([e] if i<2 else []) for i,t in enumerate(r.turns)],
                    "按45%情形估计在前两个敌方回合各受一次近战命中，反应报复。"))
    return out
