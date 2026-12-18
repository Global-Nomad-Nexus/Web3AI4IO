# Reproduce the results

Use the archived summaries to rebuild the study tables and charts. You can do this without a blockchain node, an AI account or a copy of the manuscript.

## Quick start

Install [uv](https://docs.astral.sh/uv/) and GNU Make. From the repository root, run

```sh
uv sync --frozen
make reproduce
```

The lockfile supports Python 3.11–3.14. The first sync may download Python and packages. Subsequent builds run offline. A successful build ends with `Rebuilt outputs checked` and the output directory.

| Goal | Command | What to expect |
| --- | --- | --- |
| Check the saved release | `make verify` | SHA-256 checks, statistical tests, identity scan, model record checks and offline publication tests |
| Rebuild tables | `make tables` | Two LaTeX files in `reproduction/build/tabs/` |
| Redraw figures | `make figures` | Nine charts in PDF, PNG and SVG, plus the overview in SVG and PNG under `reproduction/build/figs/` |
| Run all three steps | `make reproduce` | Checks the release first, then compares both rebuilt tables byte for byte and checks the expected figure files |

The [result index](../reproduction/artifact_manifest.csv) maps each claim to its inputs and script. Its `paper/` paths correspond to `reproduction/build/` for the local build. The legacy pilot chart is included for comparison. The conceptual overview is copied from its source files. Plot rendering can vary across systems.

If a checksum fails, restore the affected file from the same revision. Only maintainers preparing a new release should use `make archive` to refresh inputs or `make manifest` to replace the saved reference tables and digests.

## Verify a dataset download

The [dataset card](../dataset/huggingface/README.md) describes the [Hugging Face dataset](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad). If you have access, record its revision and download the snapshot with its original paths. From the GitHub repository run

```sh
python3 dataset/scripts/verify_download.py /path/to/download
```

The checker reads each of the 84 entries in the [v1 manifest](../dataset/huggingface/release_manifest.json). It reports missing files and size or SHA-256 mismatches. It never downloads or changes data. To check just the spreadsheet, append `metadata/events.csv` to the command.

Keep the snapshot’s own metadata with the data. Three files in this code tree differ from the v1 download digests — `source_registry.json`, `event_evidence.json` and `solana_core.json`. The per-table digests for all 33 Parquet files agree between the local release descriptions and the download manifest. Checking the files themselves requires the snapshot.

## What the checks establish

The workflow verifies the stored counts and estimates. It does not collect new blockchain records, re-estimate causal effects or send new model requests.

- The [pilot](../reproduction/archived/application/agent_provenance.json) preserves 80 responses. The stored prompt hashes differ from the current templates. The original request bodies cannot be reconstructed exactly.
- The [PumpSwap evaluation](../reproduction/archived/application/agentic_v2/) contains 714 registered calls. The [Telegram evaluation](../reproduction/archived/application/telegram_replication/) contains 60. Both provide parsed responses and scores without raw provider responses.
- The [five simulation studies](../identification/experiments/) test methods against known effects. Full runs can take hours or days. The fourth also requires R. Their saved [summaries](../reproduction/archived/calibration/) drive the charts.

## Optional manuscript build

Only use this target with a separate manuscript source tree. It writes figures and tables into that tree, checks the manuscript text and figure references, then runs LaTeX.

```sh
make all PAPER=/path/to/paper
```

This requires `neurips_2026.tex`, Chrome or Chromium, Poppler utilities and a TeX installation with `latexmk`. Use `make verify-paper PAPER=/path/to/paper` to check an existing build. Use `make teaser` for the print-ready overview alone. The environment variable `WEB3AI4IO_PAPER_DIR` overrides the output location for individual generators.

## Repository guide

| Folder | Contents |
| --- | --- |
| [reproduction](../reproduction/) | Archived evidence, figure and table scripts, checksums and tests |
| [dataset](../dataset/) | Builders, field definitions, source registry and release manifests |
| [data/external](../data/external/) | Source notes and locations for local inputs |
| [identification](../identification/) | Event eligibility, comparisons and simulations |
| [application](../application/) | Market analyses, model prompts and scoring |
| [docs](./) | [Data guide](data.md), [findings](findings.md) and [citation](publications/README.md) |
