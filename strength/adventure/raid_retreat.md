# 1D：圣所后门的掩护撤离

这是单独选用的新版。它加载原 `raid_edition`，不改原执行包、题卡及正式成绩。人物、角色账本、时间、位置与任务成果继续记在同一个会话中。

```sh
bundle=$(python -m strength.adventure.raid_retreat_edition --work /tmp/raid-1d)
node --v8-pool-size=1 "$bundle/raid_retreat.mjs"
node --v8-pool-size=1 "$bundle/raid_retreat.mjs" '{"seed":1,"secondDelay":24,"patrolRearAt":30,"rearBlockAt":30,"garrisonLeavesAt":18}'
python -m unittest discover -s tests -p 'test_adventure_raid*.py'
```

在 Node 中，`player.next()` 推进到下一位能行动的角色；从 `player.view(id)` 选择声明，交给 `player.start(id, declaration)`，再用 `player.end(id)` 交出回合。`playGuardedRetreat` 只用角色现场所见和简报中的固定分工。`result()`、`session` 和实际人物对象留给裁判查证，不应传给玩家策略或用来跳过回合推进。

## 原书与项目条件

- [原书 Sanctuary](../../5etools-src/data/adventure/adventure-hotdq.json) 的指针为 `/adventureData/0/data/1/entries/8/entries/9`，规范化 SHA-256 为 `0e7522f893d22caf62dfa0d7fbe4dfee12babbffb9cbe08f4ad2c5fda584ce61`。A／B／C 队沿用印本人数和原版怪物。神父愿意合作；破门后，未被角色阻挡或攻击的狗头人优先杀平民；在外面关门顶住可以争取时间。怪物、2024 规则各对象的文件、指针和指纹见 [`raid_retreat_sources.json`](raid_retreat_sources.json)。
- **项目布置，不是原书时刻表：**两批各十人、后门到城门九十尺、通常第 24 秒破门、第 36 秒封路，第 180 秒截止。B 队只走已接近后门的一段；完整绕行在印本约需八分钟。D 队两名邪教徒是项目追加的封路队，只占后路交叉点。浓烟中的十五尺观察不等于近战够得到；视线不会把守军情况或远处封路报给尚未到场的人。
- 一轮六秒，各方按固定先攻依次行动；同轮动作可有同一时间戳，但先到的世界事件（如守军离开）先结算。疾走、闪避、撤离和攻击各用一个主动作；移动另花尺数。离开敌人近战范围前可能遭借机攻击；倒地会中断这一步。只有仍站在门槛且能行动的人能继续挡住正门。龙爪推开已顶住的后门是项目所设的动作与 DC 13 检定，不是印本规定。
- 神父有独立回合：角色请求并不等于开门或传令，他需要亲自行动。神父单独掷先攻、遇近身威胁转入侧室及传令后的避险路线均为项目条件，不另给他捏造战斗数据。两批从传令开始各自疾走；只有实际抵达城内才按幸存者实名登记。死者不随同批平民移动。破门并不取消随后仍能完成的后门救援。两批合计仍占 90%；消息只有在守军可收件时当面送达，才有 10%。

## 边界

没有可完成休息的窗口，不会在场景推进时恢复生命、法术位或生命骰。零生命值不等于死亡；原人物留在实际位置，在本人的回合依原生规则作死亡豁免。正生命值失能者仍可感知但不能说话、行动或继续挡门。本路线未接入其自主移动。未接入的既有持续效果会显式报缺口，不清除后假装正常结算。其余未接入内容包括法术、职业额外动作、武器与精通、擒抱搬运、直接说服平民、玩家借机攻击和全镇追击。局部成果不提供正式分数或高档资格。
