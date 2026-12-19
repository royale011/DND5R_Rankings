# 松持物掉落与固定护甲历史

本模块补两处库存边界：已确认失去意识后的松持物掉落，以及每名人物自己的普通护甲历史。库存仍是同一份 `createCastingInventory`，人物仍是原 Actor，位置仍由同一个 Session 管理。没有新增第二份 holder／物品表，也不把库存道具再登记成 Session entity；既有 `evidenceIdentity` 桥保持原样。

`custody_events.py` 固定八个 XPHB 来源对象：Unconscious、Incapacitated、Exhaustion、0HP、Dead、Shield、盾牌穿脱时间及 Mage Armor。派生发行通过 `install(work, baseEdition)` 安装来源与 JS 接口，不改父发行或生成旧 Actor 原文。

## Authority 接口

`bindAutomaticDrops({inventory, actor, session, catalog, physicalState, unconsciousState})` 返回只有 `apply()` 的私有能力。`inventory` 必须是该 Actor 的原 `forActor` 视图，且库存已绑定传入的实际 Session；原 IO 必须确实登记在该 Session。复制的视图、同名的另一 Actor、伪 Session 均不通过。返回能力和两个 provider 只交场景裁判代码，不能交玩家／策略控制器。

`apply()` 不接受参数。不能在玩家 action、消息或 JSON 中传 `unconscious:true`／`certified:true` 来制造掉落。它只读取实际 Actor 的 HP、dead、Exhaustion 和当前库存；无法解释的生命状态会返回 `gap`。正 HP 的单纯 Incapacitated 不是 Unconscious。原文的普通非致死 0HP、正 HP 的已认证 Unconscious，以及真实死亡分别处理；死亡释放松持物还依赖下述明确物理条件，不把盾牌、绑缚物或所有尸体都默认为松手。

两个 provider 都接收库存构造的只读上下文，内含原 `actor`、原 `session`、`actorId`、当前 `at`、实际 `zone`、登记的 `hands`，以及当前所有存活 `held` 物件的只读描述。它们必须只读：不能推进时间、改变人物／库存或执行条件效果。生命、失能标记、身份、位置及库存 revision 在评估前后重验。这里核原 IO 的登记身份，不调用施法报价或把语音／法术权限当成掉物前提。

### `unconsciousState(context)`

返回 `{actor, session, at, sourceRef, status}`。前三项必须是当前原对象及同一时刻，不能用序列化复制品或旧快照；`sourceRef` 指向场景已经取得的实际条件证据。`status` 只允许：

| 值 | 含义 |
| --- | --- |
| `active` | 该实际人物当前有来源明确的 Unconscious，provider 已核其持续状态；不是只看 Incapacitated |
| `inactive` | 条件 authority 确认没有这项额外 Unconscious；普通 0HP 的规则仍单独核 |
| `unknown` | 原因／持续状态不清，返回 Gap，不给掉落权限 |

正 HP 的掉落必须有 `active`。普通 0HP 在已知无相应例外时直接按原文处理，不需要再伪造一次法术或条件施加。若有真实“0HP 仍清醒”例外，须由 `physicalState` 说明，并继续核是否另有独立 Unconscious。这个接口不施加或解除条件，不设置 Prone、不判断治疗、苏醒或死亡豁免；这些仍由原场景／来源执行器负责。

### `physicalState(context)`

返回当前原 `{actor, session, at, sourceRef}` 和下列字段。它是场景的真实物理状态提供者，不是玩家自报清单。

| 字段 | 当前支持的含义／来源要求 |
| --- | --- |
| `size` | 当前真实体型，使用 `T/S/M/L/H/G`；未知或尚未核清的形态返回 Gap |
| `hands` | 当前手／持握模型的手数，须与本库存登记一致；变形新增手、合并装备等不能只改一边 |
| `holdingModel` | 本批仅 `separate-items`：所列物件是独立保管的在手实体，未并入形态或容器 |
| `dropExceptions` | 仅 `none` 表示已核本事件没有额外掉落例外；未知绑缚、附着、诅咒或特殊持握规则为 Gap |
| `zeroHpResponse` | 仅在需要由 0HP 推断意识时使用：`unconscious` 表示普通非致死 0HP 原则；`conscious-exception` 需要真实例外来源；`unknown` 不可据此推断。已有独立 `active` Unconscious 不再加这一重复前提 |
| `zeroHpSourceRef` | 该原则／例外的实际来源。不是声明一个字符串就获得例外；认证职责属于私有 provider |
| `deathGrip` | 死亡路径要求明确物理条件 `releases-loose-items`；未核尸体仍抓握、附着或其他形态则 Gap。活着的已认证 Unconscious 不需要先判定尸体状态 |
| `held` | 必须逐件覆盖上下文中**完整的实际存活 held 集合**，ID 唯一，不多也不少 |

