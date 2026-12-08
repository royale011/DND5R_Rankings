# 伤害数值的重建与局部复算

请从仓库根目录运行，使用 Python 3.12 或更高版本、Node.js 和 Git。纯 CPU 能完成全部数值，不需要局域网工作站、SSH、GPU 或已有服务。两台机器保留的完整签收档案含未选行动、准备费、部署和替代动作。它既能供查证，也能作为只读的加速来源。新计算始终写入另一个目录。

## 目录

- [从原始输入开始](#从原始输入开始)
- [复用完整行动记录](#复用完整行动记录)
- [同一窗口的通用与设定场景](#同一窗口的通用与设定场景)
- [换书或换遭遇](#换书或换遭遇)
- [验收与成本](#验收与成本)

## 从原始输入开始

1. 用[资源域](../resources/README.md)准备同版的 `public-scope.csv` 和 `resource-index.sqlite3`。修改具体资源或重建具名人物时，也需要同版 `resource-manifest.json` 及实际查询到的分片。人物纳入仅认当前名单中的 `included`。书架、来源、等级上限取资源索引。数值程序保留独立对照与已付款母职，它们不会增加榜单人数。
2. 以下命令列出算法、核定的准备与物资政策、原始规则树及可选比较输入。历史进程档、旧榜单和已忽略的 Markdown checklist 不参与入口选人。在未建立新目录的源码检出中，普通 `dpr.resource_matrix.subclasses.catalog.catalog()` 所用的印本名与来源由同版轻量名单验证。上游从零生成资源目录时可设置 `DND5R_SOURCE_ONLY_ROSTER=1`，此时连旧发布指针也不读取。

   [Git 程序文件集合](rebuild-programs.json)中 `git_files` 是独立求解工作区要保留的代码，`groups` 区分正常执行、按人物或操作迟载、共用人物/功能算法，以及数值程序。另需保留[小型数据输入](../../docs/work-notes/damage-source-rebuild/input-handoff.json)。未选的工作站调度器、网络传输包、旧试算压缩表与运行日志都不用放入新工作区。

   ```sh
   python -m strength.damage.rebuild audit --output work/dpr-audit.json --json work/dpr-audit.json
   python -m strength.damage.rebuild prepare --shared work/resources --output work/damage
   python -m strength.damage.rebuild run --shared work/resources --output work/damage --source-revision v2.41.4
   ```

3. `run` 写每一张已付配置、综合支付和实际掷骰来源。最终六栏各存十个未舍入值，包括本人日常、本人追加、两个窗口的原始削血和部署归属，以及常态、稀缺和丰富配发。主体、部署和队友的独立机会均保留。某个配置出错时保留此前已提交的结果，使用相同命令可续算。可加 `--identity Fighter --levels 1 --lanes close_burst` 建小样本。长批可用 `--part 0 --parts 4` 等按完整人物、书架和等级互斥分派，多个进程可在同一新目录签到。不同主机应分别落盘，归并时以身份、书架、实际等级、分项和固定配置作键并核对原数。
4. 用运行收据返回的 `edition` 检查完备性。`verify` 重新按原始份额合计十列，逐项验证配置、总数及指纹。中土角色止于十级，早期实验游侠止于五级。v2.41.4 的职业、对照及关联资料范围共595种组合、69,960个合法等级分项。若书目改变，前述数字只用于与旧版比较。

   ```sh
   python -m strength.damage.rebuild verify --output work/damage --edition <运行收据中的edition>
   python -m strength.damage.rebuild named --output work/named --shared work/resources --refresh-cards
   ```

   具名项目以原稿身份和变体分别登记。`--refresh-cards` 直接从[受签原稿](../../data/strength/inputs/build-manuscripts/sources.json)重新解析成长路径、原文行号和职业等级，再读当版规则。无需准备旧评测索引。也可以从已校验的 `damage-build-cards.sqlite3` 取得同一批预选，直接重掷六栏。前者可用原文判断新规是否改变既有选择，后者适合对同一张人物卡换敌人或核旧值。15稿、16条生涯、320个实级点与主榜分别计算。

## 复用完整行动记录

向 `run` 传 `--predecessor <已展开的原版数值目录>` 可直接只读旧库。需要另一台机器只算几栏时，可只带走这些栏的凭证。

```sh
python -m strength.damage.rebuild preserve --shared work/resources --predecessor archive/current --output work/old-fighter --identity Fighter --levels 1 --lanes close_burst
python -m strength.damage.rebuild run --shared work/resources --output work/compare --predecessor work/old-fighter --identity Fighter --levels 1 --lanes close_burst
```

复用前重新生成实选人物、同一顺序的候选、同一攻击的机会成本、目标AC/豁免/生命和完整准备分布，并核当版程序与骰核。只因字母等级、总伤害或胜出动作相同，不能继承旧结论。旧军旗结果若缺少每一换装分支的共同见证，则直接重跑该栏。未选路线仍留在两套完整原档。传输小包是派工选项，不是冷启动必需品。

当前结果的版本键包含实际子模块提交、未提交的规则文件差异、资源目录与准入清单的签名、物理算法及本次干预。用户给出的版本名称只用于说明。即使名称与旧版相同，输入有变仍生成新键。已经发布的 v2.41.4 保有原来的签名。

## 同一窗口的通用与设定场景

[地区模拟](cold_regions.py)从功能计划中的书架、设定比例与同书本职重新建立参照。它用[区域程序差异](../function/model/region-editions.json)恢复三套时序中的相关代码。人物、场地、目标、位置与两批结果均从本次输入生成。无需原来的 `tmp/published-coverage`、人物包或桥接表。使用全流程命令时已包含这一步，也可在 `strength.function.rebuild prepare` 之后单独运行。

```sh
python -m strength.damage.cold_regions work/functions work/regions
```

## 换书或换遭遇

- `source-diff --before <旧资源目录> --after <新资源目录> --output work/source-impact.json` 按稳定资源ID比较原文，并同时查旧、新两边的取得资格，可用 `--resource <稳定ID>` 缩小范围。可用资料范围的变化、被移除的法术和新出现的合法选项须一同考虑。新增或改写的自然语言若超出已实现效果，列表明确要求人工核定。补好动作、时点、支付和来源后才进入生产，不能以旧数或零分代替。
- `target-diff --before <旧XMM.json> --after <新XMM.json> --output work/targets.json` 直接比较20级乘六栏的生命、AC、豁免及目标数。更改一只怪物未必改变相应挑战等级的中位数。具名见证使用具体怪物，仍要复核它自己是否改变。
- 自定义基准使用 `damage.target` 指明受影响人物、等级、栏位，以及 `hp`、`ac`、`count`、`saves` 中的实际改变。用 `impact` 查派工，再用 `run --change <文件> --predecessor <原档>` 实算。只换构筑份额用 `damage.profile`，六项原始伤害不会因字母调档被重掷。五个冒险日的故事顺序属功能/综合域，不会自动改变独立DPR靶场。
- Python 总控可调用 `strength.damage.rebuild.prepare/run/impact/verify`、`strength.damage.rebuild_delta.source_delta/target_delta` 与 `strength.damage.rebuild_join.install_overlay`。最后一个入口把局部结果按逻辑身份映回母版实际地址，然后可交给 `Reader(parent,edition=...,variant_dir=...)`。保留其返回的新增行动目录，才能继续追溯新测路线。尚未测齐的受影响项不能伪装成沿用母版。
- 远超阈值的数字不能自行变成EX。默认高阶双流星使用实际的具名付款。其他具名敌人、禁用关键法术、变更出手窗口、放宽反制范围或改变怪物时，分别处理可触发条件。一个新的泛用AC靶场不会自行签出对具名首领的破界。

## 验收与成本

[重建验收记录](../../docs/work-notes/damage-source-rebuild/README.md)给出无旧缓存、复用原档、改变AC、只换构筑份额和新增可执行动作的实测。可以用 `workspace` 在空目录复制求解代码与必要的公开小输入、挂载只读使用的原书目录。新工作区不带旧 `tmp`、DPR端点或评测 Markdown 清单。跨机器移植时还需存在同版原书或对等路径。完整归档和原始行动不能作为过程文件清理。
