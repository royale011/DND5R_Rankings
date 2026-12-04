# 六项 DPR 的建模与证据

向量化评测按[数值向量与成文](strength-vectors.md)读取当前 DPR 已签分片，并由原始未舍入值产生展示档；下列早期试评及专题资料按各自版本用作证据。

## 方法与已测资源

新评审和主动重校的六项伤害使用 `dpr-v2.3`。两种距离各算单体持续、单体爆发和 AoE，按所属 Tier 查档。后续任一阶段能达到沿用的 S+ 就沿用共尺。T4 远程范围按 49%／46.7%／38.19%／29.17% 区分 S+／S／S−／A+。普通档在现有测算的稀疏边界与实战锚点之间校准。子职复用底盘和已核的条件，只测实际差量。写评测时可引用分册中对应的原文、时点、对照、伤害归属与实测，再说明本次队伍中的作用。[百分比档线与 EX](dpr-scale.md) · [逐职业实测论据](../../../../docs/work-notes/dpr-class-matrix/official/review-evidence/README.md) · [官方阶段评级与原值](../../../../data/strength/score-tables/README.md)

固定规则、打法、资源、目标与行动窗口的伤害测算是数值依据。六项分档读全资源的「查档用未舍入%」。综合强度的伤害模块分别读「N可归因%」和「own可归因%」，按日常资源与本人追加资源的机会加权。具名条件 EX 另看该局面和实测成功率。通用贴身生存、维持阵地、抗解除及备法灵活度在综合场景中决定路线能兑现多少。只改档线时沿用原始数值，原资源矩阵的重新查档命令为 `python -m dpr.resource_matrix --regrade`。

每个伤害分项核查本人自给和队友提供的优势、豁免劣势、自动失败及相应免疫。记录谁支付动作、法术位或专注，哪只目标从哪次攻击或哪一轮起生效。多人同场只归因本人实际增量，单体豁免法术和 AoE 采用同一逐目标标准。[支援与目标状态](dpr-scale.md#队友支援与目标状态)

有权重的评审先定义每个参数代表的场景、对象和成本。项目按规则、队伍目标和机会成本确定参照权重。社区讨论优先用来发现打法、反制和战役差异，涉及出现率或采用率时谨慎参考可比资料。公开注明取值、理由和证据性质。参数确定后，使用保存的测算值、权重与公式直接复算。相同输入应得相同结果。[权重的校准与复算](ranking-scale.md#权重的校准与复算)

正式六项 DPR 使用 `python -m dpr.resource_matrix` 的资源与动作模型。先按发布清单的规则和投骰指纹找同版本实值，再查角色的具体条件。扩展本职沿用相同的靶标与支出判据。用官方本职的原数加子职差量时，作差的本职卡也要支付同样的备法、专长及装备成本。首次定线的矩阵保留当时的上下界，`dpr.cli` 与 `loot` 保留早期单路线的压力测试。[官方发布清单](../../../../docs/work-notes/damage-source-rebuild/README.md) · [逐级六项与归因](../../../../strength/damage/README.md) · [扩展本职的资源与精度](../../../../docs/work-notes/published-coverage/extension-damage-method.md) · [固定队友与差量核对](measurement-parity.md)

## 底盘与差量

- 新建或实质重评职业底盘时，在 `## DPR计算摘要` 中列六项的 Tier 数值、档位和适用条件。已测行引用同版本、同来源的基线。构筑注明实际升级路线、逐轮动作、资源与配装，使用相关分项的同一标准。
- 子职先逐条核对能力。确认伤害、命中、射程、覆盖、动作、资源或归因有实际差量时，在 `## DPR计算差异` 只列受影响的等级和分项，包含挤占旧动作带来的变化。其他格子引用底盘。经核查可归因贡献为零填 F，材料不足填待测。

## 分项、距离、窗口与逐轮资源账本

- Categories: `近距爆发DPR（15尺内）`, `近距持续DPR（15尺内）`, `近距范围DPR（15尺内）`, `远程爆发DPR`, `远程持续DPR`, `远程范围DPR`, `防御和生存`, `治疗和临时生命`, `团队增益`, `反制施法者`, `减益`, `战场分隔`, `召唤 / 伙伴`, `技能使用`, `制造`.
- Damage-category migration rule: older review files may still contain `近战伤害者`, `远程伤害者`, or `法术伤害者`. Do not mass-rewrite them unless the user asks for a class/subclass/build recalibration. For new reviews and future rewrites, use the six DPR categories above. If updating an old file for another reason, migrate its damage categories only when you can honestly re-evaluate the actual damage routines under the new standard.
- `近距` in the six DPR categories means the meaningful damage routine requires the character, target, or damaging aura to be within 15 feet. This threshold is chosen to include `咒唤微元素群 Conjure Minor Elementals` while still preserving the real risk difference from 30-foot skirmish effects. Record finer distance in the reason text when relevant: `接触/5尺`, `10尺`, `15尺`, `30尺`, `60尺+`, or `120尺+`. `魂灵环绕 Spirit Shroud` is a 10-foot near-contact routine and should be marked as riskier than a 15-foot routine; ordinary 30-foot effects are not `近距` DPR unless their main damage engine also needs the 15-foot band.
- `爆发DPR` must state which burst window is being scored:
  - `冷启动爆发`: no pre-existing setup; the character begins the turn without the key damage rider / mark / concentration spell / stored spell already active.
  - `预启动爆发`: legal precombat or long-duration setup is already active, such as a 10-minute spell or a stored spell paid before the fight.
  - `设置折算爆发`: the burst uses one or more prior turns of setup; state those action, bonus-action, reaction, concentration, and spell-slot costs before crediting the damage.
- `爆发DPR` must also state resource recovery and repeatability: `长休爆发`, `短休爆发`, `每战/低消耗爆发`, or `可连续回合维持`. Do not collapse a 9th-level spell slot, `动作如潮`, pact slots, Bardic Inspiration, spell points, Channel Divinity, and at-will weapon attacks into the same "burst" bucket without naming their recharge, daily frequency, and opportunity cost.
- Every modeled DPR routine, including every existing calculator example, must carry a complete execution ledger before it can create rank pressure: legal action sequence by round; actions, bonus actions, and reactions consumed; precombat preparation and prior setup rounds; concentration and duration; all slots, charges, dice, ammunition, once-per-turn riders, and other resources spent; recovery cadence and executable uses per rest or encounter; target access, range, hit/save assumptions, and likely failure points. Setup rounds may still deal partial damage, so record the actual damage of each round rather than dividing a later peak by a guessed setup count. Record reaction, target-turn, and delayed damage at the time it can occur, and state whether the scoring window includes it. Revalidate old routines whenever the model gains a field that can change their result.
- Do not compare `冷启动爆发`, `预启动爆发`, `设置折算爆发`, and steady-state DPR as if they share the same tempo. A sustained window must include setup turns and a stated resource budget; a separate post-setup steady-state number may be shown, but it cannot by itself justify the rank. If preparation plausibly occurs outside initiative, show both the favorable pre-start case and the cold-start or setup-amortized case instead of silently choosing one.
- 按目标逐只截断过杀，用未舍入的有效削血占比查普通档。全命中天花板与原始输出比单列。EX 按实名目标及成功率另验，实际权重只计能同时兑现或值得牺牲替代动作的贡献。
