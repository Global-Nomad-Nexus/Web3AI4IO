"""Offline tests for publication. No Hub credentials or bulk data required."""

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sync_huggingface as sync


def remote(data, lfs=False):
    return SimpleNamespace(size=len(data), blob_id=sync.git_hash(data),
                           lfs=SimpleNamespace(sha256=hashlib.sha256(data).hexdigest()) if lfs else None)


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.build = self.root / "build"
        self.build.mkdir()
        (self.build / "launches.csv").write_bytes(b"count\n1\n")
        self.batch = ("run-123", sync.artifact_files(self.build))
        manifest = (sync.SOURCE / "release_manifest.json").read_bytes()
        self.files = {"release_manifest.json": remote(manifest), "README.md": remote(sync.card({}))}
        for row in json.loads(manifest)["files"]:
            self.files[row["dataset_path"]] = SimpleNamespace(
                size=row["bytes"], blob_id=None, lfs=SimpleNamespace(sha256=row["sha256"]))
        self.api = Mock()
        self.api.dataset_info.side_effect = self.info
        self.api.create_commit.side_effect = self.commit
        (self.root / "README.md").write_bytes(sync.card({}))
        self.api.hf_hub_download.return_value = str(self.root / "index.json")

    def info(self, *args, **kwargs):
        return SimpleNamespace(sha="base" if kwargs["revision"] == "main" else kwargs["revision"], siblings=[
            SimpleNamespace(rfilename=name, **vars(item)) for name, item in self.files.items()
        ])

    def commit(self, **kwargs):
        self.assertEqual(kwargs["parent_commit"], "base")
        self.assertEqual(kwargs["repo_type"], "dataset")
        for operation in kwargs["operations"]:
            name, data = operation.path_in_repo, operation.path_or_fileobj
            self.assertTrue(name.startswith("updates/") or name == "README.md")
            if isinstance(data, Path):
                data = data.read_bytes()
            if name == sync.INDEX:
                (self.root / "index.json").write_bytes(data)
            if name == "README.md":
                (self.root / name).write_bytes(data)
            self.files[name] = remote(data, lfs=name.endswith(".parquet"))
        self.api.hf_hub_download.side_effect = lambda repo, name, **kw: self.root / Path(name).name
        return SimpleNamespace(oid="result")

    def run_sync(self, batches, publish=True):
        with patch.object(sync.subprocess, "check_output", return_value="a" * 40):
            sync.sync(self.api, SimpleNamespace, batches, publish)

    def test_dry_run_and_idempotent_publish(self):
        self.run_sync([self.batch], publish=False)
        self.api.create_commit.assert_not_called()
        self.run_sync([self.batch])
        self.run_sync([self.batch])
        self.run_sync([])
        self.assertEqual(self.api.create_commit.call_count, 1)
        self.assertIn("updates/run-123/launches.csv", self.files)

    def test_daily_inventory_is_immutable_across_runs(self):
        for chain in ("base", "bnb", "tron", "coverage"):
            (self.root / f"{chain}.csv").write_bytes(b"chain,day\n")
        assets = {p.name: (*sync.file_hashes(p)[:2], p) for p in self.root.glob("*.csv")}
        batch = ("daily-2026-12-17", assets)
        self.run_sync([batch])
        self.run_sync([batch])
        self.assertEqual(self.api.create_commit.call_count, 1)
        self.assertIn("Daily contract events", (self.root / "README.md").read_text())

    def test_only_card_changes(self):
        self.files["README.md"] = remote(b"older card")
        self.run_sync([])
        ops = self.api.create_commit.call_args.kwargs["operations"]
        self.assertEqual([op.path_in_repo for op in ops], ["README.md"])

    def test_changed_batch_and_remote_drift_fail_closed(self):
        self.run_sync([self.batch])
        (self.build / "launches.csv").write_bytes(b"count\n2\n")
        with self.assertRaisesRegex(ValueError, "immutable"):
            self.run_sync([("run-123", sync.artifact_files(self.build))])
        self.files["updates/run-123/launches.csv"] = remote(b"count\n3\n")
        with self.assertRaisesRegex(ValueError, "content changed"):
            self.run_sync([])
        self.assertEqual(self.api.create_commit.call_count, 1)

    def test_original_source_layout_is_compatible(self):
        name = "release_manifest.json"
        original = json.loads((sync.SOURCE / name).read_bytes())
        original["files"][0]["source_path"] = "data_pipeline/old-name"
        payload = json.dumps(original).encode()
        (self.root / name).write_bytes(payload)
        self.files[name] = remote(payload)
        self.api.hf_hub_download.return_value = str(self.root / name)
        self.run_sync([], publish=False)
        self.api.hf_hub_download.assert_called_once_with(
            sync.DATASET, name, repo_type="dataset", revision="base")
        self.api.create_commit.assert_not_called()

    def test_manifest_changes_other_than_source_paths_are_rejected(self):
        name = "release_manifest.json"
        for field in ["sha256", "bytes", "dataset_path", "role", "release"]:
            with self.subTest(field=field):
                manifest = json.loads((sync.SOURCE / name).read_bytes())
                record = manifest if field == "release" else manifest["files"][0]
                record[field] = "changed"
                payload = json.dumps(manifest).encode()
                (self.root / name).write_bytes(payload)
                self.files[name] = remote(payload)
                self.api.hf_hub_download.return_value = str(self.root / name)
                with self.assertRaises(ValueError):
                    self.run_sync([self.batch])
        self.api.create_commit.assert_not_called()

    def test_incomplete_v1_blocks_publication(self):
        self.files.pop("metadata/events.csv")
        with self.assertRaisesRegex(ValueError, "v1 file"):
            self.run_sync([self.batch])
        self.api.create_commit.assert_not_called()

    def test_releases_are_filtered_and_not_downloaded_twice(self):
        tag = "dataset-2026-12-18"
        body = b"example"
        asset = dict(id=1, name="part.parquet", state="uploaded", size=len(body),
                     digest="sha256:" + hashlib.sha256(body).hexdigest())
        release = dict(tag_name=tag, draft=False, prerelease=False, id=123)
        with patch.object(sync, "github_pages", side_effect=[
            [release, dict(release, draft=True), dict(release, tag_name="v1.0")],
            [asset, dict(asset, name="secret.txt")],
        ]):
            batches = list(sync.releases())
        self.assertEqual(list(batches[0][1]), ["part.parquet"])
        self.assertEqual(len(batches), 1)
        with patch.object(sync, "download", side_effect=lambda _, path: path.write_bytes(body)) as get:
            self.run_sync(batches)
            self.run_sync(batches)
            get.assert_called_once()
        self.assertEqual(self.api.create_commit.call_count, 1)

    def test_bad_release_digest_cannot_publish_partial_batch(self):
        with patch.object(sync, "download", side_effect=lambda _, path: path.write_bytes(b"bad")):
            with self.assertRaisesRegex(ValueError, "integrity"):
                self.run_sync([self.batch, ("dataset-2026-12-18", {"x.csv": (3, "0" * 64, 1)})])
        self.api.create_commit.assert_not_called()

    def test_artifact_rejects_links_and_extra_files(self):
        link = self.build / "leak.csv"
        link.symlink_to(self.root / "index.json")
        with self.assertRaises(ValueError):
            sync.artifact_files(self.build)
        link.unlink()
        (self.build / "runner.py").touch()
        with self.assertRaises(ValueError):
            sync.artifact_files(self.build)

    def test_same_size_git_file_drift_blocks_publication(self):
        name = "metadata/events.csv"
        data = b"x" * self.files[name].size
        self.files[name] = remote(data)
        (self.root / "events.csv").write_bytes(data)
        self.api.hf_hub_download.return_value = str(self.root / "events.csv")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            self.run_sync([self.batch])
        self.api.create_commit.assert_not_called()

    def test_plan_cannot_overwrite_original_data(self):
        with patch.object(sync, "prepare", return_value=({}, {"metadata/events.csv": b"x"})):
            with self.assertRaisesRegex(ValueError, "protected path"):
                self.run_sync([])
        self.api.create_commit.assert_not_called()

    def test_unexpected_hub_edit_detected_after_commit(self):
        def edit(**kwargs):
            result = self.commit(**kwargs)
            item = self.files["metadata/events.csv"]
            self.files["metadata/events.csv"] = remote(b"x" * item.size)
            return result

        self.api.create_commit.side_effect = edit
        with self.assertRaisesRegex(ValueError, "Published paths"):
            self.run_sync([self.batch])

    def test_card_readback_is_required(self):
        def corrupt(**kwargs):
            result = self.commit(**kwargs)
            (self.root / "README.md").write_bytes(b"stale")
            return result

        self.api.create_commit.side_effect = corrupt
        with self.assertRaisesRegex(ValueError, "Downloaded file differs"):
            self.run_sync([self.batch])

    def test_orphan_in_existing_index_blocks_publication(self):
        self.run_sync([self.batch])
        self.files["updates/run-456/other.csv"] = remote(b"orphan")
        with self.assertRaisesRegex(ValueError, "Unindexed"):
            self.run_sync([])
        self.assertEqual(self.api.create_commit.call_count, 1)


