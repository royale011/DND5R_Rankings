# 核实冒险日里真正能做的事

[实跑结果与局限](../../docs/work-notes/2026-12-26-road-resolution.md) · [已核实的前两批装备](field-kits.md) · [山路验收](rescue-episode.md)

## 从人物卡到具体动作

1. [核对 33 席](arsenal_cards.py)。按原来的属性、专业训练、AC、武器、专长及其份额核对在用人物卡。原配只有“熟练武器”的，按能使用的实物重建命中和伤害。血族用短剑和轻弩，秘术师和灵能使的配备都是匕首和短弓。Tamer 的持盾条件使用匕首和可投掷的备用匕首，短弓对照另扣盾牌提供的 2 点 AC。两边都重新核算价钱、重量、容器和组队补给。特殊职业的伙伴和全部专有能力仍须另验。
2. [按实际装备出手](arsenal_patrol.py)。轻弩在同一攻击动作中最多射出一支弩矢。这些配法没有忽略装填的专长。按[攻击动作中的取用](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#AttackAction)处理日常换手，远程出手前收起近战武器。施法者保留空手。此处没有默认角色随时能拔刀借机攻击。没拿着近战武器时放弃这一次反应，数量见 `noBlade`。这是本次保守走法，不禁止其他合法的手部安排。
3. [军阀下令](command_presence.py)。仅替换同一攻击动作里已经用过轻弩的第二次远程攻击。选择此时能看到军阀、有攻击机会的原队同伴，优先常规武器伤害较高者，未读取敌人 AC、剩余生命或未来骰面。沿用队友根据眼前情况选择的动作。轮到真正采取攻击动作时追加一击。位置、目标、弹药和结果重新检查。军阀的下一轮在接令者之前时，未用的机会到期。没测试只凭声音授令、指挥民兵或用两次攻击都授令。
4. [复算](arsenal_report.py)。用同一份开局、队员、手牌、资源与地形，交叉核实武器、付款和首次脱险。两种旅装的共同部分不额外加权。已选盾牌的军阀分支没有轻弩，指挥对照复用该分支的原结果。按付费后实际产生的攻击记录，不能以发出指令代替。个人战术、协作和后续急救还须另看全程。
5. [调查相同记录](resolution_check.py)。第一批选常规配置，第二批按带足备用装备，第三批按未换短弓的具体实物。分别对应 `base`、`packed` 和 `issued`。不混入额外抽到的罕见配法、另开的主动能力或压力条件。比较两个批次合计、同一开场的人数、获救者身份、其余留存现场记录。最后一项比较山路两端的时点、健康状态、敌人人数、撤离与部分资源记录，不涵盖每一次攻击或所有人已花费的全部法术位。
6. [按具体能力复查](tracked_abilities.py)。兽心道途在每次狂暴开始时采用同一种选项。狼检查的是目标离野蛮人五尺以内，友方攻击者可以在远处。已有优势不会再加一个骰，也不允诺一定命中。熊排除本来已有的物理抗性与例外类型。古贤之誓只检查本次守御灵光，按现有十尺范围、相应类型和失能状态。四象武者在遇到安全覆盖两敌的远程机会时最多施放一次元能爆发，支付两点功力，共用 3d10 伤害，对方分别作敏捷豁免，计入魔法抗性。没有把这三种职业在其他场景下能做的事预先加到本题。
7. [继续到税站](tracked_day.py)。保留同一场的消耗和结果。这次只在山路启用新增能力，到站后沿用既有战术。按[相同入场状态](tracked_repeats.py)复查税站交付。未发生干预时校验整条记录与关闭能力的版本相同。实际干预的路径只重掷原来有对应独立事件地址的后段输入，沿用已核实的次数和原开局份额。[整体验收](tracked_report.py)另核对双方的前段、付款、伤亡和真实交付。没有拿单次新增的交付代替可重复的优势。

## 重放

先按[十三级装备说明](field-kits.md)准备 `$roles`。仅复核已签收的观测时，不需要机器上的运行缓存。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_adventure_arsenal test_adventure_tracked_abilities
```

从仓库根目录运行。原始分片放在同步目录以外。每个物理核心最多一个计算进程，进程总数不超过 16。

```bash
set -eu
w=$(mktemp -d /tmp/5r-tools-XXXXXXXX)
export TMPDIR="$w" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
python -B -m strength.adventure.arsenal_patrol "$roles" "$w/equipment" "$n"
python -B -m strength.adventure.command_presence "$roles" "$w/order" "$n"
python -B -m strength.adventure.arsenal_report "$roles" "$w/equipment" "$w/order" "$w/priced"
python -B -m strength.adventure.resolution_check "$w/priced" "$w/compare"
python -B -m strength.adventure.tracked_abilities "$roles" "$w/start" "$n"
python -B -m strength.adventure.tracked_day "$roles" "$w/start" "$w/station" "$n"
python -B -m strength.adventure.tracked_repeats "$roles" "$w/station" "$w/again" "$n"
python -B -m strength.adventure.tracked_report "$w/start" "$w/station" "$w/again" "$w/result"
```
