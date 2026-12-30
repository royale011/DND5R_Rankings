"""Return exactly the bytes verified for a content-addressed edition.

This is the materialising path. The experiment runner's independent verifier
continues to handle validation without materialisation. Nothing is cached
across calls, including the manifest or file metadata.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


def _members(folder, prefix=""):
    # Derive relative names from actual entries. A manifest can never request a
    # read outside this directory, even on systems accepting backslash paths.
    with os.scandir(folder) as entries:
        for item in entries:
            name = prefix + item.name
            if item.is_symlink() or (os.name == "nt" and os.path.isjunction(item.path)):
                raise ValueError("unlisted bundle input")
            if item.is_dir(follow_symlinks=False):
                yield from _members(item.path, name + "/")
            elif item.is_file(follow_symlinks=False):
                yield name, Path(item.path)
            else:
                raise ValueError("unlisted bundle input")


def read_edition(bundle: Path) -> dict[str, bytes]:
    manifest = bundle / "manifest.json"
    if (
        bundle.resolve(strict=True) != bundle
        or manifest.is_symlink()
        or not manifest.is_file()
    ):
        raise ValueError("bundle does not match the frozen experiment")
    receipt = manifest.read_bytes()
    if hashlib.sha256(receipt).hexdigest() != bundle.name:
        raise ValueError("bundle does not match the frozen experiment")
    files = json.loads(receipt)
    if not isinstance(files, dict) or "manifest.json" in files:
        raise ValueError("invalid bundle manifest")
    paths = dict(_members(bundle))
    if paths.pop("manifest.json", None) != manifest or paths.keys() - files.keys():
        raise ValueError("unlisted bundle input")
    result = {}
    for name, signature in files.items():
        if name not in paths:
            raise ValueError(("changed bundle input", name))
        contents = paths[name].read_bytes()
        if hashlib.sha256(contents).hexdigest() != signature:
            raise ValueError(("changed bundle input", name))
        result[name] = contents
    return result
