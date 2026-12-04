import argparse
from pathlib import Path
from . import build,verify

p=argparse.ArgumentParser(description="Build or validate source-qualified 5R resource vectors.")
p.add_argument("op",choices=("build","verify"))
p.add_argument("output_dir",type=Path)
p.add_argument("--profile-input",choices=("rules","archived"),default="rules",help="Generate paid character choices from rules and authored career policies, or explicitly inspect legacy packets.")
p.add_argument("--identities",type=Path);p.add_argument("--pairs",type=Path);p.add_argument("--approved",type=Path)
args=p.parse_args()
result=build(args.output_dir,input_source=args.profile_input,identity_file=args.identities,pairs_file=args.pairs,approved_file=args.approved) if args.op=="build" else verify(args.output_dir)
print(result["counts"])
