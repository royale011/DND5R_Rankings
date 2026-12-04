"""Sign complete current menus from existing decisions, without rolling or pricing a missing route."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import inspect
import time


def signature_only():
    import extension_damage as work
    from extension_damage_kernel import program
    source=inspect.getsource(work.run)
    def patch(old,new):
        nonlocal source
        if source.count(old)!=1:raise ValueError(("生产签名器表达式变更",old))
        source=source.replace(old,new)
    patch("records=[];receipts={}","records=[];receipts={};unavailable=False")
    patch("for related in book_cases(subject):","for related in book_cases(subject):\n                if unavailable:break")
    patch("                    if missing:\n                        with character_context(s):",
          "                    if missing:\n                        unavailable=True;break\n                    if missing:\n                        with character_context(s):")
    patch("            actual={r[5]:fixed[r[5]] for r in records}","            if unavailable:continue\n            actual={r[5]:fixed[r[5]] for r in records}")
    class NeverRoll:
        def __init__(self,*args):pass
        def __call__(self,*args):raise RuntimeError("只签既有值的任务收到了新投骰请求")
        def close(self):pass
    namespace={**work.__dict__,"Cache":NeverRoll,"RUNTIME":(None,program()[1])};exec(compile(source,"<verified shared signature-only path>","exec"),namespace)
    return namespace["run"]


def one(cls):
    from extension_damage import code_stamp,revision,subjects,ident
    from extension_damage_publish import accepted_folders
    from extension_damage_audit_queue import physical_free
    lookup=signature_only();stamp=code_stamp();scope=accepted_folders(revision());ss=subjects();total=0;work=0
    for lv in (9,10,11,12,13,14,15,16,18,17,19,20,8,7,6,5,4,3,2,1):
        subset=tuple(k for k,s in ss.items() if s.cls==cls and lv<=s.limit and
                     not any((not eligible or eligible(cls,k,lv)) and (d/(ident(k)[:16]+f"-{lv}-subject.json.gz")).exists() for d,eligible,_ in scope))
        if not subset:continue
        while physical_free()<10:time.sleep(10)
        result=lookup((cls,lv,subset,stamp))
        if result[3]:raise ValueError(("实际发生新数值",result))
        total+=result[2] if isinstance(result[2],int) else 0;work+=len(subset)
    return cls,work,total

def main():
    from extension_damage_sources import subjects
    wanted=sorted({s.cls for s in subjects().values()},key=lambda c:(c in ("Apothecary","Psion","Warlord"),c))
    with ProcessPoolExecutor(1,max_tasks_per_child=1) as executor:
        for future in [executor.submit(one,c) for c in wanted]:print(future.result(),flush=True)
if __name__=="__main__":main()
