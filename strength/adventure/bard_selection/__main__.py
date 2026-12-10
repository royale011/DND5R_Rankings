"""Write source-certified joint timing comparisons; never a score table."""
import argparse
import json
from pathlib import Path
from . import comparison

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args()
args.out.write_text(json.dumps(comparison(),ensure_ascii=False,indent=2)+'\n')
