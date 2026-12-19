"""Stage the exact subset of the v1 release available from verifiable sources."""
import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = "2d5acad803ef1e845ca746bac12d7de8efbff0b3"
VALIDATION = "e22ae233c097f3d05d2c850446dc60c4194942b1"
GITHUB = "https://raw.githubusercontent.com/Global-Nomad-Nexus/Web3AI4IO"
ZENODO = "https://zenodo.org/api/records/21383616/files"
PERSONAL = "https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad/resolve/de7376219e3db88e1bacdb00c95ab3c6842bca48"
MANIFEST = "dataset/huggingface/release_manifest.json"
LEGACY = {
    "metadata/source_registry.json": "source_registry.json",
    "metadata/event_evidence.json": "events/v1/event_evidence.json",
    "metadata/solana_core.json": "releases/v1/solana_core.json",
}
VALIDATION_FILES = ["solana_post_migration_pool_windows.csv", "moralis_decoded_token_outcomes.csv"]
RED = "external/solana/red_pump/"
VALID = "external/solana/validation/"
SOL = "canonical/v1/solana/"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def safe(root, name):
    path = root
    for part in name.split("/"):
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part):
            raise ValueError(f"Unsafe release path: {name}")
        path /= part
        if path.is_symlink():
            raise ValueError(f"Symlink in {name}")
    return path


def read_manifest(source):
    raw = json.loads(safe(source, MANIFEST).read_text())
    records = {d["dataset_path"]: d for d in raw["files"]}
    if (raw["release"] != "v1" or raw["offchain_event_packs_included"] is not False
            or len(records) != len(raw["files"]) or len(records) != raw["file_count"]
            or sum(d["bytes"] for d in records.values()) != raw["total_bytes"]):
        raise ValueError("Inconsistent release inventory")
    for name, item in records.items():
        if (not name.startswith(("canonical/v1/", "external/", "metadata/"))
                or not item["source_path"].startswith(("data/", "dataset/"))
                or "token_metadata" in name or not re.fullmatch("[a-f0-9]{64}", item["sha256"])
                or item["bytes"] <= 0):
            raise ValueError(f"Unexpected publication scope: {name}")
        safe(source, item["source_path"])
        safe(source, name)
    return records


def download(url, dst, limit, optional=False):
    dst.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["curl", "-q", "--fail", "--location", "--silent", "--show-error",
                             "--proto", "=https", "--proto-redir", "=https", "--retry", "3",
                             "--max-time", "300", "--connect-timeout", "20", "--max-filesize",
                             str(limit), "-o", str(dst), url])
    if result.returncode and not optional:
        raise RuntimeError(f"Download failed for {dst.name}")
    return not result.returncode


def matches(path, item):
    return path.is_file() and path.stat().st_size == item["bytes"] and digest(path) == item["sha256"]


