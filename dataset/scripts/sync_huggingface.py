"""Publish the dataset card and immutable data batches from GitHub Actions."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

REPO = "Global-Nomad-Nexus/Web3AI4IO"
DATASET = "kl41r3/web3ai4io-multichain-launchpad"
SOURCE = Path(__file__).resolve().parents[1] / "huggingface"
INDEX = "updates/index.json"
TAG = re.compile(r"dataset-[0-9]{4}-[0-9]{2}-[0-9]{2}(?:-[a-z0-9-]+)?")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.(?:csv|parquet)")


def git_hash(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def matches(remote, data):
    if not remote or remote.size != len(data):
        return False
    if remote.lfs:
        return remote.lfs.sha256 == hashlib.sha256(data).hexdigest()
    return remote.blob_id == git_hash(data)


def github_pages(route):
    raw = subprocess.check_output([
        "gh", "api", f"repos/{REPO}/{route}?per_page=100", "--paginate", "--slurp"
    ])
    return (row for page in json.loads(raw) for row in page)


def releases():
    for release in github_pages("releases"):
        tag = release["tag_name"]
        if release["draft"] or release["prerelease"] or not TAG.fullmatch(tag):
            continue
        assets = {}
        for item in github_pages(f"releases/{int(release['id'])}/assets"):
            name = item["name"]
            if not NAME.fullmatch(name):
                continue
            if item["state"] != "uploaded" or not re.fullmatch("sha256:[a-f0-9]{64}", item.get("digest") or ""):
                raise ValueError(f"Missing GitHub digest for {tag}/{name}")
            assets[name] = (item["size"], item["digest"][7:], int(item["id"]))
        yield tag, assets


def file_hashes(path):
    size = path.stat().st_size
    git = hashlib.sha1(f"blob {size}\0".encode())
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            git.update(chunk)
    return size, digest.hexdigest(), git.hexdigest()


def artifact_files(folder):
    assets = {}
    for path in folder.iterdir():
        if path.is_symlink() or not path.is_file() or not NAME.fullmatch(path.name):
            raise ValueError("The hf-dataset artifact must contain only flat CSV or Parquet files")
        size, digest, _ = file_hashes(path)
        assets[path.name] = (size, digest, path)
    return assets


def download(asset_id, target):
    with target.open("xb") as handle:
        subprocess.run(["gh", "api", f"repos/{REPO}/releases/assets/{asset_id}",
                        "-H", "Accept: application/octet-stream"], stdout=handle, check=True)


def inventory(info):
    return {f.rfilename: f for f in info.siblings}


def read_index(api, info, files):
    if INDEX not in files:
        if any(p.startswith("updates/") for p in files):
            raise ValueError("Existing updates have no index. Review the dataset before syncing.")
        return {}
    path = api.hf_hub_download(DATASET, INDEX, repo_type="dataset", revision=info.sha)
    data = Path(path).read_bytes()
    if not matches(files[INDEX], data):
        raise ValueError("Unexpected index digest")
    index = json.loads(data)
    for tag, records in index.items():
        if not (TAG.fullmatch(tag) or re.fullmatch(r"run-[0-9]+", tag)) or not records:
            raise ValueError("Invalid dataset batch")
        for name, record in records.items():
            remote = files.get(f"updates/{tag}/{name}")
            if not NAME.fullmatch(name) or not remote or remote.size != record["bytes"]:
                raise ValueError(f"Missing or changed batch file: {tag}/{name}")
            if remote.lfs:
                valid = remote.lfs.sha256 == record["sha256"]
            else:
                valid = remote.blob_id == record["git_blob"]
            if not valid:
                raise ValueError(f"Batch content changed on the Hub: {tag}/{name}")
    return index


def card(index):
    text = (SOURCE / "README.md").read_text(encoding="utf-8")
    if index:
        url = f"https://huggingface.co/datasets/{DATASET}"
        extra = (f"## Additional data\n\n"
                 f"[Browse all {len(index)} batches]({url}/tree/main/updates) · "
                 f"[File sizes and checksums]({url}/blob/main/{INDEX})\n\n"
                 "The counts above describe the original v1 sample. Additional files may cover "
                 "overlapping periods. Check the dates and token IDs before combining them.\n\n")
        anchor = "## Choose a file"
        if anchor not in text:
            raise ValueError("Missing dataset card insertion point")
        text = text.replace(anchor, extra + anchor, 1)
    return text.encode()


def prepare(index, batches, remote, tmp):
    changes = {}
    for tag, assets in batches:
        if not (TAG.fullmatch(tag) or re.fullmatch(r"run-[0-9]+", tag)):
            raise ValueError("Unsafe batch name")
        if not all(NAME.fullmatch(name) for name in assets):
            raise ValueError("Unsafe batch file name")
        if not assets or any(size <= 0 for size, _, _ in assets.values()):
            raise ValueError(f"Empty data release or file: {tag}")
        if tag in index:
            saved = {n: (r["bytes"], r["sha256"]) for n, r in index[tag].items()}
            if saved != {n: item[:2] for n, item in assets.items()}:
                raise ValueError(f"Published batch {tag} is immutable. Use a new version.")
            continue
        records = {}
        for name, (size, digest, source) in sorted(assets.items()):
            dest = f"updates/{tag}/{name}"
            if dest in remote:
                raise ValueError(f"Unindexed file at {dest}")
            if isinstance(source, int):
                path = tmp / tag / name
                path.parent.mkdir(exist_ok=True)
                download(source, path)
            else:
                path = source
            actual, sha, blob = file_hashes(path)
            if (size, digest) != (actual, sha):
                raise ValueError(f"Failed integrity check: {dest}")
            records[name] = {"bytes": size, "sha256": sha, "git_blob": blob}
            changes[dest] = path
        index[tag] = records
    if changes:
        changes[INDEX] = (json.dumps(index, indent=2, sort_keys=True) + "\n").encode()
    readme = card(index)
    if not matches(remote.get("README.md"), readme):
        changes["README.md"] = readme
    return changes


def verify_baseline(api, info, files):
    baseline = (SOURCE / "release_manifest.json").read_bytes()
    manifest = json.loads(baseline)
    name = "release_manifest.json"
    entry = files.get(name)
    if not info.sha or not entry or not entry.size or entry.size > 1024 * 1024:
        raise ValueError("Missing or unexpected v1 manifest on the Hub")
    if not matches(entry, baseline):
        path = api.hf_hub_download(DATASET, name, repo_type="dataset", revision=info.sha)
        data = Path(path).read_bytes()
        if not matches(entry, data):
            raise ValueError("The downloaded manifest does not match its Hub revision")
        published = json.loads(data)
        local_rows, hub_rows = manifest["files"], published["files"]
        if len(local_rows) != len(hub_rows):
            raise ValueError(f"v1 file count differs: GitHub {len(local_rows)}, Hub {len(hub_rows)}")
        renamed = 0
        for expected, actual in zip(local_rows, hub_rows, strict=True):
            # Only the checkout path can change when the code tree is reorganized.
            if not isinstance(actual.get("source_path"), str) or not actual["source_path"]:
                raise ValueError("Missing v1 source path")
            renamed += actual["source_path"] != expected["source_path"]
            actual["source_path"] = expected["source_path"]
            if actual != expected:
                raise ValueError(f"Published record differs: {expected['dataset_path']}")
        if published != manifest:
            raise ValueError("v1 release metadata differs")
        print(f"Matched v1 records after accounting for {renamed} local source path changes.")
    lfs_count = 0
    for row in manifest["files"]:
        remote = files.get(row["dataset_path"])
        if not remote or remote.size != row["bytes"] or (remote.lfs and remote.lfs.sha256 != row["sha256"]):
            raise ValueError(f"Check the v1 file on the Hub: {row['dataset_path']}")
        lfs_count += bool(remote.lfs)
    print(f"Verified {len(manifest['files'])} v1 sizes and {lfs_count} LFS digests.")


def sync(api, add, batches, publish):
    info = api.dataset_info(DATASET, revision="main", files_metadata=True)
    files = inventory(info)
    verify_baseline(api, info, files)
    index = read_index(api, info, files)
    with tempfile.TemporaryDirectory() as tmp:
        changes = prepare(index, batches, files, Path(tmp))
        print(f"{len(changes)} changed files. Target: {DATASET} at {info.sha}")
        for path in changes:
            print(f"  {path}")
        if not publish:
            print("Dry run. No files were published.")
            return
        if not changes:
            return
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        commit = api.create_commit(
            repo_id=DATASET, repo_type="dataset", revision="main", parent_commit=info.sha,
            commit_message=f"Sync Web3AI4IO from {revision[:12]}",
            commit_description=f"https://github.com/{REPO}/commit/{revision}",
            operations=[add(path_in_repo=name, path_or_fileobj=content) for name, content in changes.items()],
        )
        result = api.dataset_info(DATASET, revision=commit.oid, files_metadata=True)
        updated = inventory(result)
        if read_index(api, result, updated) != index or not matches(updated.get("README.md"), card(index)):
            raise ValueError("Published revision failed verification")
        print(f"Verified dataset revision {commit.oid}")


def main():
    from huggingface_hub import CommitOperationAdd, HfApi

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Write changes. Default is a dry run.")
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--run-id", type=int)
    args = parser.parse_args()
    if bool(args.artifact) != bool(args.run_id) or (args.run_id is not None and args.run_id <= 0):
        parser.error("Supply --artifact with a positive --run-id")
    batches = list(releases())
    if args.artifact:
        batches.append((f"run-{args.run_id}", artifact_files(args.artifact)))
    sync(HfApi(), CommitOperationAdd, batches, args.publish)


if __name__ == "__main__":
    main()
