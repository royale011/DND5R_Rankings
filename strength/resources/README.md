# 来源、选择与逐级配置

本包回答三个问题。某条规则刊在哪里，某个身份在指定等级能选择什么，以及给定出发卡实际带了什么。查询返回出版身份、规则前提、支付条件与原始数量。伤害、生存和任务完成率由消费这些选择的引擎计算。

```python
from pathlib import Path
from strength.resources import Catalog, build, verify, validate_allocation, origin_scores

directory = Path("artifacts/strength-resources")
receipt = build(directory)
verify(directory)
with Catalog(directory) as db:
    banner = db.find("Banner of Life", "item", "KibblesWarlordPlayerPack")[0]
    rule = db.rules(banner["id"])
    citations = db.provenance(banner["id"])
    career = "base:Warlord/KT-CLL"
    rights = db.shelf(career, 10, "same")
    tickets = db.profiles(career, 10, "same")
    selected = db.profile(career, 10, tickets[0]["profile"])
    owners = db.affected_choices([banner["id"]], levels=[10])

points = validate_allocation("point_cost", [15, 14, 15, 8, 10, 8])
final = origin_scores(points["assigned"], (2, 0, 1, 0, 0, 0), {"str", "con", "dex"})
```

## 出版准入

| 范围 | 生效条件 |
| --- | --- |
| 官方 | 全局使用在册官方出版物，包括独立发行的空际远坠。具体仍受法表、角色等级、选项名额、物品库存、同调与实战前提约束。 |
| UA | 对应 UA 是该身份的自带来源。神圣奇术只获得实际领域授予的选择，试验中的同名版本分别保存。 |
| 合作方同书 | 正常配置开放角色本书和正文点名的依赖。共享作者、公司或世界观不能自动解锁整本资料。 |
| 关联出版物 | 只有已有逐项依据的身份支持 `related`。枪法师还保留单换环法的 `selective` 配置。军阀数字包 316 的物品和专长有自己的来源键。 |

`shelf` 中的 `official_pool` 与 `full` 指可进入候选的出版物。`named_grants_only`、`chassis_only` 分别指单独授予与母职规则依赖。绝大部分没有相邻书获准的身份只提供 `same`。每个角色单独保存最高评测等级，中土低等级资源不会延伸至 T3 或 T4。奥法骑士和勇气诗人炮台作为参考构筑有独立配置键。

新版人口按实际身份集合核对。可运行 `python -m strength.resources.public_scope <输出目录> --identities <当版身份CSV> --pairs <同书关联CSV> --approved <逐身份准入CSV>`。准入表用 `identity,source,licensed_book,status,authority,evidence,reason` 标明确切出版物、资格、证据与原因。源文的截止等级和位置始终取自当版身份清单。同一本已核合作出版物可沿用对应版本、书名与源文件的授权，关联作者或未经核实的投稿不能靠存放目录自动加入。历史清单的 595 行与其中 559 项准入只用于核对带原 SHA 的那一版。随后可以增加、撤下或替换身份，已冻结的百分位参照另外保存。完整冷建也接受这三个可选参数。

## 因果和精度

- **选择**包括生成初始属性的方法、点购或实掷分配、背景的加点、所选物种、职业、专长、法术和物品。旧人物卡已经合并的起始属性，按其明确记载的 27 点购与三点背景增益分解。若多个合法解均与记载一致，逐组保留，缺少玩家选择证据时没有人为概率。协力者直接采用合格生物原型。
- **规则**保存固定加值、骰式、法术距离、持续时间、材料、护甲基值与法术位进度等。每个数值有所有者、单位、原始字面量和精确分数。目标数据块的 AC、HP 与属性归属为 `target`。多效果的同一次施放只引用一次动作及消耗池。例如生命之旗的一次治疗同时消耗附赠动作、物品充能和指挥骰。
- **可用性**记录书架、施法职业、取得等级、是否为额外备法或无槽次数、先决条件、选择数量及互斥关系。法表项进一步区分可学习、已经准备、可在休息后换入。查 `choices(..., state="available")` 返回带前提的候选。它不替角色支出 ASI、购置或同调物品。
- **派生规则**以公式引用独立输入。角色成品 AC、命中、DC、HP 和具体伤害不能被当作独立角色选择再加一次权重。原书需要完整条件的骰式保留条款定位，待动作处理器落实触发和付款才产生伤害或治疗。

## 数据与复核

`resource-index.sqlite3` 保存身份、来源、位置、所读文件的 Git 提交和 SHA-256、别名、依赖及准入。稳定资源键包含出版物、对象类型、名称与所属职业或子职；换页不会改变资源键。中文别名通过本地中文镜像的 `ENG_name` 和所属身份匹配，英文原版独立决定规则。履历采用现行项目出版清单，私有创作和未获准的社区包不参与。

`resource-rules-*.sqlite3` 按资源类型保存数值、单位和公式。`resource-profiles-L*.sqlite3` 按角色等级保存固定卡的选择及准备、装备、能力分配和法术位预算。配置表可追溯同一人物在准备情境、物资档及候选分支上的原始份额。模型尚未测量的效果保留来源、原文指纹以及可核对的前提；没有证据推算个人已选物种或背景时，只保留可选集合。

