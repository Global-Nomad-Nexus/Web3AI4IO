"""Publish the dataset card and immutable data batches from GitHub Actions."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import collect_daily as daily
from release_manifest import compare_manifests, manifest_files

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


def read_verified(api, revision, name, entry):
    path = api.hf_hub_download(DATASET, name, repo_type="dataset", revision=revision)
    data = Path(path).read_bytes()
    if not matches(entry, data):
        raise ValueError(f"Downloaded file differs from Hub revision: {name}")
    return data


def valid_batch(tag):
    return TAG.fullmatch(tag) or re.fullmatch(r"run-[0-9]+", tag) or daily.DAILY.fullmatch(tag)


def read_index(api, info, files):
    if INDEX not in files:
        if any(p.startswith("updates/") for p in files):
            raise ValueError("Existing updates have no index. Review the dataset before syncing.")
        return {}
    index = json.loads(read_verified(api, info.sha, INDEX, files[INDEX]))
    unindexed = {name for name in files if name.startswith("updates/") and name != INDEX}
    for tag, records in index.items():
        if not valid_batch(tag) or not records:
            raise ValueError("Invalid dataset batch")
        if daily.DAILY.fullmatch(tag) and set(records) != {"base.csv", "bnb.csv", "tron.csv", "coverage.csv"}:
            raise ValueError("Incomplete daily inventory")
        for name, record in records.items():
            path = f"updates/{tag}/{name}"
            unindexed.discard(path)
            remote = files.get(path)
            if not NAME.fullmatch(name) or not remote or remote.size != record["bytes"]:
                raise ValueError(f"Missing or changed batch file: {tag}/{name}")
            if remote.lfs:
                valid = remote.lfs.sha256 == record["sha256"]
            else:
                valid = remote.blob_id == record["git_blob"]
            if not valid:
                raise ValueError(f"Batch content changed on the Hub: {tag}/{name}")
    if unindexed:
        raise ValueError("Unindexed files on the Hub. Review updates/ before syncing.")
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
        dates = sorted(tag[6:] for tag in index if daily.DAILY.fullmatch(tag))
        if dates:
            extra += (f"**Daily contract events · {dates[0]} to {dates[-1]} UTC**\n\n"
                      f"[Latest day]({url}/tree/main/updates/daily-{dates[-1]}) · "
                      f"[Collection method](https://github.com/{REPO}/blob/main/docs/dataset-sync.md#daily-collection)\n\n"
                      "| File | What each row records |\n| --- | --- |\n"
                      "| base.csv | Clanker v4 token creation |\n"
                      "| bnb.csv | Four.meme token creation, trade stops or liquidity additions |\n"
                      "| tron.csv | SunPump token creation, launch or contract upgrade |\n"
                      "| coverage.csv | Block boundaries, filters, row count and checksum for one chain |\n\n"
                      "These are raw logs from selected contracts. There is a gap after v1. "
                      "Solana remains a historical sample. A header-only file means the query returned no matching logs.\n\n")
        anchor = "## Choose a file"
        if anchor not in text:
            raise ValueError("Missing dataset card insertion point")
        text = text.replace(anchor, extra + anchor, 1)
    return text.encode()


def prepare(previous, batches, remote, tmp):
    index = previous.copy()
    changes = {}
    for tag, assets in batches:
        if not valid_batch(tag):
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
    return index, changes


def verify_baseline(api, info, files):
    baseline = (SOURCE / "release_manifest.json").read_bytes()
    manifest = json.loads(baseline)
    records = manifest_files(manifest)
    name = "release_manifest.json"
    entry = files.get(name)
    if not info.sha or not entry or not entry.size or entry.size > 1024 * 1024:
        raise ValueError("Missing or unexpected v1 manifest on the Hub")
    if not matches(entry, baseline):
        data = read_verified(api, info.sha, name, entry)
        renamed = compare_manifests(manifest, json.loads(data))
        print(f"Matched v1 records after accounting for {renamed} local source path changes.")
    lfs_count = 0
    for name, row in records.items():
        remote = files.get(name)
        if not remote or remote.size != row["bytes"]:
            raise ValueError(f"Missing or resized v1 file: {name}")
        if remote.lfs:
            digest = remote.lfs.sha256
            lfs_count += 1
        else:
            digest = hashlib.sha256(read_verified(api, info.sha, name, remote)).hexdigest()
        if digest != row["sha256"]:
            raise ValueError(f"SHA-256 mismatch for v1 file: {name}")
    print(f"Verified {len(records)} v1 sizes and SHA-256 digests "
          f"({lfs_count} LFS, {len(records) - lfs_count} Git).")


def identity(file):
    return file.size, file.blob_id, file.lfs.sha256 if file.lfs else None


def verify_result(api, revision, before, planned, index):
    result = api.dataset_info(DATASET, revision=revision, files_metadata=True)
    after = inventory(result)
    if result.sha != revision or before.keys() - after.keys():
        raise ValueError("Unexpected Hub revision or deleted files")
    changed = {name for name, entry in after.items()
               if name not in before or identity(entry) != identity(before[name])}
    if changed != set(planned):
        raise ValueError("Published paths differ from the sync plan")
    if read_index(api, result, after) != index:
        raise ValueError("Published batch index differs from the sync plan")
    data = read_verified(api, revision, "README.md", after["README.md"])
    if data != card(index):
        raise ValueError("Published README.md differs from the dataset card")
    print(f"Verified README.md at {revision} (SHA-256 {hashlib.sha256(data).hexdigest()}).")
    print(f"Verified {len(before.keys() - changed)} unchanged files including v1 and its manifest.")


def sync(api, add, batches, publish, collect=False):
    info = api.dataset_info(DATASET, revision="main", files_metadata=True)
    files = inventory(info)
    verify_baseline(api, info, files)
    index = read_index(api, info, files)
    with tempfile.TemporaryDirectory() as tmp:
        if collect:
            dates = daily.pending_days(index, datetime.now(timezone.utc))
            print(f"Pending daily batches: {len(dates)}", flush=True)
            batches = list(batches)
            previous = None
            if dates and dates[0] > daily.START:
                prior = dates[0] - daily.DAY
                path = f"updates/daily-{prior}/coverage.csv"
                data = read_verified(api, info.sha, path, files[path])
                previous = daily.coverage_edges(data, prior, "exclusive_end")
            for day in dates:
                tag = f"daily-{day}"
                folder = Path(tmp) / tag
                daily.collect(day, folder)
                coverage = (folder / "coverage.csv").read_bytes()
                if previous and daily.coverage_edges(coverage, day, "first") != previous:
                    raise ValueError(f"Daily block boundaries do not meet at {day}")
                previous = daily.coverage_edges(coverage, day, "exclusive_end")
                batches.append((tag, artifact_files(folder)))
        index, changes = prepare(index, batches, files, Path(tmp))
        for name in changes:
            if name not in {"README.md", INDEX} and (name in files or not name.startswith("updates/")):
                raise ValueError(f"Refusing to write protected path: {name}")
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
        verify_result(api, commit.oid, files, changes, index)
        print(f"Verified dataset revision {commit.oid}")


def main():
    from huggingface_hub import CommitOperationAdd, HfApi

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Write changes. Default is a dry run.")
    parser.add_argument("--collect", action="store_true", help="Scan missing closed UTC days")
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--run-id", type=int)
    args = parser.parse_args()
    if bool(args.artifact) != bool(args.run_id) or (args.run_id is not None and args.run_id <= 0):
        parser.error("Supply --artifact with a positive --run-id")
    batches = [] if args.collect else list(releases())
    if args.artifact:
        batches.append((f"run-{args.run_id}", artifact_files(args.artifact)))
    sync(HfApi(), CommitOperationAdd, batches, args.publish, args.collect)


if __name__ == "__main__":
    main()