class Release:
    def __init__(self, source, output):
        self.source, self.output = source, output
        self.records = read_manifest(source)
        self.origins = {}

    def include(self, name, path, origin, required=True):
        if not matches(path, self.records[name]):
            if required:
                raise ValueError(f"Digest or length mismatch for {name} from {origin}")
            print(f"Excluded nonmatching candidate for {name} from {origin}")
            return
        target = safe(self.output, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        self.origins[name] = origin

    def restore(self, scratch):
        # Only an exact match to a reviewed manifest entry can be published.
        for name, item in self.records.items():
            for relative in [item["source_path"], "dataset/huggingface/files/" + name]:
                local = safe(self.source, relative)
                if local.is_file():
                    if name in LEGACY and relative == item["source_path"] and not matches(local, item):
                        continue  # The directory rename also changed embedded source paths.
                    self.include(name, local, "GitHub " + relative)
                    break
        # A public GitHub release can carry files too large to track in Git.
        tag = "dataset-v1"
        root = "Global-Nomad-Nexus/Web3AI4IO"
        release = scratch / "assets.json"
        if download(f"https://api.github.com/repos/{root}/releases/tags/{tag}", release, 2000000, optional=True):
            catalog = json.loads(release.read_text())
            if not catalog["draft"] and not catalog["prerelease"] and catalog["tag_name"] == tag:
                assets = {a["name"]: a for a in catalog["assets"] if a["state"] == "uploaded"}
                for name, item in self.records.items():
                    asset_name = name.replace("/", "__")
                    if name in self.origins or asset_name not in assets:
                        continue
                    asset = assets[asset_name]
                    if asset["size"] != item["bytes"] or asset.get("digest") not in (None, "sha256:" + item["sha256"]):
                        raise ValueError(f"Unexpected GitHub asset metadata for {asset_name}")
                    url = f"https://github.com/{root}/releases/download/{tag}/{asset_name}"
                    download(url, scratch / name, item["bytes"])
                    self.include(name, scratch / name, "GitHub Release dataset-v1")
        # If the author's original revision becomes public again, prefer its exact files.
        # No publisher token or personal credentials are sent to the upstream.
        probe = scratch / "upstream.json"
        if download(PERSONAL + "/release_manifest.json", probe, 1000000, optional=True):
            for name, item in self.records.items():
                if name in self.origins:
                    continue
                path = scratch / name
                if download(PERSONAL + "/" + name, path, item["bytes"], optional=True):
                    self.include(name, path, "Archived upstream de737621")
        for name, old in LEGACY.items():
            if name in self.origins:
                continue
            path = scratch / name
            download(f"{GITHUB}/{ARCHIVE}/data_pipeline/{old}", path, self.records[name]["bytes"])
            self.include(name, path, "GitHub " + ARCHIVE)
        for filename in VALIDATION_FILES:
            name = VALID + filename
            if name not in self.origins:
                path = scratch / name
                download(f"{GITHUB}/{VALIDATION}/Shilin/artifacts/external_validation/{filename}",
                         path, self.records[name]["bytes"])
                self.include(name, path, "GitHub " + VALIDATION)
        for name, item in self.records.items():
            if name.startswith(RED) and name not in self.origins:
                filename = Path(name).name
                if not filename.endswith(".gz"):
                    filename = filename.removeprefix("red_pump_")
                path = scratch / name
                url = f"{ZENODO}/{filename}/content"
                if not download(url, path, item["bytes"], optional=True):
                    download(f"https://zenodo.org/records/21383616/files/{filename}?download=1",
                             path, item["bytes"])
                self.include(name, path, "Zenodo 21383616 / " + filename)
        print(f"Verified {len(self.origins)} original files")

    def reconstruct(self, scratch):
        sys.path.insert(0, str(self.source / "dataset/src"))
        import pyarrow.parquet as pq
        from web3ai4io_dataset import build_events as ev, build_solana as sol
        dest = scratch / "rebuild"
        dest.mkdir()
        if not all(SOL + f + ".parquet" in self.origins for f in ("tokens","launches","lifecycle_events")):
            summary = sol.build_baseline({
                "launches": self.output / RED / "red_pump_2026_v1_launches.jsonl.gz",
                "outcomes": self.output / RED / "red_pump_2026_v1_outcomes.csv.gz"
            }, dest)
            print("Solana baseline", summary)
            if summary["baseline"]["joined_rows"] != 832941:
                raise ValueError("Unexpected Solana cohort")
        pools, _ = sol.build_pool_windows(self.output / VALID / VALIDATION_FILES[0], dest)
        horizons, _ = sol.build_horizons(self.output / VALID / VALIDATION_FILES[1], dest)
        # The restricted metadata export never leaves the temporary directory.
        aux = scratch / "pool_metadata.csv"
        meta_url = f"{GITHUB}/{ARCHIVE}/Shilin/artifacts/external_validation/pumpfun_coin_metadata.csv"
        if ((dest / "lifecycle_events.parquet").is_file() and SOL + "coverage_ledger.parquet" not in self.origins
                and download(meta_url, aux, 20000000, optional=True)):
            meta, _ = sol.build_metadata(aux, dest)
            swaps = {m for m, items in horizons.items()
                     if any((r["decoded_trade_count"] or 0) > 0 for r in items)}
            if len(swaps) == 294:
                sol.build_coverage(dest, meta, pools, swaps, horizons)
        for path in sorted(dest.glob("*.parquet")):
            if path.name == "token_metadata.parquet":
                continue
            if SOL + path.name not in self.origins:
                self.include(SOL + path.name, path, "Solana builder, checked against v1", required=False)

        # These three tables are explicitly recorded as empty in the original releases.
        from web3ai4io_dataset import build_crosschain as cross
        for chain in ("base", "bnb", "tron"):
            name = f"canonical/v1/{chain}/token_state_snapshots/part-00000.parquet"
            table = json.loads((self.output / f"metadata/{chain}_core.json").read_text())["tables"]["token_state_snapshots"]
            if name not in self.origins and table["rows"] == 0 and table["sha256"] == self.records[name]["sha256"]:
                candidate = scratch / "snapshots" / name
                cross.write_table(candidate, [], cross.SCHEMAS["token_state_snapshots"])
                self.include(name, candidate, "Recorded empty table, checked against v1")

        events = ev.load_rows(self.output / "metadata/event_registry.json", "events")
        evidence = ev.load_rows(self.output / "metadata/event_evidence.json", "evidence")
        # Replay the archived evidence references only. A digest is not a new activation check.
        for row in evidence:
            key = row["source_path"]
            if key.startswith("data/canonical/"):
                row["source_sha256"] = self.records[key.removeprefix("data/")]["sha256"]
            elif key.startswith("data_pipeline/releases/v1/"):
                row["source_sha256"] = digest(self.output / "metadata" / Path(key).name)
            elif key in ("Shilin/configs/pumpswap_case.json",
                         "Shilin/artifacts/tables/clanker_base_event_validation_summary.json"):
                local = scratch / key
                download(f"{GITHUB}/{ARCHIVE}/{key}", local, 2000000)
                row["source_sha256"] = digest(local)
            else:
                raise ValueError("Unrecognized evidence reference")
        tables = ev.materialize(events, evidence)
        ev.export_csv(dest / "events.csv", *tables)
        if "metadata/events.csv" not in self.origins:
            self.include("metadata/events.csv", dest / "events.csv", "Event export checked against v1")
        for name, table in zip(["event_registry.parquet", "event_evidence.parquet"], tables):
            key = "canonical/v1/events/" + name
            if key not in self.origins:
                pq.write_table(table, dest / name, compression="zstd")
                self.include(key, dest / name, "Event serialization checked against v1", required=False)

    def report(self):
        shutil.copyfile(self.source / MANIFEST, self.output / "release_manifest.json")
        with (self.output / "availability.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["dataset_path", "status", "bytes", "sha256", "source"])
            for name, item in sorted(self.records.items()):
                status = "verified" if name in self.origins else "missing"
                writer.writerow([name, status, item["bytes"], item["sha256"], self.origins.get(name, "")])
        header = ["---", "pretty_name: Web3AI4IO multichain launchpad archive", "license: cc-by-4.0",
                  "tags: [web3, solana, base, bnb-chain, tron, launchpads]", "configs:"]
        paths = ["metadata/events.csv"] + sorted(k for k in self.origins if k.endswith(".parquet")
                                                     and "token_state_snapshots" not in k)
        for path in paths:
            config = path.removeprefix("canonical/v1/").split(".")[0].removesuffix("/part-00000").replace("/", "_")
            header.append(f"- config_name: {config}")
            if path == paths[0]:
                header.append("  default: true")
            header.extend(["  data_files:", "  - split: train", "    path: " + path])
        count = len(self.origins)
        total = len(self.records)
        status = "Complete" if count == total else "Partial"
        body = Path(__file__).with_name("CARD.md").read_text()
        text = "\n".join(header) + "\n---\n\n" + body.replace("@STATUS@", f"{status} archive · {count} of {total} files verified")
        (self.output / "README.md").write_text(text)
        print(status, count, "of", total, "verified")
        for name in sorted(self.records.keys() - self.origins.keys()):
            print("Unavailable:", name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    release = Release(ROOT, args.output)
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        release.restore(scratch)
        release.reconstruct(scratch)
        release.report()
