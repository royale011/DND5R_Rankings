# 4D 工坊：反制、两室行动与撤出

这是原[工坊片段](workshop.md)的另一个可运行版本。它从已抵达两室的条件开场，保留四人的原人物、施法付款、库存和同一只钟。原工坊、原队伍、20 张题卡、权重和评级均未改。构建程序只对新副本接入裁判入口；仍导入原工坊封存的 Session 及本人回合绑定，不另外跑一场战斗再合并结果。

## 原书与本次取法

- **原书**：第 23 层 11b 的暗门通向 11c 石台，13 室有三柱及附身铁魔像。解除一柱的特殊 DC19、停用一分钟、逐灵及原槽归体照用 WDMM b3a、b3c、b40–b43。归体即时发生，普通铁魔像仍攻击，法师用 **MM 2014** 大法师数据（未预施法 AC12、法术 DC17、命中 +9、法术抗性与法术伤害抗性）；壳用旧铁魔像数据（附身法术 DC20、命中 +12）。不借用新版怪物的法表、每日次数或反应。普通铁魔像不继承施法；反应与原槽随同一个施法者归体，不因换身体刷新。
- **兼容用法**：旧怪物原来准备的同名法术，执行时查 **XPHB 2024** 对象。法术反制用 `spells-xphb.json#/spell/79`，不是原工坊单独采用的 2014 印本。见到有成分、60 尺内的敌人开始施法才通知；用实际骰和受反制者原人物的体质豁免对当前身体的法术 DC。裁判可拒用，或选择真有余量的三环以上槽。豁免失败浪费原动作、不扣原施法槽、没有原法术效果；豁免成功原施法继续，原 IO 实扣所报价的槽。敌槽及反应只扣一次，高环没有自动反制。两个身体不共占两个施法窗口。壳依旧版语言栏不能说话，但有手可作反制的姿势；本体携手可及的普通材料包是本项目入场条件，不当作原书战利品。
- **项目题面与地形**：五轮是项目窗口，入场第 0 秒起排先攻，每轮 6 秒，`entryAt + 30` 是不可抵达的截止同刻。默认顺序为法师、Trobriand、独立普通铁魔像、牧师、魔契师、游荡者；普通铁魔像还未分离时不多行动一次。两个直线试验通道各设两段 20 尺，从本人当前所在的房间经通道到安全线；第一拐角后隔绝这次交锋的视线。两房不能互看。壳初距 30 尺（可条件调整），能用原速度靠近；本体距 5 尺。房间站位、视线阻挡、门闩、先攻、初伤及先前施法均为已写明的条件，不是地图实测、免费进场或墙后全知。

`workshop.json` 沿用父版的 WDMM、MM 和 PC 对象。`exit.json` 记录子版新增对象的完整路径、JSON 指针、文档与对象 SHA-256；源提交为 `59e39dfbedd660ddaa044eed05972fe52c1b1f0c`。见 [构建器](workshop_exit_edition.py) 与 [来源核对](workshop_exit_rules.py)。

## 运行方式

```text
python -B -m unittest discover -s tests -p 'test_adventure_workshop*.py' -v
python -B -m strength.adventure.workshop_exit_edition --work /tmp/workshop-exit
node --v8-pool-size=1 tests/adventure_workshop_exit.mjs <上一步输出的目录>
```

从生成目录的 `workshop_exit.mjs` 导入 `openWorkshopExit`，传原工坊的入场确认、四人房间及可选装备。`initiative` 可改项目先攻，`first` 可设同轮的剩余起点。`enter()` 后按 `result().next` 推进：

```js
const s = openWorkshopExit({
  entry: 'outer-and-secret-door-reached', interrupts: 'no-pending-hostile-reaction', seed: 2,
  positions: { wizard: '13', cleric: '11c', warlock: '13', rogue: '13' },
});
s.enter();
s.begin('wizard');
const action = s.player.view('wizard').attempts.find(a => a.adapterId === 'dispel-pillar' && a.rank === 3);
const id = s.commit(s.quotes('wizard', action)[0]);
if (s.result().next.kind === 'reaction') s.gm.declineCounterspell(id); // 或按通知选择 resolveCounterspell(id, rank)
s.end();
s.gm.advance(); // 此处是 Trobriand 的窗口；也可传入 next.choices 中的实际出招
```

本人窗口继续用 `begin`、`view`、`quotes`、`commit`、`end`。移动会用掉各自同回合的尺数；Dash 与 Disengage 各用一个主动作。有敌能看见且离开其触及范围时，若未脱离且敌有反应，先结算借机攻击；因此倒地不能抵达。到安全线要有该人的真实移动记录，传至另一房、开门、停止柱子或已退三人都不替代第四人的到达。`pc-skipped` 及敌窗口用 `gm.advance()`；有待决反制时不能跳过或推进。`audit()` 是裁判记录，不能作为角色事前情报。

`withdrawal` 分别报告实到名单、截止、结束时刻和工坊失去施法壳的时刻；`mageThreat` 当场读真正所在身体、存活及失能的到期状态，分别报自由行动或已阻止。走出安全线、不再处于视线内，乃至法师反应已用掉，都不等于阻止法师自由行动。临时失能只证明结算时仍受控。测试有两敌真实行动后的四人撤出及醒者实际被击倒，也有三人到达、最后一人卡在通道、零速恢复、截止同刻失能失效等反例。

## 尚未覆盖

- 敌方已接入旧铁魔像的移动、两次剑击、毒息及充能，醒者的火焰箭、枯萎术、火球术、连锁闪电、律令死亡、律令震慑的 **超过 150 HP 零速**一支。后者的震慑分支未接，不能用失能或零速硬代。没有敌方最优策略；默认行动只是可复跑的一组常规选择。`uncoveredSpells` 逐名列出未接法术；没有把力场牢笼、活化物件、隐形或持续专注当成无效果的可选招。
- 未接 PC 的反反制、护盾术、伤害反应（如直觉闪避）、所有进攻与救治选项、解除柱子的职业返槽。区域效果只核同一试验站位，场景没有可点燃的裸露杂物；不求全地图遮蔽、路线、起火蔓延或追入另一房。零 HP 用原人物死亡豁免，不接搬运、掉落物取回、外围守卫、休息及完整冒险日。
- 此处保留 `complete=false`、`rankEligible=false`、`formalScore=null`。读数不是新成绩，也不更改 4D 的 85%／15%。
