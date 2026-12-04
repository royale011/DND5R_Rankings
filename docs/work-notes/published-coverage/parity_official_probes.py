"""Paired full-card audit of the official comparison characters on the same controlled questions."""
import argparse
import csv
import gzip
import hashlib
import importlib.abc
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[2] / "tmp/published-coverage/parity/official-probes"
ARCHIVE = HERE / "parity-previous-probes.zip"
ARCHIVE_SHA = "7a6975ffbf87779de960740b64f4d33c9c1381d7cd04d893776a9e029b3dddb2"


class PreviousModules(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self):
        if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != ARCHIVE_SHA:
            raise ValueError("previous controlled decisions differ from the archived comparison")
        with zipfile.ZipFile(ARCHIVE) as z:
            self.code = {Path(n).stem:z.read(n) for n in z.namelist()}

    def find_spec(self, fullname, path, target=None):
        if fullname in self.code:
            return importlib.util.spec_from_loader(fullname, self)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        name = module.__name__
        module.__file__ = str(ARCHIVE / (name + ".py"))
        exec(compile(self.code[name], module.__file__, "exec"), module.__dict__)


def measure(mode, lv, selected, target, queried=tuple(range(11)), *, legal_roster=None):
    if mode == "before":
        sys.meta_path.insert(0, PreviousModules())
    from official_paid_controls import panel, Subject, available_cards, paid_card, source, weights, PRIMARY, WINDOWS
    from official_paid_choices import SHARES
    from common import tier
    if mode=="joint":
        # Install the joint preparation prior to caching the card properties.
        from parity_probe_cards import install
        install()
    source.cache_properties_once()
    from actor import Subject as SourceSubject
    if legal_roster is None:
        with (HERE/"official-totals.csv").open(encoding="utf-8-sig") as stream:
            roster={r["身份"]:r["本职"] for r in csv.DictReader(stream)}
    else:roster=dict(legal_roster)
    roster["Bard@fixed"]="Bard"
    if selected:
        roster = {k:v for k,v in roster.items() if k in selected}
    if not selected or "Ref" in selected:
        roster["Ref"] = "Ref"
    out = {}
    for key, cls in roster.items():
        vals = [[0.] * 4 for _ in range(11)]
        for w, initial in source.variants_of("Bard" if key=="Bard@fixed" else key, lv):
            for stock, pw in zip(PRIMARY, weights(tier(lv)), strict=True):
                for win in WINDOWS:
                    standard = replace(initial, window=win, stock=stock)
                    bought = paid_card(standard) if cls in SHARES and key!="Bard@fixed" else standard
                    adoption = SHARES.get(cls, 0.) if bought is not standard else 0.
                    for card, fraction in ((standard, 1-adoption), (bought, adoption)):
                        if not fraction:
                            continue
                        choices = available_cards(card) if isinstance(card, SourceSubject) else (card,)
                        weight = float(w) * float(pw) * fraction / len(WINDOWS)
                        for i in queried:
                            best = [max(v) for v in zip(*(panel(c, i) for c in choices), strict=True)]
                            for j, value in enumerate(best):
                                vals[i][j] += weight * value
        if any(not -1e-8<=q<=1+1e-8 for axis in vals for q in axis):
            raise ValueError(("invalid probability", key, lv, vals))
        out[key] = {i:vals[i] for i in queried}
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"{mode}-{lv}.json.gz"
    with tempfile.NamedTemporaryFile(dir=target, delete=False) as file:
        file.write(gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",",":")).encode("utf8"),mtime=0))
        pending = Path(file.name)
    os.replace(pending, path)
    print(mode, lv, len(out), flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--worker", choices=("before","current","joint"))
    p.add_argument("--modes",nargs="+",choices=("before","current","joint"),default=("before","joint"))
    p.add_argument("--levels", nargs="+", type=int, default=list(range(1,21)))
    p.add_argument("--keys", nargs="+")
    p.add_argument("--axes",nargs="+",type=int,choices=range(11),default=list(range(11)))
    p.add_argument("--root", type=Path, default=WORK)
    p.add_argument("--jobs", type=int, default=3)
    a=p.parse_args()
    if a.worker:
        for lv in a.levels:measure(a.worker,lv,a.keys,a.root,tuple(a.axes))
        return
    def run(job):
        mode,lv=job
        args=[sys.executable,"-X","utf8",str(Path(__file__).resolve()),"--worker",mode,"--levels",str(lv),"--root",str(a.root)]
        if a.keys:args.extend(["--keys",*a.keys])
        args.extend(["--axes",*map(str,a.axes)])
        subprocess.run(args,check=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        list(pool.map(run,[(mode,lv) for lv in a.levels for mode in a.modes]))


if __name__=="__main__":
    main()
