"""Check a local Hugging Face snapshot against the repository's v1 manifest."""

import argparse
import hashlib
import json
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "huggingface" / "release_manifest.json"


def verify(root, manifest, selected):
    files = {entry["dataset_path"]: entry for entry in manifest["files"]}
    if not files or len(files) != manifest["file_count"] or len(files) != len(manifest["files"]):
        raise ValueError("Incomplete manifest or duplicate paths")
    if sum(item["bytes"] for item in files.values()) != manifest["total_bytes"]:
        raise ValueError("Incorrect byte total in manifest")
    errors = []
    for name in selected or files:
        if name not in files:
            errors.append(f"Not in v1 manifest: {name}")
            continue
        path = root / name
        if not path.is_file():
            errors.append(f"Missing file: {name}")
        elif path.stat().st_size != files[name]["bytes"]:
            errors.append(f"Size mismatch: {name}")
        else:
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != files[name]["sha256"]:
                    errors.append(f"SHA-256 mismatch: {name}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("paths", nargs="*", help="Optional paths relative to the snapshot")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    errors = verify(args.snapshot, manifest, args.paths)
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    print(f"Verified {len(args.paths) or manifest['file_count']} files against v1 (size and SHA-256).")


if __name__ == "__main__":
    main()
