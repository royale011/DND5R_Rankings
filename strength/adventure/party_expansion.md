# XPHB 队伍扩展 v1

`party_expansion.subjects()` 只列新增的 10 个子职，不改变原有 29 个身份的登记：Fighter 的 Battle Master、Champion；Rogue 的 Assassin、Soulknife、Thief；Barbarian 的 Berserker、World Tree、Zealot；Monk 的 Mercy、Open Hand。基础 Fighter、Rogue 可作队友；原登记身份若要入队，仍须通过原版选卡与授权。

`party_expansion.build(work, picks)` 接受 `身份:等级:窗口:装备:构筑族:备选`，等级限 3、7、11、17；须明确选择至少一个新增身份。选择不存在、印本或来源校验不符时拒绝构建，不回退到基础职业。产物单独按内容寻址，保留冷源构筑及选择坐标、权重、印本指针和已取得特性（含嵌套特性）。Node 入口是产物中的 `adventure/party_source.mjs`，沿用 `openParty` 接口。

**范围。** 新增席位只提供原生角色、常规步行和 Study 所用的现有角色数据，可作为实际行动方参与交接。新增席位不开放施法、休息恢复或特性专用动作；例如战技、卓越运动员的触发效果、灵能、快手、狂暴及树径效果、专注点与慈悲之手都不结算。特性列在来源清单与缺口里，不当作已实现或规则禁止。通用检定读取原生数值，不重建完整的熟练、专精或装备习得过程。原登记席位的交易权限不变。

## 同队重放签署件递送

```python
from pathlib import Path
from strength.adventure import party_expansion

out, recipe = party_expansion.build_courier(
    Path('/tmp/courier'), 7,
    ['Fighter/Battle Master/XPHB', 'Rogue/Soulknife/XPHB', 'Bard'],
)
# Node：node <out>/matched_party.mjs 'Rogue/Soulknife/XPHB' 55111 1
```

重放包与合并队伍包并列，`recipe['parent']` 指向后者。每次重放仅启动指定主角，以及基础 Fighter 保管员、基础 Rogue 接收员；不会把合并包内所有角色放进同一次事件。Study 路线扣除一张纸；只有原签署件实际移交接收员才算达成。测试在公开快照 `4e48da25` 上用 Node 打开全部新增席位并重放递送，核对纸张扣除、保管权转移，以及 Bard 对照的法术位支付。递送结果不计入冒险日或榜单。
