# 历史研究材料定位

这里保留早期评测笔记所用的文件名，方便复核当时的论证。维护工作区中仍存在的逐级表、固定配置、部署明细和试验包列为“旧档留存”。这些文件没有随公开 Git 仓库分发，读者可以直接查看[现行六项DPR、功能分项与综合分](../../../data/strength/score-tables/README.md)，或查阅[数值档案说明](../../../data/strength/README.md)。

“旧路径未见”仅指 2026 年 12 月 4 日核对时原文链接的位置没有对应实物。对这些名称还检查了出版覆盖工作目录、其已核的正式 ZIP 目录、当次配对输出目录、扩展伤害工作目录及各正式版本文件清单。只有另处确有同名文件时才登记其位置。即使同名，也不能在缺少原始哈希时断言字节相同。

少量可以独立阅读的证据随仓库公开，包括转火、元素部署时限、实名目标与反制规则。[公开证据清单](public-references.json)列出原始相对路径、用途和 SHA-256。下表按研究问题排列，每组给出查当前结果的入口。

表中的历史文件名以 `docs/work-notes/` 为起点。另存的同名件使用仓库根目录相对路径。

## 原位置未找到的九个文件

其中两项在别处找到了同名件。三份 `extension-damage-personal-run.json` 的现存副本 SHA-256 彼此相同。其余七项在上述核对范围中未见同名实物。

