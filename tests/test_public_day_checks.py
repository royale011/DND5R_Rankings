"""Exercise the independent reader with truncated careers, split layouts and alternate settings."""
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Record
import unittest

from strength.reviews.day_checks import Observations, check_tables, read_levels


class PublicDayTests(unittest.TestCase):
    def test_per_level_source_checks_covered_levels_slots_and_absolute_weights(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / 'sample.sqlite3'
            s = Record(id=3, key='case', identity_key='case', level_limit=5)
            scores = {}
            with closing(sqlite3.connect(p)) as db:
                db.executescript('CREATE TABLE coordinate(layout,term_id,group_id,slot,default_weight);'
                                 'CREATE TABLE level_basis(subject,level,environment,team,layout,values_f64le);')
                weights = (.05, .15, .1, .125, .075)
                for layout, first in [(1, 0), (2, 0), (3, 5)]:
                    # Reverse the slots on alternate levels. A scorer reading by position would be wrong.
                    db.executemany("INSERT INTO coordinate VALUES(?,?,'days',?,?)",
                                   [(layout, f'day.{first+i}', 4-i if layout == 2 else i, weights[i]) for i in range(5)])
                for lv in range(1, 6):
                    layout = 3 if lv == 5 else 1 + lv % 2
                    for env in (0, 1):
                        for team in (0, 1):
                            v = [100 * env + 4 * team + lv + i for i in range(5)]
                            buf = struct.pack('<5d', *(v[::-1] if layout == 2 else v))
                            db.execute('INSERT INTO level_basis VALUES(3,?,?,?,?,?)', (lv,env,team,layout,buf))
                db.commit()
                for t, lvmean, n in [(1, 2.5, 4), (2, 5, 1)]:
                    ends = [Record(environment=env, contributions={
                        'days': sum(w * (100 * j + 2 + lvmean + i) for i, w in enumerate(weights))
                    }) for j, env in enumerate(('standard','setting'))]
                    scores[s.key,t] = Record(levels=n,primary=ends[1],alternate=ends[0])
                bank = Record(path=p, subjects={3:s})
                checked = read_levels(bank,scores,{'case'})
                self.assertEqual(checked[s.key,1,'standard'].levels,(1,2,3,4))
                self.assertEqual(checked[s.key,1,'standard'].mixed,(2.5,3.5,4.5,5.5,6.5))
                self.assertEqual(checked[s.key,2,'setting'].average,(107,108,109,110,111))
                # A fabricated tier-level aggregate cannot cover for a missing physical observation.
                db.execute('DELETE FROM level_basis WHERE level=3 AND environment=0 AND team=1')
                db.commit()
                with self.assertRaisesRegex(ValueError, 'unmeasured levels'):
                    read_levels(bank,scores,{'case'})

    def test_verify_markup_against_both_teams_an_alternate_shelf_and_partial_level(self):
        k = 'U'; v = 'U linked'; t = 2
        r = Record(tier=t,subject=Record(key=k),primary=Record(environment='setting'),alternate=Record(environment='standard'))
        peer = Record(key=v,shelf='related')
        others=[(peer,{(v,t):Record(primary=Record(environment='standard'))})]
        vals = {
            (k,t,'setting'):Observations((5,),(-1,0,2,.001,4),(3,0,0,-.001,6)),
            (k,t,'standard'):Observations((5,),(2,3,4,5,6),(0,1,2,3,4)),
            (v,t,'standard'):Observations((5,),(-2,0,4,3,9),(-4,0,4,3,9)),
        }
        names = {(2,tag):'任务'+tag for tag in 'ABCDE'}
        body='''<!-- adventure_days:start -->
### 五个冒险日的表现

主评采用设定加权环境。

<details>
<summary>T2（5 级）｜若队伍换入固定诗人，守门时这个席位的收益会上升。</summary>

| 标准题卡 | 混合队 | 固定诗人队 | 两队平均 | 标准环境平均 | 关联书目平均（标准） |
| --- | --- | --- | --- | --- | --- |
| 2A　任务A | -1.00 | +3.00 | +1.00 | +1.00 | -3.00 |
| 2B　任务B | 0.00 | 0.00 | 0.00 | +2.00 | 0.00 |
| 2C　任务C | +2.00 | 0.00 | +1.00 | +3.00 | +4.00 |
| 2D　任务D | +0.0010 | -0.0010 | 0.00 | +4.00 | +3.00 |
| 2E　任务E | +4.00 | +6.00 | +5.00 | +5.00 | +9.00 |

</details>
<!-- adventure_days:end -->'''
        def check(draft):
            return check_tables(draft,[r],others,vals,names)
        self.assertEqual(check(body),dict(stages=1,day_rows=5,displayed_margins=25,
                                         alternate_environment_stages=1,alternate_route_stages=1))
        for draft in [
            body.replace('5 级','5–10 级'),
            body.replace('2E　任务E','2A　任务A'),
            body.replace('主评采用设定加权环境','主评采用标准环境'),
            body.replace('关联书目平均（标准）','关联书目平均（设定加权）'),
            body.replace('| -1.00 | +3.00 | +1.00','| -1.00 | +3.00 | +0.10'),
            body.replace('+0.0010 | -0.0010','0.00 | 0.00'),
            body.replace(' 2C　任务C | +2.00 | 0.00',' 2C　任务C | 0.00 | +2.00'),
            body.replace('若队伍换入固定诗人，守门时这个席位的收益会上升。','+3.00 个百分点'),
            body.replace('<details>','```html\n<details>').replace('</details>','</details>\n```'),
            body.replace('</details>', '</details>\n\n| 3A　虚设的阶段 | +3.00 |'),
        ]:
            with self.subTest(draft=draft), self.assertRaises(ValueError):check(draft)

    def test_alternate_cannot_be_omitted_if_only_one_day_differs(self):
        s=Record(tier=1,subject=Record(key='test'),primary=Record(environment='standard'),alternate=Record(environment='setting'))
        base=Observations((1,2,3,4),(2,4,6,8,10),(4,6,8,10,12))
        delta=Observations(base.levels,(2,6,4,8,10),(4,6,8,10,12))
        names = {(1,t):t for t in 'ABCDE'}
        vals={('test',1,'standard'):base,('test',1,'setting'):base}
        body='\n'.join(['<!-- adventure_days:start -->','### 五个冒险日的表现','主评采用标准环境。',
            '<details>','<summary>T1（1–4 级）｜这组对照下把人放进固定诗人队仍能交付。</summary>',
            '| 标准题卡 | 混合队 | 固定诗人队 | 两队平均 |','| --- | --- | --- | --- |',
            *(f'| 1{k}　{k} | +{2+2*i}.00 | +{4+2*i}.00 | +{3+2*i}.00 |' for i,k in enumerate('ABCDE')),
            '</details>','<!-- adventure_days:end -->'])
        self.assertEqual(check_tables(body,[s],[],vals,names)['alternate_environment_stages'],0)
        vals['test',1,'setting']=delta
        with self.assertRaisesRegex(ValueError,'column scope'):
            check_tables(body,[s],[],vals,names)


if __name__ == '__main__':
    unittest.main()
