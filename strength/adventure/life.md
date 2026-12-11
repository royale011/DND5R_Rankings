# PartyBattle 的生命结算（单独选择的 v1）

新入口是 `life_edition.build(work, picks, **options)`，不是对 `party_battle_edition.build` 的全局替换。在仓库根运行 `python -m strength.adventure.life_edition --work /tmp/life` 可生成四人 19 级包，或用 `--pick` 指定原父包支持的选择。返回值是外部工作目录下以 manifest 的 SHA-256 命名的目录；照旧从包的 `adventure/party_battle.mjs` 调用 `openPartyBattle`。原 Actor、成员 IO、Day、Session 和骰流保持同一，不复制资源账。`rankEligible=false`。

**一个事件只选一个生命结算者。** 父包通路 `Actor.hit(amount,dice,alreadyResisted=false,{critical=false}={})` 保留第三参数的原义。已死或无正伤害跳过；活人先走既有 barrier 减免。真 HP 已为零且仍受正伤害时，`injureAtZero` 消耗临时 HP、解除稳定并记 1 败（本次为暴击则 2 败），三败或此次伤害达到真 HP 上限即死。临时 HP 可完全吸收，但不取消伤害事件。正 HP 起步仍走原有专注、扣临时 HP、真 HP、溢出和落点流程，不额外记败；溢出须达到上限才即死。无暴击信息不靠伤害大小猜。helper 不调回 `hit`，无后置监听，不合并金额相等的两次独立伤害；调用者负责每个已应用事件只提交一次，不是可重试的幂等 API。

原生 `healAmount` 和本人 `deathSave` 使用相同字段；本版将普通 PC 三次成功取得稳定时的两项计数清零，不强迫稳定者掷骰。`routes.dexHalf` 在豁免骰、重掷和闪避之前读取当刻已绑定的 0 HP 昏迷，返回失败伤害；效果仍先掷自己的伤害骰。仅有 Incapacitated 不会自动失败。这里没有通用的正 HP 昏迷状态源，也没有以 STR 事件实测 DEX 的替身。

验证：`python tests/test_adventure_life.py -v`（冷构建和 Node 在同一 worker；每组独立临时目录，CPU 2、池 1）。测试包含默认敌方攻击自然 20 经 `reaction` 到真实 `Actor.hit` 的暴击标志，以及 Session 本人回合在稳定时跳过、受伤后恢复掷骰的见证。实测地址、输入输出和后续迁移清单见[冒险日执行记录](../../docs/work-notes/2026-12-09-adventure-policy-completeness.md)。2A 的局部替换只是临时对照包；3A、4A 均未迁移。未改公共组件检查、DPR、权重、旧发行或正式成绩。

1D的`raid_edition.build`已在正常默认路径采用这个生命父包，不需额外开关。原路线回归与同一场景人物的定向生命入口均已验证；后者不是Sanctuary默认范围攻击。其他消费者仍逐项迁移，2A／3A／4A的本地生命所有者保持原样。
