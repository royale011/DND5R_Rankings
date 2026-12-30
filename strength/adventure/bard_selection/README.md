# 诗人通常选法的条件化候选

本包把已有校准证据整理成三条**完整、合法的普通 1–20 级选法历史**，用于后续策略搜索及准备限制对照。它们不是人口配置样本、必带清单、最优解或新的排名输入。没有给路线赋概率，也没有按“诗人可能被高估”的假设挑结果。三个完整清单由研究者补成，任何一篇来源都没有提供或验证整份人物。

[candidates.json](candidates.json) 保存每级新增和替换；[comparisons.json](comparisons.json) 是实际源码验证后的时间／名额对照。取得资格由已有 [bard_growth.py](../bard_growth.py) 核准，仍接原始付费构筑、属性、物种、其他赠予与 [party_edition.py](../party_edition.py)。这里只新增候选数据和薄封装，不改它们的规则或当前默认配置。

## 三条路线和机会成本

前三条路线的普通 1–9 级历史相同。十级以后的不同选择来自明列的队伍分工或已有授权条件，不读取隐藏题目或未来宝物。条件本身尚未执行成真实访谈／队友合作回执，因此不能凭它自动计入队友收益。

| 路线 | 选择条件 | 保留的代价 |
| --- | --- | --- |
| `low_coverage` | 十级优先补自己的低环恢复与防护候选 | 十级新增治疗祷言、替换进护盾术，暂缓力场墙及部分高环 |
| `control_shared_support` | 十级选择前已知队友承担恢复岗位，自己保留控制和高环 | 不取得治疗祷言／回生术；队友失联或耗尽资源不会让本人免费得到它们 |
| `adept_at8_coverage` | 当前明确允许 AU，原构筑已在八级付出塑能专家的取得代价 | 保留该分支的实际属性与其他成本，不与前两条假装同成本；独立力场墙不占新普通位置 |

第三条使用原生成器明确的 `featAt=8`、`featAtAlternatives=[8]` 分支；不用二十级某些构筑族合并的 `[4,12,16]` 不确定时点。AU《Arcana Unleashed》的索引一般发行日是 2026-09-15。它在本例的明确允许书目中，不用于解释此前社区帖的选择，也不因为已经出版就推定每桌允许。没有已有授权记录的 Magic Initiate、子职和物种法术只列候选缺口，不硬补给 Native 人物。

下表用源码规范名称定位，数字是按该历史首次取得／准备的职业等级；“—”表示这条路线未选，不表示法术无效或职业做不到。

| 法术 | 低环补缺 | 控制／队友恢复 | 已付八级专长 |
| --- | ---: | ---: | ---: |
| Prayer of Healing | 10 | — | 10 |
| Shield | 10 | 11 | 10 |
| Counterspell | 13 | 10 | 13 |
| Wall of Force | 11 | 10 | 9（独立授予） |
| Mass Suggestion | 16 | 11 | 11 |
| Forcecage | 19 | 13 | 19 |
| Contingency | 18 | 14 | 16 |
| Revivify | 11 | — | 11 |
| Maze | — | 15 | — |

这不是数值收益表。Forcecage 的昂贵消耗材料、反应法术的真实触发、法术位竞争、专注、目标条件和执行结果仍须另核。某项较早取得可能有用，也可能不是该队伍的当务之急；本包不把取得时间直接换算为强度。普通新增可以选低环，替换可以选高环，也可以不用当级替换；12、14、16 级没有新普通位置。

后来获得独立赠予不追溯退还原先花过的普通学习位置。这三条是明确的**初始成长分支**，不是把现有角色临时改造成另一条历史。真正获知新情报后，诗人仍要等真实升级窗口；仅短休、长休、恢复法术位或队友提出建议，都不能免费换表。现有封装没有动态升级 API。

## 证据及其限度

[community-evidence.json](community-evidence.json) 保存链接、发布／更新／访问日期、资料类型、支持点及缺口。访问日为 2026-12-11，完整抓取仅留私下研究快照；公开文件不复制整页。

