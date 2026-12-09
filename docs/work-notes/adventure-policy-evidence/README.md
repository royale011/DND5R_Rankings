# 冒险日开发证据

这里的来源普查检查“能否生成并追溯角色的资源权限”，不测职业强度，也不证明法术或特性的所有效果已实现。`source_complete` 与 `ranking_eligible` 均为 false。

[source-census-cases.csv](source-census-cases.csv) 保留两次运行的逐身份、逐等级状态、构筑选项缺口数量及输入／输出指纹。[source-census-summary.json](source-census-summary.json) 保存运行范围、索引、实际来源文件和报告指纹。缺口数量按构筑选项累计，不能当成不同规则问题的数量。

第一次检查为 559 个身份 × 4 个代表等级，共 2236 例；其中 48 例超过出版物职业上限，另列不适用。其余 2188 例中，172 个神圣奇术病例遇到同一种映射解析错误。修复后只对这些 172 例做第二次复查，均生成了来源投影。两次运行分别保存，不将它们伪称为一次全新全量执行，也不把仍存在的部分适配标为完整。

复现入口是 `python -m strength.adventure.source_census`，参数见[新版说明](../../../strength/adventure/README.md)。后续工具在派发前排除未出版等级。逐例解析错误、权限缺口与完整任务的实际失败是三种不同结果，不能互相代填。
