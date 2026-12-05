"""Regenerate all public manuscript, index and score views of an already verified numerical edition."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .. import aspect_tables,build_careers,review_distribution,score_tables
from ..boards import published_boards
from ..formal_measures import FILES
from ..public_reviews import render
from ..release import SCORE_FILES,hydrate
from ..storage import PUBLIC,ROOT,current_release,write_json
from . import board_checks,design_guide,publication


def refresh():
    design_guide.sync()
    edition=current_release(PUBLIC).name
    folder=hydrate(PUBLIC,(*SCORE_FILES,*FILES,'damage-class-ready.json','damage-class-tiers.sqlite3'),version=edition)
    if not json.loads((folder/'release.json').read_bytes())['verification']['complete']:raise ValueError('Unverified numerical release')
    from ..repeatability import publish as repeatability, reviews as pairs
    repeatability(folder)
    destination=PUBLIC/'score-tables'/edition
    score_tables.public(folder,destination);aspect_tables.export(folder,destination/'分项')
    # list_scores verifies the matching named portfolio before rendering any
    # percentiles. Publish its own three verified inputs without freezing the
    # read-only full-release cache in place.
    with TemporaryDirectory(dir=PUBLIC/'local',prefix='named-refresh-') as work:
        for name in (build_careers.MATRIX,build_careers.ROSTER,'build-score-ready.json'):
            shutil.copyfile(folder/name,Path(work)/name)
        build_careers.publish(Path(work),PUBLIC,paired=pairs(folder))
    subprocess.run([sys.executable,'-X','utf8',str(ROOT/'docs/work-notes/overall-percentiles/list_scores.py')],check=True,cwd=ROOT)
    written=render(folder)
    for group in ('classes','root'):published_boards(group,folder=folder)
    report,boards=publication.verify()
    if not report['complete']:raise ValueError(('public manuscript verification',report['errors'],report['missing_links']))
    report['boards']=board_checks.verify(boards)
    report['checklist_rows']=publication.write_checklist(report,boards)
    if report['checklist_rows']!=report['roster']:raise ValueError('Review checklist count')
    write_json(PUBLIC/'formal-publication.json',report)
    portable=review_distribution.select();review_distribution.score_guide()
    from ..weight_preview import sync as refresh_preview
    preview=refresh_preview()
    return {'edition':edition,'public_reviews':len(written['completed']),'rewritten':written['written'],'tiers':report['stage_scores'],
            'alternate_stages':report['alternate_shelf_stages'],'boards':report['boards'],'distribution':portable,'offline_preview':preview}


if __name__=='__main__':print(json.dumps(refresh(),ensure_ascii=False))
