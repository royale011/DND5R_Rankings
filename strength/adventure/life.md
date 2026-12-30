# PartyBattle 的生命结算

`life_edition.build(work, picks, **options)` 在独立目录生成新版，不会替换 `party_battle_edition.build` 或改写历史发行。在仓库根运行 `python -m strength.adventure.life_edition --work /tmp/life` 可生成四人 19 级包，或用 `--pick` 指定原父包支持的选择。返回目录名是清单的 SHA-256。仍从包内 `adventure/party_battle.mjs` 调用 `openPartyBattle`；人物、成员 IO、Day、Session 和骰流仍用同一份，不另记一套资源。`rankEligible=false`。

**同一次伤害只结算一次。** `Actor.hit(amount,dice,alreadyResisted=false,{critical=false}={})` 保留第三参数原义。已死或没有正伤害则跳过；活人先走现有屏障减免。真 HP 已为零且仍受到正伤害时，先扣临时生命值，解除稳定并记一次死亡豁免失败（重击记两次）。三次失败或本次伤害达到真 HP 上限即死。即使临时生命值完全吸收，仍算受到伤害。正 HP 起步沿用原有专注与溢出规则，不额外记败。重击须由攻击结算提供，不能凭伤害大小推定。没有后置监听，也不会把金额相同的两次伤害合成一次。

原生 `healAmount` 和本人 `deathSave` 使用同一组字段。三次成功取得稳定即清空两项计数；稳定时不掷死亡豁免。`routes.dexHalf` 在掷豁免、重掷及闪避以前检查当下的 0 HP 昏迷，直接返回失败伤害，效果仍先掷自己的伤害骰。单纯失能不等于昏迷；本版也没有接管正 HP 时的击昏或睡眠。原文坐标和对象 SHA-256 见 [`life_rules.json`](life_rules.json)：包括 XPHB 的生命值降至 0 点、临时生命值和昏迷。

## 场景接入与保留的缺口

| 入口 | 本次核对 |
| --- | --- |
| 1D `raid_edition` | 已在默认构建采用共同生命结算，保持原样。 |
| 2B `machines_edition` | 默认直接使用 `life_edition`，不修改其战斗代码。巡逻接敌沿用原生结算；钥匙、机关、撤离和休息逻辑不变。书中章节是 `5etools-src/data/adventure/adventure-kftgv.json#/adventureData/0/data/5`，对象 SHA-256 为 `5f3459e09f28d9dbe00c680ddcbe499d7f2ae4584efbc363f3fe5564a90cb968`。 |
| 3E `ritual_edition` | 默认使用 `life_edition`，只在自己的副本上接入原有仪式回合、敌方伤害后的飞行专注和坠落。敌方对队员的伤害仍走原生战斗。`ritual-binding.json` 记录战斗文件接入前后两个指纹；继承的生命规则记录仍描述父包。`ritual.port` 未改，其他使用它的场景不会随 3E 改用生命父包。 |
| 1A `ambush_edition` | 暂不迁移：`ambush_turns.mjs` 的 `harm` 自行处理 0 HP 受伤，也管 1 HP 击昏和松手掉落。不能加一遍共用伤害结算或跳过这些后果。该入口借用 `fungi.CHOICES` 和 `fungi.qualify`，不是借用菌洞成品。 |
| 1B `fungi_edition` | 暂不迁移：`fungi_turns.mjs` 的 `pcInjury` 和 `save` 已自行处理 0 HP 伤害和敏捷自动失败，和喷吐、死爆、热体及掉落相连。不能只换父包后就称这些事件已由共用入口结算。 |
| 1E `mountain_edition` | 暂不迁移：`mountain_turns.mjs` 的 `injury` 自行记 0 HP 受伤，并负责终止闪避、俯卧、掉落和取消稳定恢复。 |
| `combined_edition`（项目自设联合路线） | 未发现另一套 0 HP 结算，但现行回归要求实际运行的 `native` 包确为原 `party-battle-v2`；运行时与测试共用该目录的 Actor 和 Session。保留此版本约定；后续须明确改用新版并同步更新测试的版本断言，不伪报旧版本或另开一套对象。 |

2A `giants`、3A `steading`、4A `icecrown` 及其本地生命结算未改。2A 的临时替换测试仍仅作对照，不是已发行的接入。

## 验证

运行 `python -B -m unittest discover -s tests -p test_adventure_life_consumers.py -v`，在两个新的工作目录经 2B、3E 的默认命令构建，复核产物清单与三代父目录的文件指纹。对场景已经登记的游荡者施加**项目裁判定向测试输入**，并非原书怪物的默认攻击：实掷 2B 的 3 点、3E 的 5 点伤害；0 HP 时不掷敏捷豁免、不应用闪避，临时生命值扣除且失稳，一次普通伤害记一败，另一次同额重击恰再记两败。站立时仍实掷敏捷豁免。直接查看人物、成员 IO 与 Session 个人观察，三处同值且对象未换。

原场景回归继续核对 2B 的接敌、重试、钥匙和三批撤离；3E 的仪式回合、命令术付款、飞行中断和实际护送。另有 `test_adventure_life.py` 核实原生敌人自然 20 的重击标志和本人回合死亡豁免；1D 的例子同样是定向输入，不是 Sanctuary 默认范围攻击。路线界限见[冒险日执行记录](../../docs/work-notes/2026-12-09-adventure-policy-completeness.md)。不改任务权重、DPR 或正式成绩。
