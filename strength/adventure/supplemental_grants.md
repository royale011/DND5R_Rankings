# 普通出版人物卡：赠法来源诊断

`strength/adventure/supplemental_grants.py` 是可选审计层。父层在 `source_access.project` 之后，调用 `inspect_grants(public, packet, profile, projection, modules, witnesses)`。`profile` 必须是 `packet['profiles'][i]['alternatives'][j]` 中的**原投影输入**，而不是 `projection['planner']['profile']`。启用塑能专家追踪时，在原有 `inputs.full_vocabulary()` 上下文中建立 `PublicationWitnesses(identity, modules)`，经 `witnesses.produce(inputs.produce, ...)` 走一遍现有生成器；把同一份见证交给 `project` 和审计函数。不重建另一张相似的卡，不改父层、原角色卡、队伍岗位、模组条件、权重或分数。旧的精确 typed-sheet 见证若有效也可给子职表作证，但没有专长选择轨迹就不补认专长。

- `confirmed` 是已核来源，不是已获付款权限。每行含 `resource`、`basis`、`sourceRef`、`spellRef`、`firstLevel`、`firstLevels` 和 `proof`。首个可用等级按各真实历史分别验证；若现级均有效但各历史首次等级不同，`firstLevel` 为 `null`，详见 `firstLevels`。同一道法术可有不止一个实际来源；不因此返还普通习得位置，也不从结果推算免费次数、剩余法术位、准备容量或成功率。
- `unresolved` 保留无法绑定的对象、分支、专长历史、法术印本及其他有条件情况。找不到当版源文或分支证明，是证据缺口，不表示没有该领域或没有另一条授法途径。“混合 `known`”和扩大法表都不能作独立的习得证据；没有从本卡报告并被证明的整列不自动入账。

## 用真实规则核对的例子

- `FRHoF` 知识领域的命令术：来源是知识领域法术特性以及其 3 级行，不是同名职业法表条目。若 4 级卡的混合字段误带秘法眼，表上是 7 级才生效。未报告的鉴定术不由表自动补进结果。
- `AU` Vestige Patron 的 Light Domain 分支在魔契师 5 级取得火球术；换成 Life Domain 不会经这项特性得到火球术。若同一张卡在合法等级实际选择了塑能专家（Evocation Adept，`AU`），两条授法可同时有证据。专长检查原选择、对应印本允许的选择机会、当时已有的施法／魔契能力、法术位进度和所授 `XPHB` 印本，不拿 `evocation` 标记或名称覆盖当作证据。
- `FRHoF` 崇高魔灵之誓的圣武士测试夹具分别模拟 4 级和 8 级选择塑能专家：两份历史在 9 级才都有专长授予的火球术，浓酸球和力场墙在该级仍未开放。这里的选择轨迹是**测试夹具**，不是给真实人物免费安排两次专长；等级、资格、法术位与法术表引用的是公开 RAW。独立的忠实坐骑特性仍按它自己的 5 级来源核对。

## 边界与复验

只审计带普通 `publication` 的原卡，不接管本职核心卡或 Theurgy 等映射。子职仅支持已识别的无条件直列始终准备表和上述 Vestige 分支；特性继承、跨世代兼容、来源不明的印本、其他条件赠法、伙伴／物品、限次花槽、子职专用施法成长及改写了有关选择字段的归一化仍需独立证据。基础类的少数明确始终准备法术只核准备来源，不处理伴随的限次用途。此模块不是全榜剩余缺口清零，不改旧导出或运行时。

`tests/test_adventure_supplemental_grants.py` 用公开规则对象测试正反例，另查 Node 读入数据时的边界。集成测试从固定版本的 UA 索引和合作方镜像重新生成人物卡。只有两者就绪，才可用它确认真实构筑的来源。
