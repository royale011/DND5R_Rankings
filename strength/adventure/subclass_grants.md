# 子职赠法和普通准备怎样分开

`party_edition` 的 `--subclass-registry` 开关多接入十二个 XPHB 子职。生成时按完整出版身份和等级检查。下面的示例让光明领域牧师和一名防护学派法师共用同一份规则和场景时钟。

```bash
python -B -m strength.adventure.party_edition --work /tmp/subclass-party --subclass-registry \
  --pick 'Cleric/Light Domain/XPHB:5:0:0:0:0' --pick Wizard/Abjurer/XPHB:10:0:0:0:0
python -B -m unittest discover -s tests -p test_adventure_subclass_grants.py -v
```

| 职业 | 新增身份（均为 XPHB） | 要核对什么 |
|---|---|---|
| 牧师 | Light Domain、Trickery Domain、War Domain | 领域法术到了规定等级才加入。光明领域五级能用火球术，四级不会提前得到它。换下一个普通准备也不会丢掉领域赠法。 |
| 魔契师 | Archfey Patron、Celestial Patron、Great Old One Patron | 回生术在适用构筑上还要付法术位和钻石。短休能恢复契约法术位，已经用掉的钻石不会回来。 |
| 法师 | Abjurer、Diviner、Illusionist | 书里确实有的法术，才可能在允许的短休窗口换入。学派名本身不能补全书目。 |
| 术士 | Aberrant Sorcery、Clockwork Sorcery、Draconic Sorcery | 子职的始终准备与普通习得分开。长休不会产生普通法术重选机会。 |

`subclass_grants.py` 固定职业文件指纹，逐项对照特性解锁等级、源文表格和对应法术印本。`subclass_casting.py` 再与这个人物实际选定的构筑核对。`party_edition.py` 最后检查施法者、法术位、材料及休息记录。可用既有的四个子职仍有独立入口。

核准一项赠法并不代表它的每种使用方式都已实现。例如 Spell Breaker、Third Eye、Improved Illusions 仍有单独的缺口。未经核对的身份、印本或重复位置不能借相似名称进入。检查保留原本构筑和权重，结果不进入排名。
