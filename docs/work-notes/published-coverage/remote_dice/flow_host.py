"""Verified SSH transport used only for this trial's trusted numeric workers."""
import hashlib,json,os,shlex,subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'tmp/published-coverage/remote-dice'
HOST=os.environ.get('DND5R_WORKER_HOST','dnd5r-worker')
REMOTE_HOME=os.environ.get('DND5R_WORKER_HOME','.')
CACHE=REMOTE_HOME+'/.cache/dnd5r-remote-dice'
LOCK=REMOTE_HOME+'/.cache/dnd5r-compute/power-mode.lock'
SSH=('ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',
     '-o','ServerAliveInterval=8','-o','ServerAliveCountMax=2',HOST)

def remote(args,body=None,timeout=20,checked=True):
    result=subprocess.run([*SSH,shlex.join(map(str,args))],input=body,capture_output=True,timeout=timeout)
    if checked and result.returncode:raise RuntimeError(result.stderr.decode('utf8','replace')[-750:] or 'SSH failed')
    return result

def state(file,value):
    path=WORK/file;path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+f'.{os.getpid()}.part')
    temp.write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n','utf8');os.replace(temp,path)

def sha(data):return hashlib.sha256(data).hexdigest()
