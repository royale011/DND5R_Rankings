# 2A 的移动目标、先攻与战后回访

[实测结果与假设](../../docs/work-notes/2026-12-23-triboar.md) · [切换同场对照](../../docs/weight-preview/triboar.html) · [城镇证据](../../docs/work-notes/raid-orders-20261223/evidence.json) · [战后观察](../../docs/work-notes/triboar-recovery-20261223/evidence.json) · [菌洞复核](../../docs/work-notes/drake-order-20261223/evidence.json)

## 锁定的场景

沿用[原作挖掘时钟和本地街区](giants_riders.md)、[同场行动与付款](turns.md)和[上轮的范围法术与南撤](care-request.md)。[题卡](../../docs/work-notes/tier-adventure-days/cards.md#2a巨人来取城下的遗物)设定两个相距 120 尺的居民出发点。每处四名平民，南侧以整个占格越过 y = −240 为抵达。住宅、店铺、其他街口与火场的空间关系未复原。两名巨人、五名魔兽人、六名骑手及其六只斧嘴鸟、十二名火童均来自本章，使用原版怪物数据。Darathra、Darz、Urgala、Ghelryn 由四名玩家分别操控，各自在对应玩家之后行动。没有增加其余两名特殊 NPC 或借用已经出城的守军。

[《风暴之王的雷霆》第二章](https://www.dndbeyond.com/sources/dnd/skt)第 59–60 页写明目标和撤退时机。保留十次挖掘、一次取出、实际带走和任一火巨人降至 81 点生命时产生的撤退意图。敌方知道自己的命令。玩家只能按目击和传递的消息决策。两支队伍分别在每一套量距下使用相同的两批开局，每批 24 对。所有反事实沿用原出发记录。同一条件在两种量距、两支队伍上共有 192 条记录，不能称作 192 个独立种子。

## 交战时的决策

1. [选敌](raiders_orders.mjs)与[出手](raiders_orders.js.inc)分开。从能看见、未离开、仍在战斗的防守者里选移动目标。此处两群居民正在逃跑，Buster 没有骑手，四名本地 NPC 和冒险者公开抵抗。若以后有人武装居民、让居民参战或隐藏身份，要按敌人当时看见的行为重新判断。明确以追杀为任务的例外只做了规则测试，本章没有这种命令。
2. 魔兽人可在出发前或路线的合法落脚处，向五尺内可见且尚站得住的居民出手。已经支付动作、正在掩护撤退、与他人重叠或面前已有防守者时不这样做。移动前先确定接近的防守者，中途出手继续支付移动。砍人会失去拿同一动作疾走的机会。攻击动作、向可见敌人接近的附赠动作、借机攻击和受控坐骑的移动各自结算。骑手优先牵制弓手，火童依既有纵火指令和近战威胁行动。每人能否收到撤退手势仍按活跃状态、视线和项目的 240 尺信号范围判断。保存第一次收到信号的时点，查验所有传令记录。
3. [先攻](raiders_initiative.mjs)按[2024 规则](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#Initiative)分组。火巨人一组、魔兽人一组、兽人一组、原书火童两组、题卡撤离居民两组、Buster 单独一组。首名成员取原来的检定，后面的成员复用。保留旧骰序中未用的随机数位置，不给后面的人换骰。受控坐骑沿用骑手先攻。特殊 NPC 各跟对应玩家。逐人和同类合组分别有 34 和 6 次独立的非玩家先攻检定。常规组为 8 次。
4. [等价路线](raiders_paths.mjs)只改动看见附近有居民的魔兽人向守军接近的一段。保持起止格、步数、总移动费用、下一斜格价格。不能穿墙或切过被占的角，也不选新增离开已知守军触及的路线。计算每一步到该段首尾连线的偏离，在固定端点下用叉积平方和比较。原路线已有明确离开触及的风险时，不改变它。选择顺路攻击的对照优先找能贴近已看见居民的一条，再比较偏离。实际路上仍按当时的目标和阻碍核实能否攻击。
5. [援助术之后的移动](raiders_aid_move.py)沿用已决定的接近意图和站起后余量。使用[援助术](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions#Aid)要支付动作和法术位。没有第二个动作、额外疾走或免费脱离。允许移动时原受益者、施法位置和先前交锋必须一致。到场后发生的借机攻击、后续援护、伤亡与战果照常更新。替补队没有援助术，对应的三种情况复用已经执行的完整轨迹，验证准备、职业、法术位和原始签名。

## 各组改动

| 运行目录 | 对照名称 | 取法 |
| --- | --- | --- |
| s0 | previous、chase | 逐人先攻和持续追击。第一列复现上次结果，第二列在原队全部死亡或稳定时仍继续观察。 |
| s0 | guard、route | 逐人先攻。只留借机攻击，或允许魔兽人沿途多重攻击。 |
| s1 | chase_units、guard_units、route_units | 同样三套做法，改为分组先攻。 |
| s1 | orders、individual、merged | 魔兽人看见居民倒下就停手。分别按小队、逐人、同类合组处理。 |
| s3 | line、sweep | 以 orders 为底，等价时尽量走直，或在不改变花费和终点的前提下选择能顺路接敌的路线。 |
| s2 | south、fire、team、focus、higher | 分别试继续南撤、一次火球术、一次催眠图纹后避开失能者、催眠后指定巨人集火、对可见巨人优先使用三环魔法飞弹。每项只和相符条件比较。 |
| s4 | 战后回访 | 重放 orders 中受威胁结束后仍稳定在镇内的队员和居民。核对从开局到原观察终点一致。 |
| s5 | advance、advance_chase、advance_line | 令援助术后的接近也生效，分别承接 orders、chase_units、line。其余各组在施放援助术后原地停留。 |

新的三组移动对照与其他法术没有全部交叉。s0 到 s3 的 3,264 条记录、s5 的 288 条重跑和 288 条复用，共同组成 3,840 行，仍是同样的 48 对开局。s4 补读战后状态，不单独增权。居民和保护目标分开统计。五级队伍换的是牧师，法师、魔契师和游荡者都留在场上。施法方式的差异不能直接当成法师职业净增。

## 任务与生还

[任务表](raiders_tables.py)用八分之一分为单位，遗物 360 个单位，居民每人 45 个单位，来路 80 个单位。已经活着抵达的人保留成果。未到达且仍有机会的人，只有上界包含其分值。确已被带走和仍可能守住的遗物分开记。保守下界与可能上界由已经确认的部分和未决项构成，不能当作置信区间。左队减右队时取左下界减右上界、左上界减右下界。原卡没有守军生还奖励，另列四人的正生命、已稳定、濒死和死亡。死亡豁免、实际医疗、当场见到与最终脱险没有重复加分。

[核验](raiders_check.py)按回合顺序复原模组同伴、受控坐骑和各组的动作。逐次核实支付、实际路径、伤情和攻防。抵达和受伤在同一整数秒时按事件顺序判断。攻击者是否真的向居民移动、沿路出手、收到撤令和继续留场分开记。[汇总](raiders_report.py)从真实记录核对投射物、区域、豁免、法术位、发起位置和挖掘触及。固定五尺为主，五尺十尺交替作参照。固定五尺有可复现的内部距离矛盾且交替组完整通过，才整批切换。参照也错时隔离复核。合法路径不同、分差反向或缺少某个规则接口都不能触发回退。

[战后观察](raiders_wake.py)与[离场核验](raiders_recovery.py)使用真实最后一次稳定时的 1d4 和掷骰时点。现场仍有袭击者、处在燃烧状态、负重超限或找不到可行路线，都不据此确认离开。假定等候期间无新增危险，按原规则恢复 1 点生命，不重置其他资源。不借用在场守军的协助。依次起身，错开出发，扣除起身的半速，不额外疾走。用上下左右四个方向逐格尝试，避开所有记录中的人、遗体与帐篷。每回合结束都需有落脚点。路径只是可行的见证，不能用没找到这条路判定必死。保留起身前最近着火帐篷、行进中最近距离、当场仍能行动的防守者人数。实际火场、余火、后续倒塌与人手接应未获证明，条件读数不回填为主结果。

## 另一处同类先攻

[菌洞](drake_order.py)沿用[两种距离和各队准备](turns.md)。[《风骸岛之龙》B6](https://www.dndbeyond.com/sources/dnd/dosi)的二级队进洞时三只烟雾龙兽共用一次先攻，破开水晶后新到的两只共用一次，火蛇单独掷。新一组到场才掷，已经错过的回合不补。检查时序、呼吸、伤亡、治疗和赠礼领取。两队的牧师都可提供治疗，此处替换的是法师。128 对出发，长短两种距离、两种排烟顺序、四套法师准备或装备状态和一个普通替补，共 2,560 条。首次治疗真言可暂缓的时机另外重放，每种做法都保留完整分母。距离沿用连续值。[核验与逐项对照](drake_proof.py)把排烟口、解除堵塞和实际收下赠礼按 35、32.5、32.5 计已确认结果，未决赠礼另列。送达 Tarak 不重计。

## 复算

使用独立的 PR 工作树和同步目录外的新目录。[准备前置包](care-request.md#从实测包复算)中的 `$town` 是 2A 旧开局目录，`$prior` 在本节指上次生成 `streets` 和 `south` 的工作根目录。`$cave` 是[回合重放](turns.md#从头复算)中的 `fungi` 目录。先验明原表和摘要。正式规则来源仍用工作树当前的子模块。

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
w=$(mktemp -d /tmp/5r-raid-XXXXXXXX)
export TMPDIR="$w"
n=1
python -B -m strength.adventure.raiders_duty "$town" "$prior" "$w/s0" "$n"
python -B -m strength.adventure.raiders_groups "$town" "$prior" "$w/s1" "$n"
python -B -m strength.adventure.raiders_walk "$town" "$prior" "$w/s3" "$n"
python -B -m strength.adventure.raiders_groups "$town" "$prior" "$w/s2" "$n"
python -B -m strength.adventure.raiders_wake "$town" "$prior" "$w/s4" "$n"
python -B -m strength.adventure.raiders_aid_move "$town" "$prior" "$w/s5" "$n"
python -B -m strength.adventure.drake_order "$cave" "$w/fume" "$n"
python -B -m strength.adventure.raiders_report "$town" "$prior" "$w" "$w/town"
python -B -m strength.adventure.raiders_recovery "$town" "$prior" "$w" "$w/late"
python -B -m strength.adventure.drake_proof "$cave" "$w/fume" "$w/b6"
python -B -m strength.adventure.replay_csv docs/work-notes/raid-orders-20261223 "$w/town"
python -B -m strength.adventure.replay_csv docs/work-notes/triboar-recovery-20261223 "$w/late"
python -B -m strength.adventure.replay_csv docs/work-notes/drake-order-20261223 "$w/b6"
python -B -m unittest -v test_raiders_duty
node tests/adventure-triboar-duty.test.mjs
python -B -m strength.triboar_choices
```

可以按物理核心数提高 `n`，每核一个工作进程，上限 16。NERO-FLOW 的非同步缓存 `20261223-triboar` 下保留 `trials.tar.zst` 和 `SHA256SUMS`。在该目录校验后，解压到新的 `$w`，可以从三条报告命令开始。新运行包按顶层 `manifest.json` 核验全树与实际加载代码，原始轨迹不在公开工作树。重复恢复同一份记录只检验复算一致性。