`Catalog.effects_of` 沿规则依赖找受影响的资源。`actual_holders` 列出现有卡已经取得或持有的项目。`observed_users` 返回具名事件、归属、样本级别与出处；例如奥术涌动实付按实际等级，神圣新星的整日实用见证按原 Tier 保存。对手席或队友的施放有自己的归属。`eligible_competitors` 独立检查原本可改选资源的范围、对应付款和名额，包括未购买者；结果附带的 `adoption` 为待测状态。禁用物品时先查前两组，物品增强或加入时还须核对后一组。成套比较仍需纳入受益队友和替补。[按条件筛选与实用凭据](interventions.py)

`unresolved_reference` 保存缺少唯一适用来源的印本文字或外部引用，`profile["unresolved"]` 保存只有抽象武器或能力称谓的原卡记录。它们都可以通过原始来源继续核对。

`python -m strength.resources build <目录>` 生成分片，`python -m strength.resources verify <目录>` 核对全体文件哈希、数据库外键、逐项来源、配置引用及独立输入约束。发布目录由项目的统一发布流程决定。

## 从原书和构筑规则重新开卡

要验证独立重建，运行 `python -m strength.resources.cold_build <新空目录>`。输入包括当前子模块的确切版本、出版准入决定、各职业的固定属性与成长策略、法术与装备的优先顺序、准备时机与物资分布。程序逐级重算能否取得、有哪些互斥选择、各自占多少份额，并重建持有者和准入范围。它拒绝从项目的临时工作区、既有数值发行或私人目录读取输入。完成后 `cold-input-receipt.json` 逐文件记录使用的输入和输出分片哈希，原有完整签收库不受影响。

可以加 `--workers 4` 让不同工人分别计算等级。[冷建工作记录](../../docs/work-notes/2026-12-04-资源冷建与已付选择.md)提供本次 1,470 项实际输入的出处、干净检出复核及最小覆盖。工作区曾遗留两份旧版合作扩展文件，读取时按 Git 树排除；已签库的历史出处仍可通过 `Catalog(..., include_historical=True).provenance(...)` 查看，旧版 Git 提交已分别还原。

查询某一个身份无需重建全榜。例如，`strength.resources.cold_cards.options("Fighter/Eldritch Knight/XPHB", 7, 0, 0)` 返回第一个准备窗口、第一种物资分配下的实际候选卡及概率。每组中的几个可替换形态属于同一项概率，不能把每个形态各算一份。四个窗口、四个物资档及同书、关联书、只换一项的职业生涯都能独立查询。尚未取子职的早期角色沿用当版规定的本职对照配置。专册军阀的起始属性规划、灵能师当级已学训法也依原本的取得时点保留。

由规则生成的配置标识使用选择内容的 SHA-256。历史包中的数字仅是各自人物数组的本地索引。跨版核对同一席位，应按身份、等级、书架、准备窗口、装备档、普通或付费路线，比对每组互斥成员及其概率。某一窗多出一个表项、修订准备费用或角色改学某项能力，都能通过这组比较定位。[资源选择与实战入场的逐组对照](../../data/strength/corrections/harvest-20261204/resource-card-contrast.json.gz)

全套冷建仍读三张有出处的实测表作为「曾经实际使用」的历史证据。它们分别记录次级法术涌动的真实费用、神圣新星的整日施放、固定队友实际使用银光锐语。三表不参与生成谁可以取得或谁已准备某个能力。已签的旧人物包可作为历史比对，显式 `--profile-input archived` 才读取旧的构筑快照；它不属于用源文重新计算。

如印本改动、禁用某项资源或变更一条构筑策略，先用 `eligible_competitors` 查有资格重新选择的角色，再核 `actual_holders`、真实支付者及队友。重开相应等级的候选；原先没有购买者不等于没有潜在受益者。只有真实入场选择、行动或比较席发生变化，才需要重新投相应的伤害、功能或冒险场次。已冻结的综合百分位参照不会因此改变。

验证时应从 `data/strength/current.json` 取得当版发行，按发行清单哈希展开相关分片。临时目录里可能还留有更早的整阶库，不能替代已签的逐级人物。例如丰收领域的神圣奇术从 5 级起，有三分之一的来源分支把《歪曲之月》的 Summer Winds 学入法术书，中央有六分之一实付一格准备。独立伤害对照已经持有正确的法术。正式入场前的两次准备处理都必须保住这次购买，包括为银光锐语保留的原始准备与交换项。两个队伍分别以相同种子复原旧侧并重新求解；2,272 个独立功能值还逐格复核了原支付和合法换备。[实际入场复核后的中央收据](../../data/strength/corrections/harvest-20261204-v2/harvest-current-ready.json)与[禁银光联合控制](../../data/strength/corrections/harvest-20261204/scc-off/off-ready.json)记录了范围与来源。第一次修正只校验了入场前的名单，继续作为历史对照保存。
