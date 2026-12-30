# 4E 的守杖、追踪与交接

[结果与分项](../../docs/work-notes/2026-12-26-sanctum.md) · [目标和旧条件](review-scope.md) · [历史追踪重放](continuity.md)

分队后只让实际行动的人继续。另见[留人照料和有条件装备](../../docs/work-notes/2026-12-26-sanctum-split.md)。

## 怎样核实

- [判定](sanctuary_branch.py)先按等级取题。失窃后续、圣所内取得完整结果、卡斯空手离去后有依据地追到甲壳脊，只能完成同一份 70%。后一条须对同一个人核实到达、证据和时间。确认敌人的去向和角色可以观察到的证据都不能少。听到战斗的方向不足以证明卡斯去了那里。30% 单查玛莱娜的交谈。旧版用 `measure(False)`。
- [保管选择](sanctum_watch.py)独立于阵容、先攻和评分。交杖离开后按原作触发。看守时敌人可以等，这种情况暂时没有战果。独自持杖或看守时只让在场的人行动。分派其他人去市场不提供精确回程钟。按[短休](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#ShortRest)核对整小时、执勤和中断。专心[同调](https://www.dndbeyond.com/sources/dnd/br-2024/equipment#Attunement)的对照要求另有人能看守，不给额外一次恢复。
- [角色卡](sanctum_roster.py)从同一份封存输入重建。法师护甲在开始守候前支付，交锋后不再扣第二次。已准备的法术里，有些由当前执行器直接提供，有些在[本场](sanctum_clash.py)单独处理。两种都要查来源、手上物品、是否在场和还能支付的环位。对持盾的牧师，若还拿着杖，可以施放只需言语的治愈真言。替补接手刺剑没有凭空增加熟练。本次借武器的分支只测圣所交锋，不把同一人的借用名额再换成夜视护目镜。
- [地图 2.1 预览](https://www.worldanvil.com/w/the-maelstrom-of-many-realms-mkrouze/a/alustrielE28099s-sigil-sanctum-landmark)只核对 S3、S2 与通路。桌旁站位、家具高度、开门条件、地台步耗是本次选取的环境。起点在敌人公开采取敌对行动时，另看需要先显形、意外遭袭、另一种遮挡。12 轮为观察上限。卡斯使用凝视、长剑、格挡反击、再生与传奇动作。用受伤信号和已见治疗调整攻击，另看敌人主动撤走。未展开召唤、啮咬、变雾、巫师援手和全部角色动作。普通攻击以现有机动、职业资源和魔法武器为限。法师保留近战制服的机会。非致命击倒后等卡斯苏醒，按能听见的 10 尺和共同语言核实证人。未能说话或未保住法杖仍要继续查。
- [抢救](sanctum_rescue.py)保留离场时的轮次、下一位行动者、生命、死亡豁免和法术位。医药 DC 10 只使伤势稳定。多人危急且牧师不能及时救治时，对照祈愿术复制群体治疗伤势。允许安全等候的一组至多等一小时，按 1d4 小时判断是否已经醒来。没有给这段等候添加短休收益。按实际起身、拾回武器、分别走动和三分钟简报条件接续。仅这段四人路线要求四人到齐。
- [追踪](sanctum_routes.py)使用[同阵容版本](continuity_edition.py)的现场程序建立子版本。四人可行动时，问话一秒，听完十二秒答话，再接触施放隐形术。逐人按环位、步数、实际隐匿结果和听见的方向继续。空手离开的对照另要求原作靴印就在此处，从崖脚能看见西侧痕迹，间隔 25 尺。角色在地面查看须花动作，不能同一动作疾走，游荡者适用可靠才能。确知去向的条件独立于角色检定。恶魔摆位、未暴露额外声响和天险出口至山脊的 600 尺连接段沿用本地路线。没有足够证据或没有该种成行手段就保留缺口。未核实威胁和携重时，不把倒地队友放在原地视作安全撤离。
- [19 级对照](sanctum_bridge.py)用五种泉序均到达且实耗可比的记录核实入口。直接跳章或未破封时，两队另取同一开局、相同防御和相同队友的独立 19 级输入，采用既有 `reseal` 交锋后余额对照，战士少两次回气，法师少一个一环位且已用奥术回想。不能借此改写前一场。表中 `recordsKept` 数实际携杖失窃后的抵达凭据，`mixed` 数其中只有一方走过该段、另一方跳过的组。两边都实际经历的按各自余额保留。这个检查没有重放后续守军战斗，也没有以独立条件完成任何一项 19 级得分。

## 怎样读表

[逐份清单](../../docs/work-notes/sanctum-20261226/evidence.json)记录代码、开局、交接包与小表校验值。每个条件用两批各 256 个开局，`wave=all` 汇总这两批。替补列按被换掉的队员命名。交接与追踪各有自己的记录。

- `contacts.csv` 为每组交手的结局、死亡与支出，`pairs.csv` 为同一开局当场解决的差别。`handoff` 允许交接，`switch` 增加转攻，`escape-quarter` 再增加低生命撤离。不要给这些裁定分配出现概率。
- `chase.csv` 中 `spoke`、`secret`、`starts` 以场为单位。`primary`、`withoutEmpty`、`walkPrimary` 和泉区后果按每场五种首喷条件计。依次是现口径、拿掉空手追踪的对照、普通行走的对照。每场当场解决也只占一场的份额。`phasesEmpty` 要查脚印凭据，`phasesUnconfirmed` 是已经走到却缺少凭据的条件。`priorDeaths`、`afterDeaths` 仅比较卡斯离开时和之后这些现场的两种救援方式，包含该场已经发生的伤亡。
- `effects.csv` 中 `early` 和 `late` 为当场解决和失窃追踪的场次，后者仅统计五种泉序都成功且能按整场汇总的情形。其余完成数与净增上下限除以 `fivePerSeed` 后再乘 70%。没有走通的替代手段不按失败结清。表内只表示这一小组证据能支持的边界，不能作为正式分数或随机抽样的置信区间。

## 从源文件复核

在仓库根目录使用 Python 3.12、Node 和项目固定版本的公开数据子模块。新建的外部目录用于可重建的执行包与中间结果。每个物理核心最多一个工作进程，上限 16。首条核对命令只读项目证据。要重放时按下面的顺序运行。

```bash
set -eu
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python -B -m strength.adventure.sanctum_report
python -B -m unittest test_sanctum test_adventure_mission_registry
d=$(mktemp -d /tmp/5r-sanctum.XXXXXXXX)
export TMPDIR="$d"
n=1
python -B -m strength.adventure.sanctum_study "$d/contacts" "$n"
python -B -m strength.adventure.sanctum_routes "$d/units" "$d/contacts" "$d/trails" "$n"
python -B -m strength.adventure.sanctum_report "$d/units" "$d/contacts" "$d/trails" "$d/review"
diff -qr "$d/review" docs/work-notes/sanctum-20261226
```
