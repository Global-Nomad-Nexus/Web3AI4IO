"""Guard the public workflow and its saved reference files."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "reproduction"))
sys.path.insert(0, str(ROOT / "dataset" / "scripts"))
import verify
from verify_download import MANIFEST, verify as verify_download


def test_rebuilt_tables_match_reference(tmp_path, monkeypatch):
    monkeypatch.setattr(verify, "PAPER", tmp_path)
    tables = tmp_path / "tabs"
    tables.mkdir()
    (tables / "tab_data_scope.tex").write_text("changed")
    errors = []
    verify.check_artifact_manifest(errors, built=True, paper=False)
    assert "rebuilt table differs from reference: tab_data_scope.tex" in errors
    assert any("tab_claim_evidence.tex" in message for message in errors)
    assert any("fig_event_study.pdf" in message for message in errors)


def test_checksum_drift_is_detected(tmp_path, monkeypatch):
    checksum = tmp_path / "checksums.sha256"
    original = verify.CHECKSUMS.read_text().splitlines()
    checksum.write_text("\n".join(["0" * 64 + original[0][64:]] + original[2:]))
    monkeypatch.setattr(verify, "CHECKSUMS", checksum)
    errors = []
    verify.check_checksums(errors)
    assert any("checksum mismatch" in e for e in errors)
    assert any("missing checksum" in e for e in errors)


@pytest.mark.skipif((ROOT / "PACKAGE_MANIFEST.sha256").exists(), reason="Download metadata is excluded from the review mirror")
def test_v1_table_digests_and_card():
    manifest = json.loads(MANIFEST.read_text())
    card = (MANIFEST.parent / "README.md").read_text()
    records = [e for e in manifest["files"] if e["dataset_path"].endswith(".parquet")]
    assert len(records) == 33
    assert len(manifest["files"]) == manifest["file_count"] == 84
    assert sum(e["bytes"] for e in manifest["files"]) == manifest["total_bytes"]
    for entry in records:
        _, _, chain, table, *_ = entry["dataset_path"].split("/")
        table = table.removesuffix(".parquet")
        info = json.loads((ROOT / "dataset" / "releases" / "v1" / f"{chain}_core.json").read_text())
        if chain == "events":
            record = info["events" if table == "event_registry" else table]
        else:
            record = info["tables"][table]
        assert record["sha256"] == entry["sha256"]
        if table in {"launches", "pools", "decoded_swaps"}:
            assert f"{record['rows']:,}" in card


def test_snapshot_verification(tmp_path):
    path = tmp_path / "example.csv"
    path.write_bytes(b"abc")
    entry = {"dataset_path": path.name, "bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}
    manifest = {"files": [entry], "file_count": 1, "total_bytes": 3}
    assert not verify_download(tmp_path, manifest, [])
    path.write_bytes(b"xyz")
    assert verify_download(tmp_path, manifest, [path.name]) == ["SHA-256 mismatch: example.csv"]
    assert verify_download(tmp_path, manifest, ["unknown"]) == ["Not in v1 manifest: unknown"]


def test_checksum_list_matches_frozen_files():
    expected = "".join(f"{verify.sha256(p)}  {name}\n" for name, p in verify.reference_files().items())
    assert verify.CHECKSUMS.read_text() == expected


def test_invalid_checksum_entries_are_rejected(tmp_path, monkeypatch):
    checksum = tmp_path / "checksums.sha256"
    original = verify.CHECKSUMS.read_text()
    checksum.write_text(original + original.splitlines()[0] + "\nbad\n" + "0" * 64 + "  ../other\n")
    monkeypatch.setattr(verify, "CHECKSUMS", checksum)
    errors = []
    verify.check_checksums(errors)
    assert [error.split()[0] for error in errors] == ["duplicate", "malformed", "unexpected"]


@pytest.mark.parametrize("name", ["../data", "/tmp/file", "a//b", "updates/x", "README.md", "a\\b"])
def test_invalid_manifest_paths_fail_before_reading(tmp_path, name):
    entry = {"dataset_path": name, "bytes": 0, "sha256": "0" * 64}
    with pytest.raises(ValueError):
        verify_download(tmp_path, {"files": [entry], "file_count": 1, "total_bytes": 0}, [])
