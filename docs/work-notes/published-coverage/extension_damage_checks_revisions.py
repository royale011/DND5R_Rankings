"""Validate full source preimages before allowing a signed and unaffected historical sheet."""
import hashlib
import ast
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from extension_damage import code_stamp,HERE,WORK
from official_damage_atomic import replace

SHARED=("parity_profiles","characters","character_spells","physiology","casting_book","library","books","source_actions_chassis",
        "source_actions_first","source_actions_delta","source_actions_delta2","source_actions_delta3","body_pools","spell_growth","apothecary_formulas")
VERSIONS=("632f5c6fc9d5bb38724bbf2d3d2243ede7d95be6129a22d2811c3088fa2bf062",
          "47ced44c58e91446a0a7dc53cf2ae3bc1274276910735bfab177b17ea6eb8f86",
          "0dfe05b8b80e9cd5486d1099c16e78836ff5b17a4ab45ac9b9620bc178ba49e0",
          "5df7ead6835495c966c03bbe2b0a791acb9c3929b1d10a52c10d13be5c4db565",
          "a2fd5c690767d8bcafed5937e2a4b8a4a82a24d8d4a077b5b7b24b11144e3b51",
          "f7b4f62d5f97ae51b4e612f2bc59a95e3167bcccd2ca76532c8264357bef523a",
          "1fdcdbc24b5eb77e3c1ec6b8d62abc8e043ec43e5b3b9fc8d5586345efd25ed6",
          "6f62aa0224ca5c75ff82139ff6d59fb9ab3427153e3d634ec60df5a0e0d8bf73",
          "74fea0595001c02b8b101387153391d93fdb9a61f6a4681dcb201373c829bd2b")

def files(folder):
    paths=[p for p in sorted(folder.glob("extension_damage*.py")) if not any(x in p.stem for x in ("publish","check","audit","bench","inventory","report"))]
    paths.extend(folder/(n+".py") for n in SHARED)
    if (folder/"warlord-pack-assets.json").is_file():paths.extend((folder/"warlord_pack.py",folder/"warlord_pack_cards.py",folder/"warlord-pack-assets.json"))
    return {p.name:p.read_bytes() for p in paths}

