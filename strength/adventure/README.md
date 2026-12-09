# 冒险日新版执行基础

这里保存 P1／P2 改造的可运行代码。现行榜单、权重和旧执行包保持原版；本目录尚不能代替全部冒险日、岗位和受控题的正式复算。[工作记录](../../docs/work-notes/2026-12-09-adventure-policy-completeness.md)说明进度，[逐题复核](../../docs/work-notes/2026-12-09-adventure-task-review.md)列出仍需迁移的实际目标。

## 来源和角色状态

`inputs.py` 从当前规则源文生成完整词表输入，保留原有付费构筑选择。`source_access.py` 将职业法表、实际习得、法术书、普通准备、始终准备、秘法与免费次数分别登记。`card_evidence.py` 跟踪实际生成过程中的替换，例如侦察法师用 Silvery Barbs 替换 Feather Fall 的入书与准备位置；不靠模板相似程度猜测。

来源记录包含文件指纹和数据位置。生产器曾经给过某个权限，并不代表该权限符合规则。塑能专家按 AU 原文记为始终准备，额外法术不自动入书或免费施放；有完整记录和规则证明的准备空位可在合法窗口补入。无法查明的位置不凭数量差释放。

`native_edition.py` 复制并固定新的运行包，使用真正的 `Actor` 扣资源。当前已验证普通法术位、法术书仪式、固定秘法、神圣干预与祈愿路径；声明了一个途径或持有一条来源记录，都不能免掉准备、组件与实际付款检查。高等神圣干预另存跨长休冷却，不能通过重建角色刷新。尚未绑定的来源保留缺口。

```bash
git submodule update --init --recursive
python -m strength.adventure.source_access Wizard 9 --output /tmp/wizard-access.json
python -m strength.adventure.native_edition --work /tmp/adventure-native --pick Cleric:17:0:0:0:0
```

`pick` 的六段分别是身份、等级、准备窗口输入、装备输入、构筑组及组内选项。窗口输入是生成器参数，不是已经取得情报或完成休息的证明。

`party_edition.py` 与 `party_source.mjs` 可将已核实的法师、邪术师、牧师、游荡者，以及吟游诗人、德鲁伊、术士、圣武士、游侠和 EFA 奇械师基础构筑接成同一个持续队伍。各人保留自己的权限和消耗，共用一个休息与情报状态；共享物料仍由实际库存服务检查。吟游诗人和术士不会因休息任意更换习得法术；圣武士与游侠一次长休至多替换一项。奇械师需持有适用工具，昂贵或消耗材料另行支付。当前只验证了部分施法事务，缺少任务效果或规则适配时，来源完整性声明仍为未完成。

`wizard_growth.py` 另提供初始法术书选择：逐级核实起始六道及其后的正常升级名额、取得时的环阶、职业法表和准备上限。它保留原构筑的属性、专长、装备与群组占比，并给新选择独立的来源指纹。`party_edition.py --growth-choices FILE` 只接受“所选 pick → growth／prepared”的选择记录，经原始构筑验证后重建；不能提交任意改好的角色，也不能在休息时改写成长历史。当前范围为 1–17 级基础法师，抄录、子职与高等级特殊选择仍待适配。

`source_inheritance.py` 将解析后的继承记录与实际原始条目分开保存。父记录、复制操作及每个继承字段都有真实位置；不会给合并出来的对象编造 JSON 坐标。当前登记中的 547 个非映射身份均能定位，包含 71 个继承记录；这项检查只证明来源定位，不能代替取得权限或效果验证。

`party_edition.py --cantrip-choices FILE` 可声明完整的初始职业戏法选择，按实际职业法表和等级名额核实，并与法师入书分支保留各自来源。零环施法仍检查动作、成分与当前授权，不消耗法术位不等于免费动作。额外来源不退还已付选择；EFA 的修复术由奇械魔法独立授予，不能塞进并不存在的职业法表位置。这个构建入口只处理初始选择。已有完整戏法记录的法师与 EFA 奇械师，可在真实长休回执的窗口内通过 `replaceCantrip` 更换一项；同次普通准备可以先后进行，初始成长记录不改写。当前替换池只绑定已核实的 XPHB 印本，其他印本与具体效果另行适配。

## 连续执行和策略

`session.mjs` 管理共用时钟、动作占用、支付时点、实体位置与交接。`information.mjs` 管理谁实际知道什么，以及信息是否送达另一名成员。`rest.mjs` 核实休息时间、中断、恢复和准备窗口。不同组件使用同一角色账本，不各自补一份法术位。

同一个世界中的情报处理器应复用 `createInformationState` 返回的状态；重新建立处理器不会清空既有知识和施法限制。实际长休由 `RestAuthority` 出具回执，经 `acceptRecovery` 验证后才重置相应的占卜次数。探知的二十四小时重试限制和死者交谈的十天限制继续保留。技术事件编号留在审计记录中，不向角色泄露其他成员的私下活动。

`capabilities.mjs` 和 `preparation.mjs` 从有来源的能力与当前权限发现候选。`policy.mjs` 仅根据可观察状态和显式预测模型搜索后续行动。搜索预算、截断与预测值会留在结果中；预测效用不是任务成绩。

`live_pilot.py` 可构建一个牧师 5／游荡者 5 的完整回归任务：调查、报告、长休换备、付款、询问死者、开门、取物、返回并交给收件人。它验证了这条执行链，不能代表所有职业、资源或冒险日。

