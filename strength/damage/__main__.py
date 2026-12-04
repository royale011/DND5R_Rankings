"""Command-line entry for resumable, source-qualified damage measurements."""
import argparse,json
from pathlib import Path
from . import build,plan,replay,verify

def main():
    p=argparse.ArgumentParser()
    p.add_argument("verb",choices=("build","verify","plan","replay","queue","seal"))
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--change",type=Path);p.add_argument("--ids",nargs="+");p.add_argument("--levels",type=int,nargs="+")
    p.add_argument("--lanes",nargs="+");p.add_argument("--shelves",nargs="+");p.add_argument("--classes",nargs="+");p.add_argument("--families",nargs="+")
    p.add_argument("--variant-dir",type=Path,help="separate writable numerical overlay for replays")
    p.add_argument("--publication",action="store_true",help="verify the complete current edition, including paid references and build witnesses")
    p.add_argument("--workers",type=int,default=4);p.add_argument("--group-size",type=int,default=4)
    p.add_argument("--quick",action="store_true");p.add_argument("--local-only",action="store_true");p.add_argument("--file",type=Path)
    a=p.parse_args();change=json.loads(a.change.read_text("utf8")) if a.change else None
    if a.verb=="build":result=build(a.output,detailed=not a.quick)
    elif a.verb=="verify":result=verify(a.output,deep=not a.quick,publication=a.publication)
    elif a.verb=="seal":
        from .seal import check,activate
        result=check(a.output,deep=not a.quick,write_changes=not a.quick)
        if result["complete"] and not a.quick:activate(a.output,result)
    elif a.verb=="queue":
        from .queue import run
        result=run(a.output,workers=a.workers,classes=a.classes or (),levels=a.levels or (),families=a.families or (),
                   local_only=a.local_only,task_file=a.change,group_size=a.group_size)
    else:
        fn=plan if a.verb=="plan" else replay
        extra={} if a.verb=="plan" else {"local_only":a.local_only,"variant_dir":a.variant_dir}
        result=fn(a.output,change,identity=a.ids,levels=a.levels,lanes=a.lanes,shelves=a.shelves,**extra)
    if a.file:a.file.write_text(json.dumps(result,ensure_ascii=False,indent=2),"utf8")
    else:print(json.dumps(result,ensure_ascii=False))
    if (a.verb=="seal" or a.verb=="verify" and a.publication) and not result.get("complete"):raise SystemExit(3)
if __name__=="__main__":main()