def checks():
    stamps=(*VERSIONS,code_stamp());maps=[]
    for i,stamp in enumerate(stamps):
        data=files(HERE if i==len(stamps)-1 else WORK/("source-snap-"+stamp))
        if hashlib.sha256(b"\0".join(data.values())).hexdigest()!=stamp:raise ValueError(("冻结源文件不能复建",stamp))
        maps.append(data)
    diffs=[]
    for a,b in zip(maps,maps[1:]):
        diffs.append(sorted(n for n in a.keys()|b.keys() if a.get(n)!=b.get(n)))
    if diffs[0]!=["extension_damage_conditions.py"] or diffs[2]!=["extension_damage_tactics.py"]:
        raise ValueError(("出现未经范围证明的变更",diffs))
    if set(diffs[1])!={"extension_damage_compat.py","extension_damage_engine.py","extension_damage_kernel.py","extension_damage_late.py","extension_damage_spells.py"}:
        raise ValueError(("角色、资源或核心发生其他变更",diffs[1]))
    rule=maps[0][diffs[0][0]].decode("utf8").replace("\r\n","\n")
    inner='                        elif e["kind"]=="save" and not e.get("half"):e=dict(e,firstFailRider=bonus)\n'
    assert rule.count(inner)==1 and rule.replace(inner,"")==maps[1][diffs[0][0]].decode("utf8").replace("\r\n","\n")
    prior=maps[1]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    newer=maps[2]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    assert newer.replace("        from extension_damage_late import apply as late\n        routes=late(sheet,lane,routes)\n","")==prior
    class WithoutAmbuscade(ast.NodeTransformer):
        def visit_FunctionDef(self,node):
            if node.name=="ambush_turns":return None
            return self.generic_visit(node)
        def visit_If(self,node):
            test=ast.unparse(node.test)
            if test in ("is_amb and sus","is_amb"):return ast.Pass()
            return self.generic_visit(node)
    def remainder(m):
        return ast.dump(WithoutAmbuscade().visit(ast.parse(m["extension_damage_tactics.py"])))
    assert remainder(maps[2])==remainder(maps[3])
    if set(diffs[3])!={"extension_damage_compat.py","extension_damage_engine.py","extension_damage_kernel.py","extension_damage_finish.py","extension_damage_spells.py"}:
        raise ValueError(("末次具名差量出现其他文件",diffs[3]))
    prior=maps[3]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    newer=maps[4]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    assert newer.replace("        from extension_damage_finish import routes as finish\n        routes=finish(sheet,lane,routes)\n","")==prior
    fresh=maps[4]["extension_damage_spells.py"].decode("utf8").replace("\r\n","\n")
    assert fresh.replace('    if r.get("name")=="Infect":return None\n',"")==maps[3]["extension_damage_spells.py"].decode("utf8").replace("\r\n","\n")
    if set(diffs[4])!={"extension_damage_compat.py","extension_damage_engine.py","extension_damage_kernel.py","extension_damage_finish.py","extension_damage_diseases.py","extension_damage_spells.py"}:
        raise ValueError(("疾病和两场配方的末次出参触及其他文件",diffs[4]))
    newer=maps[5]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    assert newer.replace("        from extension_damage_diseases import additional as disease_spells\n        routes=disease_spells(sheet,lane,routes)\n","")==maps[4]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    a=maps[4]["extension_damage_finish.py"].decode("utf8");b=maps[5]["extension_damage_finish.py"].decode("utf8")
    assert a.replace('dpy=str(src.get("entriesHigherLevel","")).lower();n=rank if "1d12" in dpy else 1',"n=1+(rank-1)//2")==b
    if set(diffs[5])!={"books.py","warlord_pack.py","warlord_pack_cards.py","warlord-pack-assets.json","extension_damage_sources.py","extension_damage.py",
                        "extension_damage_compat.py","extension_damage_kernel.py","extension_damage_engine.py","extension_damage_warlord.py"}:
        raise ValueError(("军阀316版本差量触及其他输入",diffs[5]))
    class WithoutPack(ast.NodeTransformer):
        def visit_If(self,node):
            if isinstance(node.test,ast.Compare) and ast.unparse(node.test)=="src == 'KibblesWarlordPlayerPack'":return None
            return self.generic_visit(node)
    assert ast.dump(WithoutPack().visit(ast.parse(maps[6]["books.py"])))==ast.dump(ast.parse(maps[5]["books.py"]))
    newer=maps[6]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    assert newer.replace("        from extension_damage_warlord import additional as package_actions\n        routes=package_actions(sheet,lane,routes)\n","")==maps[5]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    if set(diffs[6])!={"extension_damage_compat.py","extension_damage_contracts.py","extension_damage_maneuvers.py","extension_damage_sources.py",
                       "extension_damage_kernel.py","extension_damage_engine.py"}:raise ValueError(("Risk/变种教团的出参触及其他输入",diffs[6]))
    newer=maps[7]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    assert newer.replace("        from extension_damage_maneuvers import additional as risk_actions\n        routes=risk_actions(sheet,lane,routes)\n","")==maps[6]["extension_damage_engine.py"].decode("utf8").replace("\r\n","\n")
    if diffs[7]!=["characters.py"]:raise ValueError(("敏捷显式条件以外出现改动",diffs[7]))
    old='            if key==\'dex\' or key==\'int\' and \'Sagacity\' in potions:score+=3+int(self.lv>=11)+int(self.lv>=18)'
    new="            if (key=='dex' and 'Celerity' in potions) or (key=='int' and 'Sagacity' in potions):\n                score+=3+int(self.lv>=11)+int(self.lv>=18)"
    a=maps[7]["characters.py"].decode("utf8").replace("\r\n","\n");b=maps[8]["characters.py"].decode("utf8").replace("\r\n","\n")
    assert a.count(old)==1 and a.replace(old,new)==b
    from extension_damage_sources import subjects,cohort
    from parity_profiles import profile
    mutant=next(key for key,s in subjects().items() if s.name=="Order of the Mutant")
    eligible=sum(1 for level in range(3,21) for w,s in cohort(mutant,level) if w and not s.person.ready and "Celerity" in profile(s.person)["mutagens"])
    assert eligible==sum(len(cohort(mutant,i)) for i in range(3,21))
    if diffs[8]!=["warlord_pack_cards.py"]:raise ValueError(("军阀武器核定以外仍有变更",diffs[8]))
    old_module=ast.parse(maps[8]["warlord_pack_cards.py"]);new_module=ast.parse(maps[9]["warlord_pack_cards.py"])
    def weapon_fn(tree):
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="weapons")
        tree.body.remove(fn);scope={};exec(compile(ast.Module([fn],type_ignores=[]),"<archived printed weapon check>","exec"),scope)
        return scope["weapons"]
    before,after=weapon_fn(old_module),weapon_fn(new_module)
    assert ast.dump(old_module)==ast.dump(new_module)
    from warlord_pack_cards import choices
    from warlord_pack import BOOK
    from official_damage_export import save
    from collections import defaultdict
    changed=defaultdict(list);audit=[]
    for key,s in subjects().items():
        if s.book!=BOOK or s.cls!="Warlord":continue
        for lv in range(1,21):
            altered=False
            for rel in (False,True):
                for w,card in choices(key,lv,rel):
                    one,two=before(card),after(card)
                    if one!=two:altered=True
                    for i in (0,1):
                        audit.append((key,lv,"关联" if rel else "原书",card.source_feat or "ASI",card.kit,w,
                              "近距" if i else "远程",one[i]["name"],one[i]["die"],two[i]["name"],two[i]["die"],int(one[i]!=two[i])))
            if altered:changed[key].append(lv)
    save("extension-damage-warlord-weapons.csv",("身份","等级","书架","已购专长","武器习惯","份额","距离","修订前武器","修订前骰面",
                                                "实际武器","实际骰面","实物数据改变"),audit)
    from extension_damage_kernel import program
    obj={"current":stamps[-1],"imageSHA256":list(stamps),"changedSourceFiles":diffs,
         "filesByRevision":{stamp:{name:hashlib.sha256(raw).hexdigest() for name,raw in data.items()} for stamp,data in zip(stamps,maps)},
         "scope":["Only Apothecary Caustic Formulae had an invalid save-only field.",
                  "The isolated named handlers leave the input portfolio unchanged before acquisition. The Spellcaster Sidekick uses one school at 14; Apothecary 6+ and the signed special seal states are excluded.",
                  "Ranger (Ambuscade) alone receives a common first-turn gate, normal-turn reset and pre-initiative Hide.",
                  "Only Kindred, a real learned Infect and Splicer after choosing Modular Upgrades enter the additional portfolio.",
                  "The disease review corrects Infect upcasting, actual disease timing and independently named six-circle formulae of Apothecary.",
                  "Only Warlord receives the printed package, paid 4th-level feat / ability arrays and changed presence choices.",
                  "Gunslinger checks its actual Risk on a miss and 18th-level action; Order of the Mutant checks its real three brewed formulae.",
                  "The explicit Celerity check yields precisely the prior value on every actually prepared Mutant card; other characters cannot enter that branch.",
                  "All nine DDB Warlords were evaluated card by card under both versions of the weapon function. Only the identity/levels in warlordWeaponChanged may differ."],
         "verifiedCelerityCards":eligible,
         "warlordWeaponChanged":dict(changed),
         "physics":{"earlier":"314a86d83627b80c4fd7e172ba1ad91793ae3bf56f35fb6be5fc9236c3c5927a",
                    "ambuscade":"a475107f1adb0dbd7f3208061772ee8158dbc26253d1883a46acccd08394c480","current":program()[1]}}
    with NamedTemporaryFile(dir=HERE,mode="w",encoding="utf8",delete=False) as fp:
        fp.write(json.dumps(obj,ensure_ascii=False,indent=2)+"\n");temp=Path(fp.name)
    replace(temp,HERE/"extension-damage-input-revisions.json");print(obj["current"],diffs,flush=True)
if __name__=="__main__":checks()
