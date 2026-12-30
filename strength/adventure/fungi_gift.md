# 1B 菌洞：清障、收礼与过夜

[当前结算](fungi_goals.mjs)按安全抵达岩口 35%、清障排烟 32.5%、菌民实际赠礼 32.5% 核对。以同一事件中的赠予者、接收人和物品易手为证。此后交给 Tarak 不会抹去收礼记录，返程用时、生命损失和用掉的资源单独统计。午夜限制只作压力对照。主评保留死亡豁免和稳定后的恢复，原作可选的茹娜拉救援另跑。[实测与未决情形](../../docs/work-notes/2026-12-18-seagrow.md)

新版保留原书路线。`blockage: 'book'` 是 B6 的一次有力敲击；`blockage: 'project'` 是题卡的两次普通施工。每次都要有能行动的队员在岩口五尺内，手持合用的武器或工具，并实际用掉当回合的主动作。第一次施工只留下进度；第二次才排烟、见光并孵化。本对照沿用原书的清障后果，不把两次施工写成原书规则。

原书只明确 Sinensa 次晨醒来时向在场的角色赠送 ruby morel。`gift: 'deferred'` 是另设条件：若当时没有合格收件人，Sinensa 在 B5 保留同一朵蘑菇，等能行动、有空手且没有在赶路或忙于其他活动的角色当面接取。到达和收礼分别结算；恰在黎明走完路的人先错过苏醒事件，之后才可接取。睡着不会自动醒来，正在轻度休息时能否接取仍待裁定；礼物不会因此消失。到 Tarak 处是另一笔实际交接，不补记已经错过的午夜交货窗口。

`longRest: 'unavailable'` 表示此项目条件没有可用的长休机会，不是说原书禁止长休，也不禁止已经核准的短休。等时间不恢复资源。可休路线仍须完成实际休息才恢复，并单独处理烟害。黎明检查另记步道是否淹没，以及此时已经完成并应用的长休；既不代替恢复，也不代替收礼。

**原文核对**（完整 SHA-256 由 `fungi_edition.py` 逐对象校验）：`adventure/adventure-dosi.json` 的 `/adventureData/0/data/2/entries/3/entries/6/entries/7/entries/4`（晶体）、`/adventureData/0/data/2/entries/4`（赠礼）、`/adventureData/0/data/2/entries/3/entries/4`（潮汐）、`/adventureData/0/data/2/entries/2`（烟害）；XPHB `variantrules.json#/variantrule/147`（长休）、`conditionsdiseases.json#/condition/29`（昏迷）。项目条件在 `fungi-binding.json` 的 `projectRefs` 单列，不冒充书文。高水位的其他路线、倒地搬运、其他清障方式和后续酿制仍不在本次验证范围；不产生榜单成绩。