class CollectionTests(unittest.TestCase):
    def test_utc_grace_catchup_and_deduplication(self):
        d = sync.daily
        now = d.datetime(2026, 12, 18, 1, 59, tzinfo=d.timezone.utc)
        self.assertEqual(d.pending_days({}, now), [])
        self.assertEqual(d.pending_days({}, now.replace(hour=2)), [d.START])
        index = {"daily-2026-12-17": {}, "run-9": {}}
        self.assertEqual(d.pending_days(index, now.replace(hour=3)), [])
        self.assertEqual(d.pending_days(index, now + 6*d.DAY), [d.START + d.DAY, d.START + 2*d.DAY])
        with self.assertRaises(ValueError):
            d.pending_days({"daily-2026-12-18": {}}, now + 6*d.DAY)

    def test_boundary_includes_first_of_repeated_timestamps(self):
        def call(method, params):
            n = int(params[0], 16)
            return {"number": hex(n), "timestamp": hex(n // 3), "hash": "0x" + "a"*64}
        self.assertEqual(sync.daily.boundary(call, 101, (700, 233, ""))[0], 303)

    def test_token_fields_and_removed_logs(self):
        d = sync.daily
        token = "ab" * 20
        address = "0" * 24 + token
        for chain in d.CHAINS:
            contract, events = next(iter(d.CHAINS[chain][3].items()))
            log = dict(address=contract, topics=[next(iter(events)), "0x"+address],
                       blockNumber="0xa", blockTimestamp=hex(1797465600), logIndex="0x1", data="0x"+("0"*64 if chain=="bnb" else "")+address,
                       blockHash="0x"+"e"*64, transactionHash="0x"+"d"*64)
            row = d.event_row(chain, d.START, log, 10, 11)
            self.assertEqual(row[3], ("41" if chain == "tron" else "0x") + token)
            for bad in [dict(log, removed=True), dict(log, blockNumber="0xc")]:
                with self.assertRaises(ValueError):
                    d.event_row(chain, d.START, bad, 10, 11)

    def test_full_page_is_split_into_non_overlapping_ranges(self):
        call = Mock(side_effect=[[{}] * 1000, ["a"], ["b"]])
        self.assertEqual(list(sync.daily.scan_logs(call, "contract", ["topic"], 3, 6)), ["a", "b"])
        queries = [args.args[1][0] for args in call.call_args_list]
        self.assertEqual([(q["fromBlock"], q["toBlock"]) for q in queries],
                         [("0x3", "0x6"), ("0x3", "0x4"), ("0x5", "0x6")])

    def test_no_commit_after_collection_failure(self):
        api = Mock()
        api.dataset_info.return_value = SimpleNamespace(sha="base", siblings=[])
        with contextlib.redirect_stdout(io.StringIO()), patch.object(sync, "verify_baseline"), \
                patch.object(sync.daily, "pending_days", return_value=[sync.daily.START]), \
                patch.object(sync.daily, "collect", side_effect=RuntimeError("incomplete")):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                sync.sync(api, SimpleNamespace, [], True, collect=True)
        api.create_commit.assert_not_called()

    def test_cross_day_hash_mismatch_prevents_publication(self):
        d = sync.daily
        api = Mock()
        api.dataset_info.return_value = SimpleNamespace(sha="base", siblings=[])

        def collect(day, folder):
            folder.mkdir()
            end = "a" * 64
            start = "b" * 64
            csv = "utc_day,chain,first_block,first_hash,exclusive_end_block,exclusive_end_hash\n"
            block = (day - d.START).days
            for chain in d.CHAINS:
                csv += f"{day},{chain},{block},0x{start},{block+1},0x{end}\n"
            (folder / "coverage.csv").write_text(csv)

        with contextlib.redirect_stdout(io.StringIO()), patch.object(sync, "verify_baseline"), \
                patch.object(d, "pending_days", return_value=[d.START, d.START + d.DAY]), \
                patch.object(d, "collect", side_effect=collect):
            with self.assertRaisesRegex(ValueError, "boundaries"):
                sync.sync(api, SimpleNamespace, [], True, collect=True)
        api.create_commit.assert_not_called()

    def test_archive_continues_short_pages_and_excludes_end_block(self):
        d = sync.daily
        def block(n):
            return {"header": {"number": n, "timestamp": n, "hash": "0x"+"a"*64},
                    "logs": [{"logIndex": 0}]}
        first, end = (1, 1, "0x"+"a"*64), (4, 4, "0x"+"a"*64)
        with patch.object(d, "archive_page", side_effect=[[block(1)], [block(2), block(4)]]) as read:
            logs = list(d.archive_logs({}, first, end, 10))
            self.assertEqual([r["blockNumber"] for r in logs], ["0x1", "0x2"])
            self.assertEqual(read.call_args.args[0]["fromBlock"], 2)
        with patch.object(d, "archive_page", return_value=[block(1), block(4)]):
            with self.assertRaisesRegex(ValueError, "disagree"):
                list(d.archive_logs({}, first, (4, 4, "0x"+"b"*64), 10))
