"""The ordered set of frozen inputs and references covered by checksums.sha256."""

import hashlib
from pathlib import Path

from paths import ARCHIVED, GENERATED, MANIFEST, REPRO


def reference_files() -> dict[str, Path]:
    paths = [p for p in sorted(ARCHIVED.rglob("*")) if p.is_file() and p.name != "index.json"]
    paths.extend([
        GENERATED / "tab_data_scope.tex",
        GENERATED / "tab_claim_evidence.tex",
        REPRO / "scope.json",
        MANIFEST,
        REPRO / "figures/teaser_figure_original.svg",
        REPRO / "figures/teaser_figure_original.png",
    ])
    return {p.relative_to(REPRO).as_posix(): p for p in paths}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