每个 `held` 条目为 `{id, mode, sourceRef, shieldEquipped?, retention?}`。`mode='loose'` 证明该物只是松持；`mode='equipped-shield'` 只接受实际库存标记为盾的物件。任何盾都还必须给出经核的当前 `shieldEquipped`，并与 mode 一致。`shieldEquipped:false` 是明确未装备、仅在手搬拿的盾；不是让装备盾免费卸下。装备盾只有在场景另认证 `retention: secured-without-grip` 时才保留 holder／held：它已经固定，松手不使之脱落。这是具体物理条件，不是仅凭“已装备”或卸盾需要动作就推导所有盾都不会掉。只知已装备、尚不知是否固定时返回 Gap；已装备但无固定措施的自动脱落也需另接装备与AC的实际后果。本方法不执行 Utilize、don/doff 或 AC 变化。其他附着／装备状态不在本切片支持范围，不能伪装成盾保留。

所有 held 条目先完成分类，再一次改动掉落集合。一个未知盾、漏掉一个物件或未知体型会使整批返回 Gap，库存和 Tome 权限都不部分更新。条件认定之外已经独立生效的规则仍保留，例如创作者真实死亡先使其 Tome 消失；消失的书不再进入 held 集合或再次掉到地面。

## 返回与场景接线

成功返回 `status='dropped'`、`actorId`、`at`、`zone`、实际掉落 `ids`、保留装备盾 `retainedIds` 及出处／revision。物件变为 `holder:null, held:false, zone:实际人物区域`。这不是精确地面坐标：场景必须用返回的 IDs／zone 核对掉落点、空中下落、接住、地形危险等；应在人物位置已真实提交、损伤／条件已更新的事件处调用。不要用未来转移地段或玩家提供的位置代替。

正常清醒、单纯失能或已有明确清醒例外且无额外 Unconscious 返回 `unchanged`。未知条件／身体／例外／盾状态返回 `gap`，不改任何 held 物件。场景必须将 Gap 作为执行缺口处理；不能忽略结果，继续声称人物已经完整掉物或计分。重复调用不会重复掉落已经不在手的物件。

每件实际掉落仍走原 `notify('drop')`。Tome 离身因此撤销原独立准备／法器资格，RMI 保管 revision 与未完成抄录的物件连续性也继续沿原通知路径处理。这里不实现武器攻击权限、死亡／复活、完整条件系统或精确三维掉落；不会为演示修改人物 HP 或 AC。

## 普通护甲历史

`forActor(id).armorHistory(id)` 返回该人物自本库存构造以来的 `donCount:0` 与初始出处。另一个人物的造书、转手或材料消耗不增加它；调用时传另一个 ID 会拒绝。

零表示**本服务目前没有普通护甲穿／脱接口，因此没有发生这种受管事件**，不表示人物一生从未穿甲。普通护甲穿着由构造时的初始人物输入固定。拿起／递交道具不等于穿甲；未来一旦接入真实 don，必须逐次增加这个人物的实际次数，包括两次观察间穿后又脱的情况。外部机制若改变了真实穿甲状态，必须接入该 authority／计数或明确 Gap，不能继续假用零。

这让已真实施放的 Mage Armor 使用人物自己的护甲历史，避免把其他人的库存 revision 误当穿甲。它不实现新穿甲过程、不强改 AC；初始已穿甲时仍没有合法 Mage Armor 自施路径，实际未来穿甲未绑定仍是缺口。


盾的依据须区分版本和范围：[2025年PHB勘误](https://media.dndbeyond.com/compendium-images/errata/PHB-24/PHB-2024_v1.pdf)确认装备／卸下盾使用Utilize，但并未逐类规定失去意识后的物理固定情况。[设计师2018年答复的转载](https://www.sageadvice.eu/do-unconscious-characters-drop-their-shields/)只讨论已绑在手臂的盾，网页2026年转载日期不是新的5R裁定。当前[Unconscious正文](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#UnconsciousCondition)仍要求放下正在持握的物件；本切片因而把松持与有来源的固定状态分开，不把旧答复扩成所有盾的统一规则。
