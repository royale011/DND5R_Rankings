# 声明验证器v2窄修交付

修正了首版验证器在明确支持范围内的三类问题：同一法术的大小写变体能占多个名额；Ritual/Window入口可接受超出普通20级的人物/类级；Artificer法表被错误按XPHB来源查询。另将未实现的history/窗口解释器返回Unknown，保留来源数据，不伪称其规则非法。原v1包和作者树未改。

## 已复现与修复

首版原18回归通过后，独立输入仍能让Bard1用4个Healing Word拼写取得“合法4名额”；Tome可用1个Guidance拼写成3戏法，或绕过other_prepared排除；Ritual Caster的PB4可只含2种法术。v2把输入解析为实际源对象的规范Name|Source，再做计数、已有选择/替换、Tome排除和MS卷轴资格比较。合法大小写输入仍可用，同名不同印本不自动合并；未绑定印本是Unknown。

首版20→21可使Ritual Caster得到PB7和第7道仪式；Wizard21也能消费Memorize窗口，尽管model21本来会拒绝。v2在各入口核整数及注册的职业/普通人物20级上限，失败前不改choices/seen/used。Tome没有印本Warlock等级前提，仍保留已声明取得特性的非Warlock窗口，不把关联class变成新增前提。

法表helper按明确注册的class-source组合查询：Artificer→EFA，其他已注册核心按其来源；未知组合为Unknown。它只是名单事实检查，不是角色取得权限。

每日准备类的完整history、Wizard普通准备history以及其他未实现模式返回Unknown；独立纯Wizard免费入书和level模式仍校验逐级取得。通用Window只处理核心85条中已实现的level/rest窗口；43条附录仍有其已读来源，但不从同名职业推导通用解释器。此调整也阻止首版把TCE Bardic Versatility错配Fighter ASI后仍报告窗口有效。

## 验证与适用范围

- 原18+新增6，共24项声明/静态回归通过。
- 原独立探针保持反例输入和判定不变复跑（只调整冻结模块导入路径，并允许用DND_RULE_SOURCE_ROOT指定源根）：重复UID、Tome排除、非法等级都被拒；EFA真实membership为true。证据在evidence/。
- 又做17项独立检查，历史由实际源表增量组装，包含Bard10低环外表2项/第三项拒绝、Wizard10真实24书目/4个五环及提前获取拒绝、同一次群体LR的不同actor名额、两份合法声明MI实例的独立额度、MS卷轴、共享Wizard表卷轴、书目日期与未绑定history。不是携带概率或运行测试。
- 原先15边界逐项覆盖程度见fifteen-boundary-coverage.json。实际book custody、真实休息、完整feat/属性历史、Arcanum/Mastery等实际出入项并未由本声明账本证明；没有把这些部分写成通过。

核心catalog、43附录、256源对象、33文件pin和方法快照均保持原字节。此前独立源审重点为核心数量/窗口和所列边界；43扩展已检查来源字节/状态标识，并对先前实际读过的旧TCE及卷轴等条目交叉核对，没有声称独立重审全部43语义或使全部559身份运行可用。

冻结输入只新增声明层拒绝/规范化能力，无Actor/IO、SourceGrant、RestAuthority、市场、物品或施法效果权限；runtime_authority仍false。全部复验FLOW CPU14/线程池1，无API或NERO-PC。本次修订由我实现并自测，Root随后独立review/复验。