- [二月魔法奥秘偏好讨论](https://www.reddit.com/r/onednd/comments/1qt6u6d/tell_me_your_favorite_magical_secrets_for_bard/)提供低环防护、恢复与高环控制的不同意见，并明确提到队友已经提供治疗祷言时可改变优先级。帖子还含未核规则主张，不能整帖当权限。
- [八月迷惑学院计划](https://www.reddit.com/r/onednd/comments/1vyzt41/help_with_glamour_bard_spells/)想同时取得三个普通魔法奥秘法术，回复指出十级只有新增一道加替换一道。它是未校验的计划，不是合法携带统计。
- [四月多职问答](https://www.reddit.com/r/onednd/comments/1seeuo7/help_with_magical_secrets/)说明补队伍缺项的考虑，但其 15 级诗人／3 级圣武士及特殊跨级背景不迁入本包。
- [RPGBOT 指南](https://rpgbot.net/2024-dnd/classes/bard/)支持研究升级替换与真实专长替代；同页仍有 Find Steed 等版本混用内容，规则以源文为准。指南更新时间不是样本日期。
- [D&D Beyond 的相反意见](https://www.dndbeyond.com/forums/class-forums/bard/205240-bards-no-longer-proficient-with-longswords-et-al?page=2)提醒原生诗人法术和高环也会占用位置。保留这项机会成本观察，不采其强弱结论或错误数量推导。

同帖评论不重复算独立人群样本；同一评论者也可能跨帖重复，五页不是五个独立人物样本。没有人物分母、完整可验证书单或通常携带率；所有 `populationProbability`／`populationWeightUsed` 保持空值。原 `familyWeight` 只为保存既有构筑身份和代价，不是本次社区推得的概率。开发候选与后续未参与选择的确认场景应分开，不把这几条路线穷举化。

[source-evidence.json](source-evidence.json) 锁定 46 个本地对象、4 份源文件，包括 XPHB 施法／魔法奥秘／Words of Creation、AU 专长、发行元数据和 39 道涉及法术的规范身份、环阶、时间、成分等。验证器逐对象比对已提交公共源；这些字段不等于法术效果授权。普通准备、额外始终准备、戏法和二十级固定赠予分别保存。这两道固定赠予的独立准备保留，其特性专属付款与双目标效果仍未在这条来源路径接通，不能称二十级完整人物已验收。

## 实际接线与验证入口

`request()` 只返回数据；`certify()` 必须再经过现行来源人物与 `bard_growth.select_base`；`build()` 用完整的逐级记录调用现有 party producer。没有自写付款账本、额外法术槽或免费原地换备。明确允许书目是必填参数；早于一般发行日的记录返回 `CandidateGap`，含义是本切片尚未认证其提前取得权限，不是断言合法早期取得不存在。

三条路线都以真实 Cold 来源建立 9／10／12／20 级入口，专长路线另核八级。统一的实体材料包只作为付款测试的明示初始物件，未证明模组已发放或已经购买；昂贵材料未凭空补齐。同一原 Actor 支付后经历真实短休／长休，已选列表不变。源码付款证明治疗祷言占用 600 秒、力场墙占用 6 秒并扣自己的对应法术位；**不证明治疗祷言已给目标短休、力场墙已拦住目标或反应已触发**。长时施法的逐回合 Magic 动作、专注与中断也未在本付款夹具中执行，不能把占用时段当成完整施法证明。缺少的目标效果不得记成职业零分。

```bash
taskset -c 13 env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p 'test_adventure_bard_selection.py' -v
taskset -c 13 env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -m strength.adventure.bard_selection --out /tmp/bard-selection-comparisons.json
```

本批实际通过 7 项新 Python 检查（包含三次真实 Cold 构建及共 12 项 Node），原 Bard 成长／付款 6 项回归也通过；生成对照另作字节复算。没有修改主工作文档、skill、原配置、权重、DPR 或正式成绩。其余职业、子职、起源、现场升级、真实队友分工和完整冒险日策略仍在本包范围之外。