```bash
adventure_bundle=$(python -m strength.adventure.live_pilot --work /tmp/adventure-dispatch)
node "$adventure_bundle/adventure/live_pilot.mjs" '{"seed":3,"controller":"search"}'
```

`transport.mjs` 按不同乘员记录 Plane Shift 的实际移动，不强制最后返程，也没有第三次或第四次使用的收益截断。现有独立运输测试仍是机制回归，不是 4C 的新版成绩。

`museum_edition.py` 构建四名 Tier 1 游荡者的博物馆路线，逐人调查、传话、藏身、休息、取物和交接。接应人改地点或没有按时出现时，要按实际位置结算；物品出了馆仍不等于送达。“同伴还在馆内”与“同伴被拘押”分别处理，未实现的拘押部分不算分。

`evacuation_edition.py` 构建真实牧师资源驱动的跨位面接力。决策只根据已知目的地、本人剩余资源和实际听到的接收结果安排往返。普通施法需要对应方向的音叉，高等干预使用其自身规则；每次仍由原生 Actor 付款。接收处拒收、人数超限、缺返程音叉或时间耗尽都各自结算。该回归仅覆盖运输／接收片段，未模拟 4C 的前后队战斗。

```bash
museum_bundle=$(python -m strength.adventure.museum_edition --work /tmp/adventure-museum)
node "$museum_bundle/museum.mjs" --condition diverted --seed 924
evacuation_bundle=$(python -m strength.adventure.evacuation_edition --work /tmp/adventure-evacuation)
node "$evacuation_bundle/evacuation.mjs" --forks outward-only --receiver open
```

`battle_edition.py` 在复制的执行包中把原生战斗变成可停顿的分步执行，保留先攻、随机流、敌人与角色对象。同步运行与分步运行已有真实源文队伍对照。当前共用时钟桥接只接受经过核实的全队战斗；同一场地里已有花本人主动作进行调查的操作：其他成员照常战斗，操作者当轮不再攻击，失能时不能继续工作。规则记录固定到 Study 的实际来源；队伍拆岗、额外动作、召唤物与场地几何未绑定时仍会拒绝计分。

`objectives.mjs` 从同一 Session 的实际移动、保管、付款、行动和世界状态读取结果；`card_contracts.mjs` 保留二十题的原有子项占比。承诺、角色声明和传闻不能代替履约；仪式进度要求逐名 NPC 的实际动作，二十级终局保留联合胜负，三个半位面的进度不另加分。尚未绑定或未观察的条件报告不完整。这一层验证结算语义，不代表已迁移全部原生场景。

`obstacle_edition.py` 将敲击术、穿墙术与塑石术接到真实角色的权限、组件和法术位。候选来自本人可用资源与已观察的障碍，隐藏材质改变实际效果而不提前改变菜单或报价。敲击术分别处理普通锁、卡住／门闩及秘法锁压制，穿墙术记录通道尺寸、关闭和实际占位者弹出；打开通路不自动运人或交付。尚未适配的复合物体等交互会阻止计分，不能冒充一次普通失败。

`party_battle_edition.py` 将同一批角色接入原生战斗与 Session 时钟，战前付款、战斗伤害、休息和换备沿用原对象。基础法师可不施放法师护甲，以实际基础 AC 入战；施放后才取得相应防御，结束时间与穿戴记录单独检查。目前只核验了 5 级、基础装备的四类本职组合，其他战斗效果和场地仍有缺口，结果不进入榜单。

`gate_edition.py` 按一张明确设置的通道图核算异界之门运输：逐人移动、疾走、穿过正面、实际接收与返程各有记录。施法使用真实牧师准备、九环法术位和价值至少 5,000 GP 的钻石；结束专注或失能后不再允许穿门，已到另一侧的人仍可继续走到接收区。样例允许任务开始前八小时准备，再运行独立的二十四小时运输窗口；通道布置、队伍顺序和准备机会都是该回归的条件，不是法术本身的通用人数上限或 4C 完整成绩。

## 验证和迁移边界

`validation.py` 固定运行包、策略与世界条件，分别运行开发组和确认组。只换种子或病例名不算新的结构条件；执行错误或实现缺口也不算角色得零分。每次试验保存原始记录与指纹，按物理核心分配进程。高均值触发复核，不触发自动扣分。

`revision.py` 在隔离版本修复了禁止长休后仍获低难度寻路重试，以及带附加指标的多日结果被固定列宽读错的问题。旧版仍可按原样复算。这些修复不代表旧的四策略控制器和全部场景简化已经替换。

```bash
python -m unittest discover -s tests -p 'test_adventure_*.py'
for test in tests/adventure-*.test.mjs; do node "$test"; done
python tools/build_review_skill_bundles.py --check
```

真实源文测试需要仓库固定提交的规则子模块。完整任务迁移、全部来源的执行适配、跨角色对照和正式成绩发布尚未完成。公开资源的代码留在本目录；私设专属实现和资料应放在不上传的 `homebrews/`。

`source_census.py` 可检查当前输入登记与公开准入目录相交的职业及子职。结果列出来源投影、缺口和解析错误，不产生通过率或成绩；只使用真实出版等级。结果目录须在源码外，并固定所用资源索引与源码指纹。

```bash
python -m strength.adventure.source_census --out /tmp/adventure-sources --workers 12 --index data/strength/local/v2.41.4-strength-1d3c266b34a63cca
```
