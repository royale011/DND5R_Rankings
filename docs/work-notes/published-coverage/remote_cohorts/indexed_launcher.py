"""Run the immutable base worker with one separately verified selection accelerator."""
from contextlib import ExitStack
import argparse
import hashlib
import json
from pathlib import Path
import sys


def serve(base,release):
    addon=Path(__file__).resolve().parent
    manifest=(addon/"cohort-manifest.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest()!=release:raise ValueError("selection package identity")
    files=json.loads(manifest)
    expected={"indexed_launcher.py","stable_choices.py","choice-order-controls.json"}
    if set(files)!=expected:raise ValueError("unexpected selection package contents")
    for name,h in files.items():
        if hashlib.sha256((addon/name).read_bytes()).hexdigest()!=h:raise ValueError(("selection file changed",name))
    sys.path[:0]=[str(addon),str(base/"docs/work-notes/published-coverage/remote_cohorts")]
    import worker
    from stable_choices import verified
    initialize,read,write=worker.inputs_only,worker.receive,worker.send
    with ExitStack() as stack:
        def ready(root,card):
            initialize(root,card)
            ok=stack.enter_context(verified(card["cls"],card["lv"],proof_path=addon/"choice-order-controls.json",require_match=True))
            if not ok:raise ValueError("unqualified selection accelerator")
        def receive(pipe):
            body,size=read(pipe)
            if body.get("type")=="start" and body.get("accelerator")!=release:
                raise ValueError("host did not lease this acceleration version")
            return body,size
        def send(pipe,body):
            if body.get("type")=="done":body={**body,"accelerator":release}
            return write(pipe,body)
        worker.inputs_only,worker.receive,worker.send=ready,receive,send
        try:worker.serve(base)
        finally:worker.inputs_only,worker.receive,worker.send=initialize,read,write


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("base",type=Path)
    p.add_argument("release")
    args=p.parse_args()
    serve(args.base,args.release)