- [extension-damage-fixed-cards.csv.gz](#archive-8dff620e04f7)，未检得同名件。
- [extension-damage-levels.csv.gz](#archive-fdb213ff506c)，未检得同名件。
- [extension-damage-opportunities.csv.gz](#archive-a5ba8a24f19a)，未检得同名件。
- [extension-damage-opportunity-parts.csv](#archive-192473929d20)，未检得同名件。
- [extension-damage-personal-controls.csv.gz](#archive-9f870374f238)，另处有同名件。
- [extension-damage-personal-run.json](#archive-69a19101eb0f)，另处有同名件。
- [extension-damage-profiles.csv.gz](#archive-a665e766e466)，未检得同名件。
- [extension-damage-run.json](#archive-7a5c16d58ed8)，未检得同名件。
- [extension-damage-tiers.csv](#archive-ea74c8b525d6)，未检得同名件。

## 官方DPR固定配置与具名目标

查当前版本可读[六项原数与分项](../../../data/strength/score-tables/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-c2340ada0361"></a>`dpr-class-matrix/official/base-comparison.csv` | 新旧底盘百分比差异 | 旧档留存 |
| <a id="archive-97693c462f22"></a>`dpr-class-matrix/official/class-ceilings.csv` | 各职业内部的 312 项上界及代表打法 | 旧档留存 |
| <a id="archive-3005ab76cdcd"></a>`dpr-class-matrix/official/deployment-profiles.csv.gz` | 该职业本体及部署分账 | 旧档留存 |
| <a id="archive-b1409a439ae4"></a>`dpr-class-matrix/official/deployment-update.csv` | 逐格新旧值 | 旧档留存 |
| <a id="archive-a3281c87c909"></a>`dpr-class-matrix/official/levels.csv` | 逐级差量 | 旧档留存 |
| <a id="archive-74d29cc02da1"></a>`dpr-class-matrix/official/paladin-career-deltas.csv` | 子职机制与选择份额的贡献 | 旧档留存 |
| <a id="archive-133a5a48a3af"></a>`dpr-class-matrix/official/party-tiers.csv` | 阶段贡献与通用支援对照 | 旧档留存 |
| <a id="archive-27a31daf76cc"></a>`dpr-class-matrix/official/profiles.csv.gz` | 资源、动作与伤害 | 旧档留存 |
| <a id="archive-6261f29d13ae"></a>`dpr-class-matrix/official/ranks.md` | 同职业六项全表 | 旧档留存 |
| <a id="archive-80c26537199d"></a>`dpr-class-matrix/official/sources.csv` | 子职清单 | 旧档留存 |
| <a id="archive-937a8ee8410a"></a>`dpr-class-matrix/official/tarrasque-20-routes.csv.gz` | 逐条冷启动候选 | 旧档留存 |
| <a id="archive-defc7dd09fd4"></a>`dpr-class-matrix/official/tarrasque-20.csv` | 完整参照数据 | 旧档留存 |
| <a id="archive-072c2a5b4e55"></a>`dpr-class-matrix/official/tiers.csv` | 全阶段数值 | 旧档留存 |

## DPR早期校准与分档试读

查当前版本可读[当版DPR档线和算法](../../../dpr/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-f38caa252973"></a>`2026-11-28-dpr-recalibration-deltas.csv` | 变动逐格拆解 | 旧档留存 |
| <a id="archive-697b5151018b"></a>`2026-11-28-dpr-v21-ceiling-check.csv` | 上一版共尺的原始复测 | 旧档留存 |
| <a id="archive-03efb692e2e4"></a>`2026-11-28-paladin-path-sensitivity.csv` | 逐格圣武士武器敏感性 | 旧档留存 |
| <a id="archive-8b68cda97175"></a>`2026-11-28-spike-growth-samples.csv` | 逐路线的命中、豁免与有效 HP | 旧档留存 |
| <a id="archive-43cafe7e7d55"></a>`2026-11-28-weapon-style-samples.csv` | 同条件武器候选 | 旧档留存 |
| <a id="archive-2cd9b0f06c6b"></a>`dpr-class-matrix/action-cost.csv` | 同一批怪物上的机会成本 | 旧档留存 |
| <a id="archive-d6e440ae37b5"></a>`dpr-class-matrix/burst-windows.csv` | 含准备的两轮爆发 | 旧档留存 |
| <a id="archive-8fddd9df341d"></a>`dpr-class-matrix/high-three-rounds.csv` | 同路线三轮轨迹 | 旧档留存 |
| <a id="archive-bef10c5ab48f"></a>`dpr-class-matrix/knight-actions.csv` | 奥法骑士动作拆账 | 旧档留存 |
| <a id="archive-d9cf8e040fab"></a>`dpr-class-matrix/level-scenarios.csv` | 逐级情形明细 | 旧档留存 |
| <a id="archive-bdd800b70f35"></a>`dpr-class-matrix/levels.csv` | 逐级计算 | 旧档留存 |
| <a id="archive-37800e82777d"></a>`dpr-class-matrix/melee-peaks.csv` | 同一高难面板的单轮压力 | 旧档留存 |
| <a id="archive-985c34b66fa1"></a>`dpr-class-matrix/tier-rank-preview/bands.csv` | 全部数字边界 | 旧档留存 |
| <a id="archive-0a381d0a4b45"></a>`dpr-class-matrix/tier-rank-preview/levels.csv` | 逐级新旧档对照 | 旧档留存 |
| <a id="archive-38b814cc2f0f"></a>`dpr-class-matrix/tier-rank-preview/ranks.md` | 13 个底盘与两个构筑对照 | 旧档留存 |
| <a id="archive-d99379014a98"></a>`dpr-class-matrix/tier-rank-preview/subclasses.md` | 按职业查全部子职 | 旧档留存 |
| <a id="archive-d0643538695e"></a>`dpr-class-matrix/tier-rank-preview/tiers.csv` | 阶段新旧档对照 | 旧档留存 |
| <a id="archive-905edb8ad627"></a>`dpr-class-matrix/tiers.csv` | 阶段数值与资源贡献 | 旧档留存 |

## 基础职业试评与装备

查当前版本可读[当前职业与分项](../../../data/strength/score-tables/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-b436b6e08a4a"></a>`base-class-trial/artificer-charges.csv` | 逐级充能 | 旧档留存 |
| <a id="archive-5c240df43820"></a>`base-class-trial/artificer-elemental-damage.csv` | 逐级条件伤害 | 旧档留存 |
| <a id="archive-db1719a472f2"></a>`base-class-trial/artificer-loadouts.csv` | 奇械师各配置实际持物 | 旧档留存 |
| <a id="archive-5c48da79037b"></a>`base-class-trial/artificer-plans.csv` | 规则对象与出处 | 旧档留存 |
| <a id="archive-b1e784b2423e"></a>`base-class-trial/base-scores.csv` | 原始分数 | 旧档留存 |
| <a id="archive-8ab39116ef2a"></a>`base-class-trial/base-sensitivity.csv` | 条件实值 | 旧档留存 |
| <a id="archive-ac03b8518a37"></a>`base-class-trial/career-cards.csv` | 1,182 张逐级成长与投资记录 | 旧档留存 |
| <a id="archive-966b33884159"></a>`base-class-trial/day-decisions.csv.gz` | 晨晚的行动与余量 | 旧档留存 |
| <a id="archive-82b207e1c9f9"></a>`base-class-trial/extreme-items.csv` | 额外装备与反例 | 旧档留存 |
| <a id="archive-da7e5f8abe83"></a>`base-class-trial/gear-loadouts.csv` | 逐人逐级配发与同调占用 | 旧档留存 |
| <a id="archive-dbe766df54c6"></a>`base-class-trial/gear-search.csv` | 104 个资格和预算情形 | 旧档留存 |
| <a id="archive-e76e16f088bf"></a>`base-class-trial/gear-witnesses.csv` | 520 条最省件数的任务见证 | 旧档留存 |
| <a id="archive-56f3f274d438"></a>`base-class-trial/index.md` | 十三张职业单页与总表 | 旧档留存 |
| <a id="archive-16ccb2cbee04"></a>`base-class-trial/items-screen.csv` | 目录筛查状态 | 旧档留存 |
| <a id="archive-933ae79231d5"></a>`base-class-trial/loot.csv` | 逐稀有度累计和除以四的实值 | 旧档留存 |
| <a id="archive-9532184dfe97"></a>`base-class-trial/official-distribution.csv` | 各阶分布 | 旧档留存 |
| <a id="archive-aecfeb49adde"></a>`base-class-trial/overall-candidates.csv` | 综合候选及理由 | 旧档留存 |
| <a id="archive-0627b41e2293"></a>`base-class-trial/probes.csv.gz` | 原始任务结果 | 旧档留存 |
| <a id="archive-841230b64921"></a>`base-class-trial/protocol.md` | 完整题面 | 旧档留存 |
| <a id="archive-15dba904a593"></a>`base-class-trial/resources.md` | 资源简表及底层清单 | 旧档留存 |
| <a id="archive-4ffae19491d0"></a>`base-class-trial/seat-days.csv` | 队伍与战斗比重对照 | 旧档留存 |
| <a id="archive-a6bdcc98e48b"></a>`base-class-trial/sheets/Artificer.md` | 奇械师单页 | 旧档留存 |
| <a id="archive-8c2013b96b5e"></a>`base-class-trial/t2-bridge.csv` | 新旧四张卡 68 格的协议对照 | 旧档留存 |

## 官方子职差量与元素部署

查当前版本可读[当前职业、子职与分项](../../../data/strength/score-tables/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-c97ff0044925"></a>`official-subclass-trial/elemental-adoption-boundaries.csv` | 各档所需采用率 | 旧档留存 |
| <a id="archive-f1ccfe68bf7d"></a>`official-subclass-trial/elemental-ceiling-levels.csv` | 各等级的复核 | 旧档留存 |
| <a id="archive-601e0ab45a6d"></a>`official-subclass-trial/elemental-changes.csv` | 每个旧值、新值与差量 | 旧档留存 |
| <a id="archive-2dcf0385087d"></a>`official-subclass-trial/elemental-costs.csv` | 成本分账 | 旧档留存 |
| <a id="archive-d26421dc226b"></a>`official-subclass-trial/elemental-level-sensitivity.csv` | 逐级时钟、比例与后备 | 旧档留存 |
| <a id="archive-bfcd9784561e"></a>`official-subclass-trial/elemental-sensitivity.csv` | 全部身份与比例敏感性 | 旧档留存 |
| <a id="archive-be166e59f04e"></a>`official-subclass-trial/features.csv` | 逐能力来源指纹 | 旧档留存 |
| <a id="archive-60f8d62a49bd"></a>`official-subclass-trial/functional-distribution.csv` | 实测分布 | 旧档留存 |
| <a id="archive-f0053668db65"></a>`official-subclass-trial/index.md` | 全部子职 | 旧档留存 |
| <a id="archive-2da98eb96304"></a>`official-subclass-trial/named-cases.csv` | 具名条件 | 旧档留存 |
| <a id="archive-75d031c5bba5"></a>`official-subclass-trial/protocol.md` | 完整口径与复算入口 | 旧档留存 |
| <a id="archive-dd42b4d109ea"></a>`official-subclass-trial/reviews/armorer-efa.md` | 装甲师的增量 | 旧档留存 |
| <a id="archive-71df3b08e02b"></a>`official-subclass-trial/seat-scenarios.csv.gz` | 可重算的日程记录 | 旧档留存 |
| <a id="archive-5a5802dfc53a"></a>`official-subclass-trial/sources.csv` | 本批目录 | 旧档留存 |
| <a id="archive-ffdbe1fc9ccc"></a>`official-subclass-trial/spells.csv` | 法表来源 | 旧档留存 |
| <a id="archive-f0126e3c2a56"></a>`official-subclass-trial/tiers.csv` | 全部实值 | 旧档留存 |
| <a id="archive-5c066e77ed5e"></a>`official-subclass-trial/weighted-overall-preview.md` | 临时报告 | 旧档留存 |

## 功能、控场与分项试题

查当前版本可读[现行功能和综合计算](../../../strength/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-1ada59e91382"></a>`functional-pilot/bands.csv` | 176 个精确边界 | 旧档留存 |
| <a id="archive-09e9c35e9bb3"></a>`functional-pilot/complete-protocol.md` | 预设任务与人物卡 | 旧档留存 |
| <a id="archive-69918ae86809"></a>`functional-pilot/complete/Cleric.md` | 牧师全十七项 | 旧档留存 |
| <a id="archive-0fe1e7a8df73"></a>`functional-pilot/complete/Paladin.md` | 圣武士全十七项，独立检验 | 旧档留存 |
| <a id="archive-16613d041a08"></a>`functional-pilot/complete/Rogue.md` | 游荡者全十七项 | 旧档留存 |
| <a id="archive-9a75a3fb71ed"></a>`functional-pilot/complete/Wizard.md` | 法师全十七项 | 旧档留存 |
| <a id="archive-443295c2f695"></a>`functional-pilot/complete/condition-weights.csv` | 共同条件的权重敏感性 | 旧档留存 |
| <a id="archive-1259330b1abe"></a>`functional-pilot/complete/development-days.csv` | 开发席位的日程分解 | 旧档留存 |
| <a id="archive-bec86c320914"></a>`functional-pilot/complete/development-functional-levels.csv` | 逐级功能原值 | 旧档留存 |
| <a id="archive-adc1b0fb0eb6"></a>`functional-pilot/complete/development-raw.csv` | 开发卡原题读数 | 旧档留存 |
| <a id="archive-72d558161cdd"></a>`functional-pilot/complete/development-review.md` | 揭开独立席位前的三张判断 | 旧档留存 |
| <a id="archive-2b49e042ffb7"></a>`functional-pilot/complete/development-teams.csv` | 三张开发卡的各套权重 | 旧档留存 |
| <a id="archive-4dcf2981d187"></a>`functional-pilot/complete/holdout-days.csv` | 独立席位的日程分解 | 旧档留存 |
| <a id="archive-59a4dbaaab4c"></a>`functional-pilot/complete/holdout-raw.csv` | 独立卡原题读数 | 旧档留存 |
| <a id="archive-a384d102c9f4"></a>`functional-pilot/complete/holdout-teams.csv` | 圣武士的各套权重 | 旧档留存 |
| <a id="archive-a991844a35b7"></a>`functional-pilot/complete/paired-conditions.csv` | 逐级两个条件的真实成功率 | 旧档留存 |
| <a id="archive-ac8c7dfa9d39"></a>`functional-pilot/complete/two-encounters.csv` | 两战逐级结果 | 旧档留存 |
| <a id="archive-541b2087e361"></a>`functional-pilot/complete/weighted-aspects.csv` | 68 项唯一主分 | 旧档留存 |
| <a id="archive-8974c914005c"></a>`functional-pilot/complete/weighted-display.csv` | 全部主分及临时显示档 | 旧档留存 |
| <a id="archive-70fcf2f5ec15"></a>`functional-pilot/control-levels.csv` | 原地任务逐级动作 | 旧档留存 |
| <a id="archive-b6b53759a160"></a>`functional-pilot/control-paired-levels.csv` | 逐级八个原始结果 | 旧档留存 |
| <a id="archive-dd4e3f80316c"></a>`functional-pilot/control-paired-tiers.csv` | 控场配对结果 | 旧档留存 |
| <a id="archive-e71d70f48476"></a>`functional-pilot/control-recon-tasks.md` | 本轮任务和预算 | 旧档留存 |
| <a id="archive-33419434628c"></a>`functional-pilot/control-tiers.csv` | 原地专项与场景变化 | 旧档留存 |
| <a id="archive-cc922d82d1c1"></a>`functional-pilot/holdout.csv` | 独立对照 | 旧档留存 |
| <a id="archive-b806d133a0a9"></a>`functional-pilot/probes.csv` | 逐路线四题、未舍入分数与字母 | 旧档留存 |
| <a id="archive-e27e8cd81107"></a>`functional-pilot/recon-fixed-t2.csv` | 固定 T2 任务的全部跨阶结果 | 旧档留存 |
| <a id="archive-05c17945e6cd"></a>`functional-pilot/recon-joint.csv` | 同日共同预算 | 旧档留存 |
| <a id="archive-ec09bd962224"></a>`functional-pilot/recon-levels.csv` | 情报逐题原值 | 旧档留存 |
| <a id="archive-302c15b60ef3"></a>`functional-pilot/recon-loadouts.csv` | 240 份逐级选法清单 | 旧档留存 |
| <a id="archive-b255c9ab3323"></a>`functional-pilot/recon-stress.csv` | 抄书与资源敏感性 | 旧档留存 |
| <a id="archive-5fb71e83eac4"></a>`functional-pilot/recon-tiers.csv` | 192 个阶段结果 | 旧档留存 |
| <a id="archive-3d36991c01c8"></a>`functional-pilot/seat-bands.csv` | 分项结果及三组题重 | 旧档留存 |
| <a id="archive-1383a42c4982"></a>`functional-pilot/seat-cases.csv` | 具名附题 | 旧档留存 |
| <a id="archive-47d9f71de9f9"></a>`functional-pilot/seat-control.csv` | 速度改变后的完整控场题 | 旧档留存 |
| <a id="archive-6a52a8904435"></a>`functional-pilot/seat-days.csv` | 同日动作、掉血和分工 | 旧档留存 |
| <a id="archive-4fb2efa68552"></a>`functional-pilot/seat-levels.csv` | 逐级原始完成率 | 旧档留存 |
| <a id="archive-add58ab9ada1"></a>`functional-pilot/seat-summary.csv` | 日程原值、替补与动作 | 旧档留存 |
| <a id="archive-9bd10f6bfb76"></a>`functional-pilot/seat-tasks.md` | 任务、成长与固定备法 | 旧档留存 |
| <a id="archive-46506f69bf52"></a>`functional-pilot/tasks.md` | 四阶控制题、条件与数据 | 旧档留存 |
| <a id="archive-e231f558bef7"></a>`functional-pilot/tier-controls.csv` | 逐格结果 | 旧档留存 |

## 阶段综合分与替补对照

查当前版本可读[当前分数及分项](../../../data/strength/score-tables/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-22ef1184cac3"></a>`overall-score-trial/bands.csv` | 每个档界的支撑范围 | 旧档留存 |
| <a id="archive-9d6abd0fa880"></a>`overall-score-trial/cleric-guard-ablation.csv` | 408 条逐级撤除记录 | 旧档留存 |
| <a id="archive-54170ba07e99"></a>`overall-score-trial/components.csv.gz` | 逐项贡献 | 旧档留存 |
| <a id="archive-547afbb96e10"></a>`overall-score-trial/holdout.csv` | 各折与样本 | 旧档留存 |
| <a id="archive-e4f5be44b792"></a>`overall-score-trial/index.md` | 四阶总表 | 旧档留存 |
| <a id="archive-5a2839355610"></a>`overall-score-trial/protector-correction.csv` | 原单项的新旧分数 | 旧档留存 |
| <a id="archive-727ad3658915"></a>`overall-score-trial/protocol.md` | 评分口径与程序入口 | 旧档留存 |
| <a id="archive-c130c62c7fd0"></a>`overall-score-trial/psi-correction.csv` | 各阶配对原值 | 旧档留存 |
| <a id="archive-0683c7373b62"></a>`overall-score-trial/residual-levels.csv.gz` | 逐级高档见证 | 旧档留存 |
| <a id="archive-31d6b3ff6881"></a>`overall-score-trial/scores.csv` | 逐格原值 | 旧档留存 |
| <a id="archive-0639967c54e9"></a>`overall-score-trial/sensitivity.csv.gz` | 换权和复投 | 旧档留存 |
| <a id="archive-4b3386cacc77"></a>`overall-score-trial/sources.csv` | 本批输入与程序指纹 | 旧档留存 |
| <a id="archive-1071678a9dbc"></a>`overall-score-trial/ward-levels.csv.gz` | 守闸逐级结果 | 旧档留存 |

## 分阶冒险日与场景权重

查当前版本可读[当版场景和计算入口](../../../strength/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-e2150e893e90"></a>`tier-adventure-days/checks.md` | 数值对照 | 旧档留存 |
| <a id="archive-b158003731a0"></a>`tier-adventure-days/field-trial/design.md` | 现行总评分配 | 旧档留存 |
| <a id="archive-cc1aaa312a8c"></a>`tier-adventure-days/field-trial/index.md` | 最终四阶总表 | 旧档留存 |
| <a id="archive-3ddee5218bf0"></a>`tier-adventure-days/field-trial/tasks.md` | 原始岗位与条件 | 旧档留存 |
| <a id="archive-b6859fb1c16d"></a>`tier-adventure-days/old-day-leaveout.csv` | 1,824 条逐格复算 | 旧档留存 |
| <a id="archive-83e73916a049"></a>`tier-adventure-days/trial/index.md` | 只更换冒险日时的成绩 | 旧档留存 |

## 出版版本与资源勘误

查当前版本可读[当前书目和准入](../../../strength/resources/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-4fb69929f508"></a>`resource-refresh-20261202/field-diff.csv.gz` | 字段级变化 | 旧档留存 |
| <a id="archive-fedcc5497c23"></a>`resource-refresh-20261202/object-diff.csv.gz` | 逐对象差异 | 旧档留存 |

## 当时的运算进度

查当前版本可读[完整档案和现行发布](../../../data/strength/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-6f3aee886baa"></a>`published-coverage/remote_dice/2026-12-03-0800-progress.json` | 08:00 双机进度及估时依据 | 旧档留存 |
| <a id="archive-27dd7bddd9f3"></a>`published-coverage/remote_dice/2026-12-03-1700-fixed-work.json` | 17:00 的配置计数与估时 | 旧档留存 |
| <a id="archive-f7a9728f5d71"></a>`published-coverage/remote_dice/flow-physical16-production.json` | 实际亲和范围和逐核采样 | 旧档留存 |

## 出版资源伤害明细

查当前版本可读[现行DPR数据与复算](../../../strength/damage/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-439c5b6fddf4"></a>`published-coverage/damage-levels.csv.gz` | 原始逐级伤害 | 旧档留存 |
| <a id="archive-e517a01f208e"></a>`published-coverage/dpr-findings.md` | 正式 DPR | 旧档留存 |
| <a id="archive-4f61dfa7b090"></a>`published-coverage/dpr-levels.csv.gz` | 官方定稿数值 | 旧档留存 |
| <a id="archive-c6b906459d9a"></a>`published-coverage/dpr-runtime.md` | 六个整项的耗时与结果对照 | 旧档留存 |
| <a id="archive-800828d26da7"></a>`published-coverage/extension-damage-ambuscade-opening.csv` | 先发游侠四身份的首轮对照 | 旧档留存 |
| <a id="archive-3382152f3205"></a>`published-coverage/extension-damage-barbs-seats.csv` | 已选法术核查 | 旧档留存 |
| <a id="archive-8dff620e04f7"></a>`published-coverage/extension-damage-fixed-cards.csv.gz` | 人物与法表选择 | 旧路径未见 |
| <a id="archive-97d99128faf8"></a>`published-coverage/extension-damage-kernel-controls.csv` | 内核控制 | 旧档留存 |
| <a id="archive-fdb213ff506c"></a>`published-coverage/extension-damage-levels.csv.gz` | 逐级数值 | 旧路径未见 |
| <a id="archive-6fb0a9e53bfe"></a>`published-coverage/extension-damage-named-tests.csv` | 具名挑战 | 旧档留存 |
| <a id="archive-a5ba8a24f19a"></a>`published-coverage/extension-damage-opportunities.csv.gz` | 完整机会证据 | 旧路径未见 |
| <a id="archive-192473929d20"></a>`published-coverage/extension-damage-opportunity-parts.csv` | 投影分卷索引 | 旧路径未见 |
| <a id="archive-9f870374f238"></a>`published-coverage/extension-damage-personal-controls.csv.gz` | 逐卡控制 | 旧路径未见，另处有同名件。见 `tmp/published-coverage/parity/results/extension-damage-personal-controls.csv.gz` |
| <a id="archive-69a19101eb0f"></a>`published-coverage/extension-damage-personal-run.json` | 个人终签 | 旧路径未见，另处有同名件。见 `docs/work-notes/published-coverage/overall-score-preview/inputs/extension-damage-personal-run.json` |
| <a id="archive-a665e766e466"></a>`published-coverage/extension-damage-profiles.csv.gz` | 固定卡分项 | 旧路径未见 |
| <a id="archive-7a5c16d58ed8"></a>`published-coverage/extension-damage-run.json` | 校验及哈希 | 旧路径未见 |
| <a id="archive-ea74c8b525d6"></a>`published-coverage/extension-damage-tiers.csv` | 阶段六栏 | 旧路径未见 |
| <a id="archive-065a89b522cc"></a>`published-coverage/measured-damage.csv.gz` | 同批原始伤害 | 旧档留存 |
| <a id="archive-5c92cd0fa773"></a>`published-coverage/official-barbs-dpr-method.md` | 口径与付款 | 旧档留存 |

## 整队对照与出版资源

查当前版本可读[当前分数及分项](../../../data/strength/score-tables/README.md)。

| 原文所指的旧材料 | 记录的用途 | 维护工作区状态 |
| --- | --- | --- |
| <a id="archive-518d30ae969a"></a>`published-coverage/ambuscade-turn.md` | 先行回合 | 旧档留存 |
| <a id="archive-a0582671d16e"></a>`published-coverage/barbs-early-inheritance-witnesses.csv.gz` | 逐项实测与复用 | 旧档留存 |
| <a id="archive-5cd294070b2e"></a>`published-coverage/barbs-results.md` | 银光锐语与队伍反应 | 旧档留存 |
| <a id="archive-2b18e42b662b"></a>`published-coverage/changes.md` | 书目及成长期差值 | 旧档留存 |
| <a id="archive-a2531dfd09dc"></a>`published-coverage/components.csv.gz` | 扩展分项账 | 旧档留存 |
| <a id="archive-f7d6b92dcd79"></a>`published-coverage/field-tiers.csv.gz` | 逐岗位 | 旧档留存 |
| <a id="archive-7d426e25d701"></a>`published-coverage/index.md` | 联合评测与原值 | 旧档留存 |
| <a id="archive-d11cfe07c9fa"></a>`published-coverage/measured-days.csv.gz` | 日程原始实绩 | 旧档留存 |
| <a id="archive-282b83046279"></a>`published-coverage/measurement-fixtures.zip` | 封存人物卡 | 旧档留存 |
| <a id="archive-49f16883d72b"></a>`published-coverage/official-functional.csv` | 官方九成功能账 | 旧档留存 |
| <a id="archive-5121c9c654f4"></a>`published-coverage/official-totals.csv` | 官方伤害入账 | 旧档留存 |
| <a id="archive-755b5c3dbd7c"></a>`published-coverage/overall-score-preview/personal-score-run.json` | 输入与校验 | 旧档留存 |
| <a id="archive-ccd568ad3101"></a>`published-coverage/overall-score-preview/ranks.md` | 本轮总表 | 旧档留存 |
| <a id="archive-e4de16dc3f21"></a>`published-coverage/overall-score-preview/scores.csv` | 两队实值 | 旧档留存 |
| <a id="archive-76828f5e1a7c"></a>`published-coverage/parity-all-chassis-cards.csv` | 逐身份、逐等级验卡范围 | 旧档留存 |
| <a id="archive-d1ac49595607"></a>`published-coverage/parity-comparison-functional-terms.csv` | 九个本职逐阶、逐队的原数 | 旧档留存 |
| <a id="archive-074b42818265"></a>`published-coverage/parity-incoming-bloodstroke-changes.csv` | 逐级修正 | 旧档留存 |
| <a id="archive-1923e1b94452"></a>`published-coverage/parity-incoming-printed-attacks.csv` | 逐攻击的印刷类别 | 旧档留存 |
| <a id="archive-33aca283e939"></a>`published-coverage/parity-joint-skills.md` | 联合检定与反例 | 旧档留存 |
| <a id="archive-d2ac70857881"></a>`published-coverage/parity-peer-method.md` | 高档资格使用的对手 | 旧档留存 |
| <a id="archive-41e21fade84a"></a>`published-coverage/parity-residual-bloodstroke-witness.csv` | 触发链的观察 | 旧档留存 |
| <a id="archive-5c11e6e69f61"></a>`published-coverage/parity-residual-inputs.csv` | 受控范围和输入 | 旧档留存 |
| <a id="archive-7cdd89a64535"></a>`published-coverage/parity-residual-source-dispositions.csv` | 48 条逐项复核 | 旧档留存 |
| <a id="archive-86ce08d7a9b2"></a>`published-coverage/parity-source-features.csv.gz` | 原文与首轮见证 | 旧档留存 |
| <a id="archive-b52fe03ceea4"></a>`published-coverage/ranks.md` | 综合总表 | 旧档留存 |
| <a id="archive-6520ea91a8fb"></a>`published-coverage/release-2026-12-01-predecessor.zip` | 12 月 1 日物理原档 | 旧档留存 |
| <a id="archive-c0023bcff44c"></a>`published-coverage/repeatability.csv` | 两次确认 | 旧档留存 |
| <a id="archive-11804d66c677"></a>`published-coverage/scores.csv` | 逐身份两队分数 | 旧档留存 |
| <a id="archive-8729da4cfe61"></a>`published-coverage/specialist-action-evidence.md` | 两项出版专补 | 旧档留存 |
| <a id="archive-8ddf5a41925c"></a>`published-coverage/warlord-chassis-dice.csv` | 20 级完整资源对照 | 旧档留存 |
| <a id="archive-4a6a5bff004b"></a>`published-coverage/warlord-controls.csv` | 含距离、资源与免疫的动作控制 | 旧档留存 |
| <a id="archive-cd0c870dfdf0"></a>`published-coverage/warlord-effects.csv` | 90 个操作及原文页数 | 旧档留存 |
| <a id="archive-360c8dd9a9fa"></a>`published-coverage/warlord-fields.md` | 17 个岗位的原文触发与对照 | 旧档留存 |
| <a id="archive-038849912b76"></a>`published-coverage/warlord-levels.csv` | 180 张逐级资格快照 | 旧档留存 |
| <a id="archive-cc088fd99ee2"></a>`published-coverage/warlord-roster.csv` | 身份与来源键 | 旧档留存 |
| <a id="archive-fd741fbad990"></a>`published-coverage/warlord-sensitivity.csv` | 固定条件数据 | 旧档留存 |
