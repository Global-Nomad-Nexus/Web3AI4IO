"""Shared validation for the frozen v1 download inventory."""

import re
from pathlib import PurePosixPath


def relative_path(name):
    if not isinstance(name, str) or not name or "\\" in name or "\0" in name:
        raise ValueError("Invalid release path")
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or ".." in path.parts or path.as_posix() != name:
        raise ValueError(f"Unsafe release path: {name}")
    return name


def manifest_files(manifest):
    files = {}
    for entry in manifest["files"]:
        name = relative_path(entry["dataset_path"])
        if name.split("/")[0] in {"README.md", "release_manifest.json", "updates", ".gitattributes"}:
            raise ValueError(f"Reserved release path: {name}")
        if "source_path" in entry:
            relative_path(entry["source_path"])
        if name in files:
            raise ValueError(f"Duplicate release path: {name}")
        if type(entry["bytes"]) is not int or entry["bytes"] < 0:
            raise ValueError(f"Invalid byte count: {name}")
        if not re.fullmatch("[a-f0-9]{64}", entry["sha256"]):
            raise ValueError(f"Invalid SHA-256: {name}")
        files[name] = entry
    if not files or len(files) != manifest["file_count"]:
        raise ValueError("Incomplete release manifest")
    if sum(item["bytes"] for item in files.values()) != manifest["total_bytes"]:
        raise ValueError("Incorrect byte total in manifest")
    return files


def compare_manifests(local, published):
    """Allow only source directory moves, without editing either manifest."""
    manifest_files(published)
    if {**local, "files": None} != {**published, "files": None}:
        raise ValueError("v1 release metadata differs")
    renamed = 0
    for expected, actual in zip(local["files"], published["files"], strict=True):
        if "source_path" not in actual or {**actual, "source_path": expected["source_path"]} != expected:
            raise ValueError(f"Published record differs: {expected['dataset_path']}")
        renamed += actual["source_path"] != expected["source_path"]
    return renamed
