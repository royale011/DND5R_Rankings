# 功能评测的复算

本目录计算五个冒险日、十七个岗位、十一项受控能力及其专项题。一次观测记录实际等级、书架、谁获得了能力、谁支付资源、队伍和任务。战役环境有自己的使用比例。功能部分占总评的 90%，DPR 及等级字母由上层处理。

## 目录

- [读取已发布的数据](#读取已发布的数据)
- [从原始规则开算](#从原始规则开算)
- [哪些是输入](#哪些是输入)
- [更新印本、单项法术或场景](#更新印本单项法术或场景)
  - [正文有变时怎样复算](#正文有变时怎样复算)
  - [三人投送、移动拦截和解除检定的实算](#三人投送移动拦截和解除检定的实算)
  - [其他增量入口](#其他增量入口)
- [用公开输入复算公务资格](#用公开输入复算公务资格)
- [保存与清理](#保存与清理)

## 读取已发布的数据

先按[全库说明](../README.md)恢复同一发行的文件。下面以法师神圣奇术的丰收领域为例。

```python
from strength.function import FunctionStore

with FunctionStore(directory) as f:
    who = "Wizard/Theurgy/Harvest Domain/CrookedMoon24"
    terms = f.current_score_terms(who, 5, "standard", "mixed")
    eleven = f.controlled_rates(who, 5)["rows"]
    funded_cards = list(f.prepared(who, 5, window=0, stock=0))
    state = f.profile_inputs(funded_cards[0]["profile_keys"][0])
```

每级每队有 109 条计分项。五个完整冒险日各保留同场替补，十七个岗位各有两个分支。十一轴各按四道任务组合，另有守闸、先攻与豁免、验签与接力。两次确认分别留存。每项的 `raw_seat_pp` 是未乘偏好的换人带来的提升，`default_weight` 是占全评的绝对权重，`evidence` 指向实际观测。十一轴另给本人、普通替补和固定诗人的绝对达成率。使用 `estimand="subclass_only"` 时，比较同一可用资料范围下的本职。正式人物分保留允许该人物使用的额外书目收益。

既有发行可用 `strength.function.build(output_dir)` 恢复；此入口优先核对并复用签收分片。要验证不依赖旧模拟的重建能力，应使用下一节命令。

## 从原始规则开算

从仓库根目录执行。使用 Python 3.12 或以上、Node.js 和 Git。只保留已检出的规则子模块、程序与项目的人工建模选择即可运行单个角色。无需 FLOW、另一台计算机或旧进程状态。

1. 用[资源域的冷建入口](../resources/README.md)生成同版的 `public-scope.csv` 和 `resource-index.sqlite3`。这两份决定哪些身份入榜、可用书架与印刷等级上限，不提供胜率。以下 `work/resources` 是新建或已独立核验的资源目录。
2. 在另一个可写目录生成工作表，运行日程、岗位和独立题。下面的窄例覆盖 3 级奇械师的两支队伍，固定比较席在同一个任务中产生。

   ```sh
   python -m strength.function.rebuild prepare --shared work/resources --output work/functions --identity Artificer --levels 3
   python -m strength.function.rebuild run work/functions
   python -m strength.function.rebuild verify work/functions
   python -m strength.function.rebuild terms work/functions Artificer 3 --team mixed
   ```

   去掉 `--identity` 和 `--levels` 即列出整张准入名单。按 v2.41.4 的名单，559 个受评身份对应 588 条正式书架生涯，另保留枪法师只换一项法术的单独对照生涯。官方职业资格只以已实投的参照计算。中土职业不会产生 T3 或 T4 测试。岗位候选必须用同一份角色卡，不能把两种烹饪专精、两种季相或不同法术准备的胜出值拼成一人。
3. `run` 初始从规则建立人物、准备窗、物资、场景和行动程序。在官方样本需要预先决定神圣新星打法时，两组独立样本各 384 次比较同阶段的做法。冒险日和现场另用确认样本，官方通常每组 2,048 次，扩展角色每组 512 次。独立题根据原规则枚举、计算概率或运行专门的五轮守闸。每个工作单元保留原始产出、实际付款、两队的原始结果和来源文件指纹。重复运行跳过已签的相同任务，输入或已经核对的结果不符时停止。多工位分配可用 `--part 0 --parts 4` 至 `--part 3 --parts 4`。每个分片只领取自己名下的完整身份、等级、环境和题型。

`rebuild.terms` 输出当前这份受评卡、替补和固定队友的直接比较项。计划会为扩展书架另排匹配本职和正式本职。使用 `terms` 的 `--published` 选项按已发表的比较方式合并 109 个功能项。两个本职可能同名，分别保留扩展抽样与官方抽样。标准场与设定场的单项在这里按实际使用比例合并。同书子职独占增量另行传入同条件本职和首次授予级。缺少母职、正权重地方场或一端比较数据时，不填另一人的胜率。重新发布全榜还须通过根流程的跨域资格检验，包括 13 个本职和相同版本的六项个人 DPR。

例如，先按相同身份与等级执行 `prepare` 和 `run`，再读取含设定占比的净增。

```sh
python -m strength.function.rebuild terms work/functions "Bard/Mage of Lorehold (UA)/UA2021MagesOfStrixhaven" 6 --published --environment setting --team bard
```

具名构筑用 `python -m strength.function.cold_named --cards work/named-damage --output work/named-functions`。卡片目录由 `strength.damage.rebuild named --refresh-cards` 创建。直接从源文构建的 512 次确认环境会同时提供普通替补和固定诗人，岗位范围由题目定义生成。旧功能库和旧构筑的场景输出均可缺席。

## 哪些是输入

| 来源 | 实际用途 |
|---|---|
| 规则子模块、受支持的独立出版原文及资源域的出版许可 | 从法表、物品、类别、怪物数据块及逐级特性重建合法选择。资料目录里的其他外部作者稿不因此获得资格。 |
| `docs/work-notes/tier-adventure-days/cards.json`、`field-trial/field-settings.json`、[44 道受控题面](model/controlled-tasks.json) 与具名场景的 JS | 原始任务、时间、房间位置、遭遇顺序、休息、范围和各方的动作。 |
| `base-class-trial`、`official-subclass-trial`、`overall-score-trial`、`published-coverage` 中的 Python/JS 规则及人工书目资料 | 固定成长选择、准备和换备、物资份额、目标与动作选择、法术位、同调与日间库存。四旗由 `warlord-banners.json` 与 `warlord_banner_profiles.py` 共同定义。 |
| [场景程序的版本差异](model/program-editions.json)与 [source_programs.py](source_programs.py) | 在原始程序行上重建通用、316 军阀、伏击游侠、拼接/瘟疫能力及后续规则修正的七套入口。只存代码差异。目标体型、命中类型和可选变形的事实从印刷规则重新提取。 |
| [source_preparations.py](source_preparations.py)、[cold_context.py](cold_context.py) 与 [资源域的开卡程序](../resources/cold_cards.py) | 同一角色在四个准备窗及四档物资中的真实配置、允许取得的法术、购入时点、放弃项以及候选顺序。交换准备位时保留原位，避免按字母重排改变两项同价行动的先后。 |
| `core.py`、`build.install_preferences` 和项目选择的训练/确认种子 | 明确提交的评分偏好和抽样方法。职业等级、字母档、已选策略、预先制成的人物或旧完成率均不作为冷建的输入。 |

实际打开的文件清单和所测范围见[重建验收](../../docs/work-notes/function-source-rebuild/README.md)。复算经过的规则和模块若有变更，可重新生成清单。新资料更换了行动含义时，应先实现对应的状态、代价和触发条件；单加一个资源名称不足以产生可核对的分数。

## 更新印本、单项法术或场景

### 正文有变时怎样复算

先按[重评触发与增量原则](../../.codex/skills/official-dnd-ranking-review/references/strength-vectors.md#正文更新与重评)完整检查新旧原文、潜在用法、失败分支和全部比较席。将已经签收且经证明不受影响的测量留在原处。增量的单位是能独立重放的任务，重算后的分项、总分、资格、百分位及榜单仍用合并后的完整向量。改动涉及共用路线时，重新检查同场替补和固定诗人，即使受评者本身没有这项能力。

### 三人投送、移动拦截和解除检定的实算

[逐场说明与实测](../../docs/work-notes/2026-12-05-奇械师的功能性与冒险日.md)记录了 T3 的三道独立岗位和 T4 魔像工坊。普通装备配发、储法物品、回充与满配理论上限各自结算。三人投送允许先走到队伍中点，落点可见且没有特定关联物，按传送术的非常熟悉表重掷意外。计分只认规定地点，意外伤害另记。移动拦截采用该机器人的地面移动、实际豁免与状态免疫，原地操作仍要剥夺行动。旧程序在解除时漏了施法者自己的灵光一闪。已付过的反应不会再用。

从完整父版 `v2.41.4-strength-90de897ca7fe0abc` 读取已签人物、装备和场景。[场景修正](scene_revision.py)在新版本和从规则重建的程序上生效，原发布仍可核对。[逐组确认](../../data/strength/corrections/scene-20261205/confirmed.json.gz)是 gzip 压缩的 JSON，依次保存计划和结果。每组的 `task` 为等级、抽样组、身份、环境与构筑变体。每条 `rows` 依次存任务与种子、旧发布值、旧规则重放、新规则实测、前后策略号、确认样本的花费及传送结果。意外重掷不重复收费。新规则实测保留绝对交付，汇总时再和同场新替补比较。

在计算主机上可用 `python -m strength.function.scene_remeasure work/scene-confirm --workers 2` 独立重放。已有同一场景的预演目录时，另选空目录运行并用 `--reuse` 指向上次目录。只复用动作程序、整份输入、身份和原对照都吻合的确认样本。曾分别抽样后加权的两套配置，重放时要先拆回两套、各跑原种子，再按原比例合并。将两个配置池混在一起抽样会改变原来的骰序。记录中的 `shares` 和 `arms` 保留份额与两份独立结果。

用 `python -m strength.function.scene_publish work/scene-stage` 把仓库内已核对的确认记录安装到由 `strength.revisions stage` 准备的独立父版副本，重核资格和具名构筑。再以该目录中的 `scene-update.json` 为凭据运行 `strength.revisions scores` 与 `seal`。所有旧值均需复现。只改评分偏好时直接走[调权流程](../README.md#调整规则或团风)。

### 其他增量入口

- `python -m strength.function.rebuild change <相对路径...>` 可列出受同一个输入支配的任务类别和比较席。用资源域比较两个版本拿到变化对象，再用独立工作目录重跑真正受影响的可选配置。资格要看哪些参照人物可重新购入新资源，不限于上一版已经选择的人。
- `FunctionStore.plan(changes, identity=..., level=...)` 会返回细分题目和需要的新输入。`f.replay(...)` 对已支持的银光锐语禁用/距离、四面军旗、换装备、可执行的法术或技能授予、五日混合和若干顺序/休整变化，按同场人物共同运行。它列出缺少的动作定义。每次行动的准备、主动作、附赠、反应、专注或充能只能支付一次。
- 仅测试某一组实际岗位或日程，可运行 `python -m strength.function.cold work/one Artificer 3 --task day.0`。用 `--changes alterations.json` 附加合法更改。`--scenario scenario.json` 可保留一个已写好的日程目标并调整简报、得分比重或指定印刷敌人的 HP、AC、豁免和传奇抗力。自定义场景文件的[可运行例子](../../docs/work-notes/function-source-rebuild/road-scenario.json)以官道遇袭任务为基础。全新遭遇的分队规则、移动路线或特殊胜利条件仍需在运行程序里明写，不能作为普通环境权重替代。
- 已有完整数库可用实际签名减少无关计算。当前丰收及糕点师的联合更正，可在恢复其指定父版后运行下面的命令。有权限比对两队、普通替补和诗人收入的 **同一次** 干预，才可把结果写回评测。

   ```sh
   python -m strength.function.cuisine_trial data/strength/local/v2.41.4-strength-b79e12fca8d74aa8 --output work/cuisine-physical --workers 2
   python -m strength.function.funded_patch work/funded --harvest data/strength/corrections/harvest-20261204-v2 --cuisine data/strength/corrections/cuisine-20261204
   ```

第一条是从固定印本人物重新确认烹饪学院。第二条用已公开的两份物理对照，在独立目录重做当前功能、两队分项及联合资格，写出 `function-funded-update.json` 和有变化的对象。两个更正都以 b79e 为直接父版。最初的丰收试验只用于解释发现问题的经过；不要把它和第二版增量连续相加。需要从原规则复算而非查父版时，使用上面的 `rebuild` 或 `source_check`。

## 用公开输入复算公务资格

运行 `python -m strength.function.civil_revision --verify-public` 可以从 Git 中的观测和同版计分分片重建抄签与口令、连续签收两项资格，逐条检查更正前后的依据与分数。两道公务达到 65% 且领先 25 个百分点后，还要分别检查原有同类受控题与新增现场，两个地方都至少要有一道领先 5 个百分点。[2 级武僧的完整算例](../../docs/work-notes/function-route-audit/civil.md)列出了参照、继承和实际修正范围。

## 保存与清理

项目保留两台机器各自完整的约 52.82 GB 已签收档案，连同未选动作、候选、抽样和原始分项。不要清除这些数据、不可变发行、来源清单或正式校正凭证。某一份空目录试算下的临时程序、临时排序和过期锁能在另外的目录重建。已签收的任务记录仍可用于复查曾采取的具体行动及其代价。不要用第一次测算的缓存填补新版本缺少的实测。
