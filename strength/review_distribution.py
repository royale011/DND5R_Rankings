"""Select the public content-addressed objects needed for reviews, rankings and weight changes."""
from pathlib import Path
import json

from .formal_measures import FILES
from .release import SCORE_FILES,_object_path
from .storage import PUBLIC,atomic_bytes,checksum,current_release,write_json

def score_guide(root=PUBLIC):
    from tools.update_readme_toc import add_or_update_toc
    version=current_release(root).name;directory=root/'score-tables'/version
    if not (directory/'scores-manifest.json').exists() or not (directory/'分项/facets-manifest.json').exists():
        raise ValueError('Export the new edition and all facet tables before linking them')
    entries=[('本职总表','本职.csv'),*[(f'T{t} 的所有子职',f'T{t}-子职.csv') for t in range(1,5)],
             ('两种环境、书架、队伍与连续分','全部阶段与环境.csv'),('四组任务的权重影响力与去组试算','权重影响力.md'),('各组方差份额与换序明细','权重影响力.csv'),('正式综合档位与四种两批复核人数','综合档位分布.csv'),('分数直方图（每 5 分统计人数，与综合档位分开）','现行分段分布.csv'),('六项 DPR 的削血比例、显示档和条件见证','分项/六项DPR.csv'),
             ('十一项受控功能的实值及对照','分项/十一项受控能力.csv'),('收录范围和等级上限','收录范围.csv')]
    body=['# 当前公开分数和分项','','当前数值版本为 `'+version+'`。公开读者可查[所有同阶百分位](../../../docs/work-notes/overall-percentiles/清单/README.md)，或从[正式榜单](../../../Rankings/README.md)定位到每个分数的逐篇解释。','','## 分数与条件','']
    for title,name in entries:
        if not (directory/name).is_file():raise ValueError(('missing numerical output',name))
        body.append(f'- [{title}]({version}/{name})')
    body+=['','[两批复算与名次波动](../../../docs/work-notes/score-interpretation.md)列出两批得分、固定档、同批 P 与同批档，均不改变主档。','', '## 复现','','[综合表的文件校验]('+version+'/scores-manifest.json)和[分项文件校验]('+version+'/分项/facets-manifest.json)分别标出输入与输出。设计判断留在各篇，未进入综合数值。']
    atomic_bytes(directory.parent/'README.md',add_or_update_toc('\n'.join(body)+'\n').encode())


def select(root=PUBLIC):
    release=current_release(root);current=json.loads((release/'release.json').read_bytes())
    if not current['verification']['complete']:raise ValueError('An active signed release is required')
    portable={};keys=set()
    for pointer in sorted((root/'releases').glob('*/release.json')):
        doc=json.loads(pointer.read_bytes())
        if pointer.parent==release:
            required=set(FILES)|{'baseline.sqlite3','score-basis.sqlite3','explanations.sqlite3',
                                 'damage-class-tiers.sqlite3','damage-class-ready.json'}
            if missing:=required-doc['files'].keys():raise ValueError(('missing review inputs',missing))
            keep=sorted((set(SCORE_FILES)|required)&doc['files'].keys())
        elif doc['version']=='v2.41.4-strength-602518e4ec911ddb':
            # Linear v3 and the independent C/D validation keep their original signed inputs.
            keep=sorted((set(SCORE_FILES)|set(FILES))&doc['files'].keys())
        elif doc['version']==json.loads((root/'percentiles'/'official-subclasses-equal-class-2026-12-04-v1.json').read_bytes())['release']:
            # Retain exact read inputs for the frozen official reference even after the first correction.
            keep=sorted((set(SCORE_FILES)|set(FILES))&doc['files'].keys())
        elif doc['verification'].get('kind') in ('historical-migration','verified-parent-slice','independent-named-builds'):
            keep=sorted(doc['files'])
        else:continue
        for name in keep:keys.update(doc['files'][name]['objects'])
        portable[doc['version']]={'release_sha256':checksum(pointer),'files':keep}
    size=sum(_object_path(root,k).stat().st_size for k in keys)
    # Protect the local full simulation store from an accidental repository-wide stage.
    lines=['# Published read-only review inputs. Full simulation archives are retained on the compute hosts.',
           '*/*.zlib',*(f'!{k[:2]}/{k}.zlib' for k in sorted(keys))]
    atomic_bytes(root/'objects/.gitignore',('\n'.join(lines)+'\n').encode('ascii'))
    proof={'current':current['version'],'releases':portable,'objects':sorted(keys),'compressed_bytes':size}
    write_json(root/'review-distribution.json',proof)
    return {'releases':len(portable),'blocks':len(keys),'bytes':size}


if __name__=='__main__':
    print(select());score_guide()
