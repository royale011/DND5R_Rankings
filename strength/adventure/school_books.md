# 从九个法师子职的旧卡追到入书记录

[按等级查普通准备名额](../../docs/work-notes/adventure-policy-evidence/school-books-20261213/positions.csv) · [配置权重和换备对照](../../docs/work-notes/adventure-policy-evidence/school-books-20261213/capacity.csv) · [统计](../../docs/work-notes/adventure-policy-evidence/school-books-20261213/report.json) · [逐级书目与原文位置](../../docs/work-notes/adventure-policy-evidence/school-books-20261213/books.json) · [逐份配置](../../docs/work-notes/adventure-policy-evidence/school-books-20261213/options.jsonl)

## 这批卡有什么不同

同属法师，项目早期使用了几种不同的人物生成程序。九个官方子职使用 [Subject](../../docs/work-notes/official-subclass-trial/actor.py) 和[原日程的人物转换](../../docs/work-notes/tier-adventure-days/trial/inputs.py)。另一套出版物的七栏记录没有经过这条路。本轮直接核对该子职每一级实际生成的书目和准备列表，再与原来未归因的名称取交集。

核查范围是原来的 `same` 书架、开场时点、初始装备和 `paid=False`。成长中花专长机会的分支照原样保留。1、2 级的子职名称只用来指明成长路线，还没得到 3 级的学派能力。每条路线保留混合卡和侦察卡。相同配置由多条成长历史生成时，只采纳所有实际历史都能确认的部分。

## 怎样复算

先用[原有流程](field_challenges.md#复跑)生成 `$work/sources`、`$work/known`、`$work/feat`、`$work/pact`、`$root/bound` 和 `$root/purchases`。在项目根目录启动一个独立 Python 进程，关闭外部调试器。下例把结果写入一个新目录。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONHASHSEED=1
python -B -m strength.adventure.school_receipts \
  --cards "$root/bound" --purchases "$root/purchases" \
  --course "$work" --census "$work/sources" --out "$root/school-books"
python -B -m strength.adventure.school_capacity --cards "$root/bound"
python -B -m unittest discover -s tests -p 'test_adventure_school_*.py' -v
```

1. 先重放[上次的专长核对](field_receipts.py)，确认待查总数、每个法术的次数、每份配置的来源指纹与原来的记录相符。按身份、等级、配置组和分支对应，排除以前已经核到的名称。
2. [入书核查](school_growth.py)在原函数实际分配学派名额后和普通名额后各读一次书目。逐级和原程序在该等级单独给出的结果核对。普通名额为初始六道，之后每级两道。八个学派在 3 级各获两道至多二环的本学派法术，以后每次获得更高环阶的法术位再获一道。剑咏者没有这些学派赠送名额。
3. 侦察卡在 2 级把羽落术的位置用于银光锐语。该分支同时核对原选项、转换后的普通准备、法术印本和法师表资格。始终准备的来源另查破法者、法术精通、招牌法术和已支付的塑能专家。法术精通的两道法术须在取得时已经入书，环阶分别为一和二，施法时间均为一个动作。
4. [逐卡复核](school_receipts.py)核对历史卡、实际消耗的专长机会、当级法术位和普通准备上限。若始终准备与普通准备重合，只把重合的普通位置列为待选。即使后来始终准备了火球术，早先用于入书的选择也不退还。
5. 查看 `options.jsonl` 中的 `histories`。每条历史的 `journal` 对应 `books.json` 里的一条书目。`ordinary` 只列已经确认、确实占普通名额的法术。`possibleInBook` 列出有空位时书中剩余的备选。它没有替玩家决定选哪一道。

## 空位和当场能施法要分开

《玩家手册》2024 第 235 页规定，始终准备的法术不占可调整列表的名额。项目在 445 份配置里发现 748 个这种重复占用。这个数字按不同身份、等级和配置计数。同一个角色升级前后保留同一法术，可以留下多条记录。没有把它们相加当成一个角色的名额，也没有据此推断实际玩家的选取频率。

接入日程时，先看开场准备是否有记录。决定新选法术时保留当时已知的信息，再看之后有没有完成合法的休息。5 级起的记忆法术只允许在一次短休结束时从书中替换一道，不能趁机补齐整张列表。未记录的选择保留分支，不能按事后碰到的门锁直接补上敲击术。持书、施法条件、免费次数、法术位和实际效果仍由执行程序另核。

## 书里有，出门时有准备吗

[按配置比重复查](school_capacity.py)逐份从已签的原始人物取出权重，核对书目和实际普通准备。只在同级、同一子职之内加权，保留精确分数。当前每组只有一个可执行选项。若以后出现同组多个选项且没给取舍规则，程序会停下来报告。

以敲击术为例，表中列了三件事。

- **已备**看原开场记录。
- **可用普通空位预选**假定角色在合法准备时点决定选它，核对书里有没有、还剩几个普通名额。没有替角色把后来见到的锁写进出发前的知识。
- **可在短休替换一道**假定本人完成短休、能读到自己的法术书，且愿意放弃一道已准备的普通法术。按实际法师等级和可替换列表检查。不因此发放法术位或保证有机会休息。

后两列可以同时成立。它们只能说明在什么条件下能作这个选择，不能相加，也不能推断施法或玩家携带的概率。读取表格时将分数列按文本导入，例如 `71/200` 表示 35.5%。
