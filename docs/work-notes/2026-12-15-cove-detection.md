# 向导已经藏好了，能走过明亮的洞厅吗

[西门、厨房与海湾地图](2026-12-15-cove-routes.md) · [分批撤离](2026-12-15-shuttle.md) · [全部骰面](adventure-policy-evidence/cove-detection-20261215/faces.csv) · [条件对照](adventure-policy-evidence/cove-detection-20261215/conditions.csv)

## 上次的样本遗漏了谁

我们选取能走到后段的开场来比较龙巢接应。向导的隐匿加值是 +7。上次两套量距各用相同的 1,024 个开场，第一次隐匿的原始骰都至少为 10，总值最低 17。哪怕这一路上的普通守卫都能听见，单看被动察觉，最高的宝库刺客也只有 16。

所以那组数据能回答给定开场下的撤离问题，却缺少两类人。有人没过躲藏所需的 DC 15。另有人刚好达到 15 或 16，起初藏好了，后来仍可能被发现。不能把在后段测得的结果直接套到所有开场。

## 先把隐匿本身算清楚

下表枚举 d20 的每一面。先假定能在安全位置合法[躲藏](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#HideAction)。选定一条路线的同一次隐匿只掷一次。只有明确知道没有藏好，仍有时间、位置安全时才能重试。第一次成功就走。离开以后，不准通过骰面猜测某个守卫会不会发现。

| 设定的观察条件 | 只有一次机会 | 允许重试一次已知失败 | 旧样本内的条件值 |
| --- | ---: | ---: | ---: |
| 守卫没有能察觉他的渠道 | 65% | 87.75% | 100% |
| B1 和 B2 可察觉，最高被动察觉 15 | 60% | 81% | 100% |
| B6 也能察觉，最高升到 16 | 55% | 74.25% | 100% |
| 同上，另有线索让刺客主动搜索一次 | 41.25% | 约 55.69% | 约 74.59% |
| 实际已经被认出 | 0% | 0% | 0% |

数字表示成功藏好且在相应条件下仍未被发现的比例。第一行不含尝试失败后靠别的办法过去的人。已知首次藏好的人里，单按第三行计算，仍有 2/13 会被发现。第四行额外给刺客一次有依据的感知（察觉）检定，+6 对抗同一隐匿总值。只有事件触发才考虑这种行动。重复走过几格不让同一名旁观者自动多掷几回。遇敌后仍可换办法，表内没有计算开锁、战斗、取物或交付成功率。

## 哪些条件来自原文

[原章第 134 至 136 页](https://www.dndbeyond.com/sources/dnd/drde/chapter-7-before-the-storm)给 B1 至 B6 明亮光照。B1 的鹦鹉发现来人会惊动 B2。B2 的海盗在谈论袭击，船长在码头，B6 有人唱歌。有人在做别的事，不足以认定所有观察者在每个时刻都有劣势。海盗一旦发现角色会呼叫附近的同伴并开战。

[躲藏规则](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#Hiding)让主持人判断环境是否合适。[被动察觉](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#PassivePerception)可以用来判断没有主动搜索的观察者能否察觉。对于已经成功躲藏的人，[英文玩家讨论](https://www.reddit.com/r/onednd/comments/1mh815g/cover_line_of_sight_hiding_and_the_invisible/)中对离开掩护后怎样被发现有不同理解。[官方答疑](https://www.dndbeyond.com/sources/dnd/sae/sage-advice-compendium)明确处理了被盲视等特殊感官看见的情形。B12 能看见目标时可用这个判据，普通守卫经过短暂视线空隙时仍须交代现场发生了什么。

**接下来影响最大的判断**是普通守卫何时已经看清角色。建议先分开完全遮挡、短暂经过或守卫分神、持续处于明亮开阔地三种条件。逐格查实际有没有观察渠道，查清能否在两处掩护之间经过。主动搜索须说明依据和时间。保留严格和宽松处理的对照，不能用上表代替整个场景，也不能通过哪一组得分合意来挑条件。

## 复算

[枚举程序](../../strength/adventure/cove_detection.py)从原请求取开场，独立重建每个首骰。两种量距共用骰面，不把两组加起来当成两倍样本量。

```bash
python -B -m strength.adventure.cove_detection
python -B -m unittest discover -s tests -p 'test_adventure_cove_detection.py'
```
