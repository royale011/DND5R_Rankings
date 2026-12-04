"""Load the final report and validation programs only after all of their signed inputs are ready."""
from pathlib import Path
import argparse,json,subprocess,sys,time
DIR=Path(__file__).resolve().parent
ROOT=DIR.parents[2]
WORK=ROOT/'tmp/published-coverage/barbs'
def run(tag):
    base=WORK/(tag+'-confirmation-complete.json')
    marker=WORK/'named-resolved'/('all-'+tag+'-ready.json')
    while not base.is_file() or not marker.is_file():time.sleep(45)
    subprocess.run([sys.executable,'-B','-X','utf8',str(DIR/'barbs_named_join.py'),tag],check=True)
    subprocess.run([sys.executable,'-B','-X','utf8',str(DIR/'barbs_finish.py'),tag,'--engine',str(ROOT/'tmp/published-coverage/parity/engines/f756531312ea179d91')],check=True)
    subprocess.run([sys.executable,'-B','-X','utf8',str(DIR/'barbs_summary.py'),'--study',tag+'-confirmation','--tag',tag,'--report'],check=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('tag',choices=['official','published']);run(p.parse_args().tag)
