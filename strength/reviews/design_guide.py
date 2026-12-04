"""Keep the five expandable tables in the repository README identical to the approved design rubric."""
import argparse
import json
import re
from pathlib import Path

from ..storage import ROOT,atomic_bytes

BEGIN='<!-- design_grade_tables:start -->'
END='<!-- design_grade_tables:end -->'


def tables(reference):
    config=json.loads((reference/'ranking-scale.json').read_bytes())
    ranks=config['orders']['design-v1.0']
    source=(reference/'design-rubric-v2.md').read_text('utf8')
    from .index import AXES
    groups=[]
    for name in AXES:
        heads=re.findall(r'^## '+re.escape(name)+r'\s*$',source,re.M)
        if len(heads)!=1:raise ValueError(('missing or ambiguous design criterion',name))
        section=source.split('\n## '+name+'\n',1)[1].partition('\n## ')[0]
        rows=[line for line in section.splitlines() if line.startswith('|')]
        if len(rows)!=len(ranks)+2 or [line.split('|')[1].strip() for line in rows[2:]]!=ranks:
            raise ValueError(('incomplete published design grade sequence',name))
        groups.append('<details>\n<summary>'+name+'的逐档标准</summary>\n\n'+'\n'.join(rows)+'\n\n</details>')
    return '\n\n'.join(groups)


def sync(root=ROOT,*,check=False):
    root=Path(root);page=root/'README.md';text=page.read_text('utf8')
    if text.count(BEGIN)!=1 or text.count(END)!=1:raise ValueError('Ambiguous design rubric block in README')
    before,part=text.split(BEGIN,1);old,after=part.split(END,1)
    rendered='\n\n'+tables(root/'.codex/skills/official-dnd-ranking-review/references')+'\n\n'
    if old!=rendered:
        if check:raise ValueError('The README design tables differ from the approved rubric')
        atomic_bytes(page,(before+BEGIN+rendered+END+after).encode('utf8'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true')
    sync(check=parser.parse_args().check)
