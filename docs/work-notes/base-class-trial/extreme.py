"""独立检查超过常规开卡数量的物品组合及施法／失效条件。"""
import argparse
from common import *
from gear import ITEMS,item,attunement,legal,counts,occupied


def tests():
    rows=[]
    def add(name,cls,lv,kit,ok,reason,measure):
        actual=legal(cls,lv,kit)
        assert actual==ok,(name,actual)
        rows.append([name,CLASSES[cls],lv," / ".join(ITEMS[k] for k in kit),"/".join(map(str,counts(kit))),
                     occupied(kit),attunement(cls,lv),actual,reason,measure])
    add("三同调叠甲豁免","Wizard",20,("staff","cloak","ring"),True,"法杖需手持，角色须有法师／术士／魔契师资格",
        "AC16面对+7一击，命中60%→40%；普通DC15、原+2豁免40%→60%")
    add("在原三同调上加头盔","Wizard",20,("staff","cloak","ring","helm"),False,"四项同调超过3","卸下防护戒指则+3而非+4，取得已知法阵远行")
    add("用非同调传送披风绕过槽位","Wizard",20,("staff","cloak","ring","cape"),False,"两件披风占同一穿戴位置","换衣后短距运一邻伴；原披风的AC/豁免加值随之消失")
    add("额外同调不能取消职业要求","Artificer",20,("staff","cloak","ring","helm"),False,"EFA六位仍不能使用限定三个奥术职业的威力法杖","只在另有合法职业资格时重算")
    set4=("cube","ring","helm","bangle")
    add("四件通用同调","Fighter",20,set4,False,"第四件超限","须在墙、豁免、集团远行与专注保险中让出一项")
    add("同四件通用同调","Artificer",10,set4,True,"额外定向资源才可能取得四件珍稀；另付同调","可以在三个不同岗位保留力墙、远行与失败后保专注，反应次数仍只有一次")
    add("六同调实证","Artificer",18,("cube","ring","helm","bangle","cloak","wings"),True,"全部为不冲突的穿戴／持用，装备先已实得","六份资格；同一回合不能同时用魔法动作开墙、起飞、传送")
    add("带八环CME的武器","Fighter",20,("cme","ring","helm"),True,"武器只绑定一次指定的八环咒法，手持启动、自己维持专注","伤害走已发布的逐击实测；若改为控墙或储法戒指，不累计被换掉的槽位与专注")
    add("魔咒武器与斩首剑","Fighter",20,("cme","vorpal","ring"),True,"须实得两件传说，先持插件用动作施法，再用斩首剑近战；本人维持CME","占两项武器同调与一个专注。第三位可给防护戒指，遇到免斩首目标按该武器替代伤害核对")
    add("储法戒指独立持有者","Fighter",12,("store","cloak","ring"),True,"事先由有位者存入两次二环蛛网，剩一环空间，佩戴者花动作并专注","两个不同遭遇可各开一次，无法让同一佩戴者同时专注两张网")
    add("最后一次复生","Rogue",20,("rod","ring","helm"),True,"权杖5充能全花，需保持施法窗口","一次复生后通常须五次黎明回满，末充能另有1/20消失")
    add("祈愿戒指的有限次数","Barbarian",20,("wishes",),True,"三次用尽后不再提供许愿，狂暴中不能施法","可借一次复制合格的八环以下法术；不能复制九环回望术")
    add("第四件同调但炉石豁免计数","Wizard",17,("staff","ring","cloak","hearth"),True,"一块炉石仍须同调，明确不占三位；先在旅店等合格地点绑定","本人花一分钟及魔法动作返回，不能借此同时运送所有盟友")
    add("地精起搏器","Artificer",10,("cables",),True,"非普通奇物方案，须有工具，死亡不超过一分钟且非寿终，使用后至下次黎明","智力+5、熟练+4，奥秘与工具双熟练时DC15成功93.75%；可用灵光一闪时100%，救回1HP")
    add("启封奥秘的窒息风箱","Artificer",14,("bellows",),True,"珍稀奇物，6充，30尺锥每发3充，固定体质DC15，回合末重豁免","两次群体失能起步；体豁+6普通目标一次失败40%，三名各自豁免平均失能1.2人")
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true")
    publish("extreme-items.csv","案例 职业 等级 实际物品 稀有度数量 同调占用 同调上限 组合合法 前提 实际结果".split(),tests(),p.parse_args().check)
