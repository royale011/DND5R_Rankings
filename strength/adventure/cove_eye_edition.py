"""Opt-in extension of the actual 2D party. Parent and old measurements stay addressable."""

from pathlib import Path
import json
import shutil
import tempfile

from . import cove_trials, storm_cove_edition, witness_trial
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode, verify_bundle

PINS = {
    "Arcane Eye": witness_trial.PINS["Arcane Eye"],
    "Blindsight": (
        "senses.json",
        "/sense/1",
        "ee5503e13bdec532d4203a054e722c8aee70906af498d8cb8dca058380b129f5",
    ),
    "Violet Fungus Necrohulk": (
        "bestiary/bestiary-xmm.json",
        "/monster/458",
        "4f5502bcb76b8e801dc826b11caed654331cea2eb2dd30ed0be6ddb7a1d18bf3",
    ),
    "Adult Black Dragon": (
        "bestiary/bestiary-xmm.json",
        "/monster/5",
        "1f5cf64fdd0758f9a6b2d89aba35f762cb3ac6145adee51e03b492b4314c7709",
    ),
    "Darkmantle": (
        "bestiary/bestiary-xmm.json",
        "/monster/114",
        "a5de1c2c48a3dfe57315f0cf5a69fb7778c8bb4b17afdef70aec9aa7c455ec22",
    ),
    "B5": storm_cove_edition.PINS["B5"],
}


def sources():
    rows = {}
    for key, (file, pointer, check) in PINS.items():
        path = "5etools-src/data/" + file
        row = json.loads((ROOT / path).read_bytes())
        for token in pointer.split("/")[1:]:
            row = row[int(token)] if type(row) == list else row[token]
        require(sha(encode(row)) == check, "changed source " + key)
        rows[key] = dict(ref=path + "#" + pointer, sha256=check)
    return rows


def install(files, name, edits):
    body = files[name].decode()
    for old, new in edits:
        require(body.count(old) == 1, "changed parent seam " + old)
        body = body.replace(old, new)
    files[name] = body.encode()


def build(work, base=None):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), "external work required")
    work.mkdir(parents=True, exist_ok=True)
    if base is None:
        base = storm_cove_edition.build(work).parent
    else:
        base = Path(base).resolve()
        verify_bundle(base / cove_trials.NATIVE, cove_trials.NATIVE)
        if not (work / cove_trials.NATIVE).exists():
            shutil.copytree(base / cove_trials.NATIVE, work / cove_trials.NATIVE)
    verify_bundle(work / cove_trials.NATIVE, cove_trials.NATIVE)
    parent = base / cove_trials.ADDRESS
    verified = verify_bundle(parent, cove_trials.ADDRESS)
    files = {n: (parent / n).read_bytes() for n in verified}
    files["eye-rules.json"] = encode(sources())
    files["cove_eye.mjs"] = (HERE / "cove_eye.mjs").read_bytes()
    install(
        files,
        "cove_scout.mjs",
        [
            ("['keep','survey','report']", "['keep','survey','report','eye']"),
            (
                "  if(!choice||",
                "  if(window==='short-rest'&&study==='eye'&&!survey)choice=['Invisibility','Arcane Eye'];\n  if(!choice||",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            ("import {playCove}", "import {bindEye} from './cove_eye.mjs';\nimport {playCove}"),
            ("function extension({entrance,survey,", "function extension({corridor,entrance,survey,"),
            (
                "const remaining=t=>",
                "const vision=bindEye(h,{corridor,landing,passages,isOpen:()=>passageOpen});\n    const routeFor=id=>briefings.get(id)?.itinerary??vision.itinerary(id);\n    const remaining=t=>",
            ),
            ("function notice(id,zone){", "function notice(id,zone){\n      vision.visit(id,zone);"),
            ("itinerary=briefings.get(id)?.itinerary,m=", "itinerary=routeFor(id),m="),
            ("const route=briefings.get(id).itinerary,", "const route=routeFor(id),"),
            ("pair,door,...scout.adapters", "pair,door,...scout.adapters,...vision.adapters"),
            (
                "pathReceived:received(id),survey:briefings.get(id)?.itinerary??null",
                "pathReceived:received(id),eye:vision.view(id),survey:briefings.get(id)?.itinerary??(vision.itinerary(id)?{basis:'seen-via-eye'}:null)",
            ),
            ("{scout:scout.report(),ready:", "{eye:vision.report(),scout:scout.report(),ready:"),
            ("entrance='ledge',survey=true", "corridor='unmeasured',entrance='ledge',survey=false"),
            ("extension:extension({entrance,survey,", "extension:extension({corridor,entrance,survey,"),
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            ("finish=true,fire={},", "finish=true,fire={},shareRoute=true,"),
            ("import {rescuePolicy}", "import {scoutByEye} from './cove_eye.mjs';\nimport {rescuePolicy}"),
            (
                "  if(takeSecond){",
                "  if(takeSecond&&!s.view('wizard').observation.visible.coveDay.survey){\n    if(!shareRoute){s.session.advanceTo(s.session.now+6);takeSecond=false;}\n    else takeSecond=scoutByEye(s,{turn,action,find});\n  }\n  if(takeSecond){",
            ),
        ],
    )
    manifest = encode({k: sha(v) for k, v in files.items()})
    out = work / sha(manifest)
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            folder = Path(tmp) / "edition"
            for n, v in files.items():
                write(folder / n, v)
            write(folder / "manifest.json", manifest)
            folder.rename(out)
    verify_bundle(parent, cove_trials.ADDRESS)
    verify_bundle(out, out.name)
    return out
