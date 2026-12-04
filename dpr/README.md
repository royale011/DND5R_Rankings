# DPR 伤害核算

本目录保存 D&D 5R 的目标模型、行动规则、数值求解器及分档标准。当前榜单使用[正式伤害重建入口](../strength/damage/README.md)。读数先看未舍入的目标生命占比，字母档位只是它在对应阶段和量尺上的显示。

## 读最终数值

- [当前数值版本](../data/strength/current.json)指定已签收的正式版本。[分数表目录](../data/strength/score-tables/)按该版本组织四阶职业、子职和六项DPR。印本是否在当前范围内，由正式资源清单和同书权限决定。
- [六项DPR量尺](resource_matrix/rank_bands.py)定义近距与远程的持续、爆发和范围伤害分项。持续看指定的连续攻击窗口，爆发按一个实际回合，范围看同一组目标的总有效削血。过杀、部署和对相同主动作的替代攻击均应单独处理。
- 当前模型分别保留日常本人、本人追加、队友、装备与部署的机会。额外回合、反应、同一本体的附赠动作、法术位和专注都有各自的时间预算。某套极限配置出现于候选清单，不等于它自动取得常规分支的权重。
- [算法文件与来源说明](../strength/damage/README.md)列出逐级读取、重算和现行书目。已由 5R 正式出版承继的旧版及 UA 不再各占一个评分名额。[本轮清理的旧评与现行版](../docs/work-notes/2026-12-04-正式版取代的旧评.md)逐项区分版本；原始规则与历史模拟仍可用于考证。

## 复现一栏

在仓库根目录运行以下命令。`work/resources` 是用[正式资源层](../strength/resources/README.md)准备好的同版来源目录。没有历史投骰、局域网服务、特定GPU或旧Markdown清单时，本机CPU也可独立完成。

```sh
python -m strength.damage.rebuild run --shared work/resources --output work/fighter --identity Fighter --levels 1 --lanes close_burst
python -m strength.damage.rebuild verify --output work/fighter --edition <运行收据中的edition>
```

要重算所有已准入职业和对照，移除身份、等级及栏位筛选。具名构筑使用独立的 `named` 命令，按原稿职业进度及实际选择建卡。只调整构筑权重时，可直接复用合格的原配置。修改目标AC、初始状态或施法规则时，再检查相应人物、实际等级、完整候选与共同动作成本。[空目录与原档对照](../docs/work-notes/damage-source-rebuild/README.md)给出实测范围和结果。

## 使用底层规则

- [基准与目标](resource_matrix/model.py)根据 XMM 对应挑战等级样本生成二十级乘六栏的生命、AC、豁免与目标数。具名首领另用该怪物资料。通用百分比过线后仍需有实战任务、条件、支付与反制证据，才能标示EX。
- [行动选择](resource_matrix/engine.py)在固定角色和资源窗口中选择可执行的整套行动。[物理采样](resource_matrix/simulate.mjs)在同一随机流中处理命中、豁免、伤害、生物存续与归属。不可把共享同一命中或同一法术位的备选路线各算一遍再相加。
- [底层计算模块](core/)可单独用于规则实验。只做某一项战斗实验时，应明确它的目标、攻击距离、准备时间、参与者和遇敌条件。简化的单项实验不会直接代替正式的六栏结果。

旧的校准快照、逐配置压缩表和单次运行记录，若仍保留在本机，可按 `docs/work-notes/dpr-class-matrix/` 和 `docs/work-notes/published-coverage/` 的历史工作记录追溯。当前读取和冷建均不要求先取得旧版大文件。
