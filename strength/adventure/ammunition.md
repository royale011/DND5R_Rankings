# 普通箭支：唯一库存中的数量付款

本模块只把本人现有、单位已明确的普通箭支从可用库存扣除。它不授予武器熟练、持弓/装填能力、主动作、攻击次数、射程、视线、目标资格、命中、伤害或武器精通；也没有普通物品效果、治疗包次数、充能或 RMI 权限。

`ammunition.py` 固定 XPHB 弹药属性、单支箭、20支包装、短弓和治疗包五个源对象。规则是每次攻击消耗一枚所需弹药，取弹药属于攻击本身；单手武器装填需要空手。短弓的双手与其他攻击条件仍由真实场景检查，不借数量接口代付动作。

## 物件与身份

沿用 `createCastingInventory` 的同一 stock；Session 只调度动作及持有人位置，不另登记同一箭堆为 Session entity。不通过 `bindRmiInventory`，不直接取得可修改物件引用。绑定必须是原始 `Actor`、原 IO facade、同一个已绑定 Session 和当前真实时钟。

明确的初始例子：

```js
{id:'rogue-arrows', kind:'plain', uid:'Arrows (20)|XPHB',
 quantity:20, quantityUnit:'Arrow|XPHB', holder:'rogue', held:false,
 sourceRef:actualInitialAcquisitionRef}
```

这里是**一包共20支**，`quantity` 每单位一支，不是20包。`Arrow|XPHB` 单支 UID 也支持同样的单位；不改写原包装 UID、初始来源或取得历史。`quantityUnit` 缺失/冲突属于 gap，不能猜成一包20倍。箭具另有自己的物件；此补丁不伪造箭具容纳关系或凭其存在增补弹药。

唯一库存的初始物件入口仍只接正数量；明确无箭可不登记箭堆。实际耗尽后保留零余额的历史实例和支出收据，可用投影显示0。零余额实例的 `alive=false/readyStockExhausted=true` 表示没有可从该库存取出的箭，不证明射出的箭都已永久毁坏。

## 私有接口

```js
const arrows = bindArrowAmmunition({inventory:inventory.forActor(id), actor, session, catalog});
const visible = arrows.view();
const q = arrows.quote({itemId:'rogue-arrows', quantity:1});
if (q.status === 'quoted') {
  const paid = arrows.commit(q.ticket);
  // 只有 paid.status === 'paid' 才提交已纯核验的本次动作并开始攻击骰。
}
```

服务、票和 `commit` 只留在裁判/场景适配器，不给控制器。控制器只接本人当前可见投影或源场景已有候选。`view()` 的 `quantity=0` 是普通箭的已知资源不足；它不排除未实现的魔法弹药/特殊替代。

若 `view()` 或 `quote()` 返回 `gap`，消费者必须把该未绑定单位/来源作为缺口保留，不能把缺失的 quantity 字段折算成0或静默当作没有箭。

- `quote` 只生成内存身份票，不预留、扣量、推进时间或修改 Actor。必须是正安全整数；不足返回普通 `unavailable`，无单位/不适用物件为 `gap`，非法数量为 `invalid`。
- 票同时锁定真实时钟、唯一库存 revision、原 IO 的当前 version。转手、扣量、任何改变该版本的 Actor/库存事件或时钟推进后，旧票不得使用。复制/序列化票、付款收据、他人的票均无权付款。
- `commit` 的所有正常拒绝都在变更前，返回 `rejected`。成功只扣真实箭量并记录一次 `quantity-expended`；重复票不再付款。相同版本重复报价不生成额外余额。
- 堆仍须在本人身上。别人在触及内持有、地面上可见或先前曾拥有均不够；先完成真实交接/拾取，接收者才能新报价。不能在查询时替人拿箭。
- 通用内部 `bindQuantityInventory` 仅处理声明来源的普通离散单位，不暴露 stock，不处理 `material`、`rmi-item`、法术书或其他资源。公开的源包装只登记普通箭；`Healer's Kit.quantity` 不是其十次 `uses`。

场景的合法主动作与目标必须先纯核验，再在同一同步步骤内新报价和扣箭；只有付款成功才提交已经核验、此时不会再次失败的动作记录并掷骰。不要先花主动作再查余额，也不要在扣箭修改库存版本后拿旧主动作/法术票重新提交。若消费者自身动作事务仍可能失败，应先闭合该事务，不能用资源收据掩盖动作失败。该模块没有替任意外部回调做回滚的承诺。

0箭不是执行异常；正常候选应可见地缺少该攻击路线，实际解析若资源已被别处用完也应正常拒绝/重规划，不把它包装成模型 fault。错误的跨 Actor/Session 库存绑定则是集成错误，必须拒绝。

## 射出与回收

XPHB 弹药属性明确：战后可以花 **1分钟**搜索，取回该战使用弹药的**一半，向下取整**；其余丢失。当前仅接射出时的可用库存扣量，没有认定任何回收动作已经完成。

每次成功付款保留 actor/item/unit、数量、付款时刻、发射者所在区、前后余额和版本、来源以及唯一收据ID。场景应把收据关联到真实攻击及本场战斗，以供未来回收绑定；originZone不是箭的最终落点。`recovery.status='unbound'` 明确后续缺口；不能凭等待60秒、长休或重新打开场景自动回箭，也不能把尚未实现回收说成 RAW 永久销毁或据此封顶角色能力。

## 已验证边界与范围

冷构建使用真实 Rogue1、Warlock1、Wizard1，沿原 Party、IO、Session 和库存。检验正常扣量/耗尽、真实交接、旧票、非法/不足原子拒绝、查询纯度、其他法术 IO 与真实 Tome 相容；测试用的 `test:quantity-consumer` 只是 Session 资源消费者，不代表已实现短弓攻击或目标效果。实际3A需自行完成武器、双手、主动作及攻击骰连接。

基线是 custody v1 与独立 voice v1 的干净叠加。旧冻结包不变；盾牌的装备/固定语义建议另交 Root，不夹入本次箭支补丁。
