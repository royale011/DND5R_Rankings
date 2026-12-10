# 法术更换规则目录 v1

入口为 catalog.json，核心85条与43条已读扩展分别列ID；source-records.json保存256处本地原文的位置与指纹，验证器按这些指纹读取现有资源库，不内嵌第二份原文，source-file-pins.json锁定33源文件、六gitlink及方法规范快照。rules-table.csv便于浏览。coverage.json是559身份的部分覆盖/unknown登记，不是559身份全部执行或评级。

在仓库根运行来源检查：

```sh
python strength/adventure/loadout_rules/validate.py --root .
```

运行24组声明/静态回归、17个独立边界和8个原反例的仓库入口：

```sh
python -m unittest discover -s tests -p 'test_adventure_loadout_rules.py' -v
```

验证器支持明确列出的XPHB/EFA核心数量模型、纯本职学习或免费Wizard入书的声明历史、来源窗口及若干起源/物品边界。其正例只证明所声明封闭范围内的规则约束，不是runtime authority，也没有核验真实Actor/IO付款、真实完成休息/等级增长或书本保管。调用者不能用一个JSON事件替代生产Session/RestAuthority；现人物的既有历史不能被重写。其他来源/书目/解释不在模型内时返回Unknown，不能把它当0分或标准职业规则。

v2统一将已绑定法术UID解析为源对象的规范Name|Source后，再比较名额、已有选择和Tome排除项；大小写差异不产生新法术。未绑定的其他印本仍Unknown，不按同名跨版合并。法表查询按明确注册的class-source组合，Artificer使用EFA；不支持的组合不能作为空法表返回。Ritual Caster的普通人物等级限定整数4..20，窗口的类级按已注册模型的实际封顶检查；失败不消费该声明窗口。

通用DeclaredWindowLedger仅计算核心85条中已实现的类级、人物等级和休息窗口。43条附录继续保存来源证据，其窗口尚无相应解释器时返回Unknown，包括旧版ASI条件与八小时研习等；不借同名职业推断。每日准备类的完整历史、Wizard普通准备历史和其他未实现历史模式也返回Unknown，不能用缺失的实现判为规则非法。Tome的关联职业不构成新增前提：已经声明取得真实特性的其他来源仍可检查同一休息末选择窗口。

已知生效字段和未知范围见review-summary.md、mapping-notes.md、implementation-gaps.md、origin-constraints.json。官方SAE卷轴边界单独保存于official-rulings.json；它只含合规短引文/指纹和释义，不伪装成完整网页快照。方法规范快照SHA为a0cede269f8dea5862a20b6d3fe3f81134ddc282cad455028b77ea5038f8440a。

此交付没有携带概率、职业预设扣分、目标排名或正式分。既有配置、共享实现、原始源文和旧发行均未改。首版源审使用FLOW CPU13；v2修订与复验使用FLOW CPU14，均线程池1；未调用模型API、未使用NERO-PC。公开SAE页面只读核验与Root的社区先验研究分开。

当前评审仍使用仓库现行skill；methodology中的规范是本包的证据快照。整合调整了仓库命令、原文装载及下述日期分类边界，原交付指纹保存在evidence/delivery-manifest.json；本包manifest记录整合后的实际成员。仓库测试入口另验证这些指纹，目录不会自行接入Actor付款或修改现有人物。

来源对象只在验证过程中从已经核验的原文件加载，公开目录不重复保存原文正文；既有源文件、256项定位和规则解释均保留。


原文索引记录的一般发行日期不能单独证明此前没有合法获取路径。共享目录尚未接入提前访问核验，因此这类输入返回Unknown，不判规则非法；书目明确不允许仍拒绝。XPHB的已核提前销售／数字访问条件可见[法师校准](../wizard_selection/README.md)，它也不自动赋予其他人物或桌面许可。原方法快照和旧交付指纹不重写，现行评审以当前skill为准。
