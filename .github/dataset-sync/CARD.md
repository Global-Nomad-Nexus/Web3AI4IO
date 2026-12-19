# Web3AI4IO multi-chain launchpad data

**@STATUS@** · [File availability and checksums](availability.csv) · [Full v1 inventory](release_manifest.json)

This organization snapshot follows the [GitHub v1 release inventory](https://github.com/Global-Nomad-Nexus/Web3AI4IO/blob/main/dataset/huggingface/release_manifest.json).
Use only rows marked `verified` in the availability table. Missing files indicate unavailable inputs. A missing file says nothing about the presence of transactions or launches.
The [publication receipt](github-snapshot.json) identifies the exact GitHub commit used. All supplied v1 files match the published byte counts and SHA-256 digests.

## Reading the tables

Select a table using the dataset configuration. The default [events CSV](metadata/events.csv) lists the four event candidates. The event records preserve the original eligibility decisions and evidence hashes. Re-creating that export from the registry does not repeat the original Base activation check.
`train` denotes the entire table. The dataset provides no statistical train/test split.

| Original v1 scope | Interpretation |
| --- | --- |
| Solana / Pump.fun and PumpSwap | 832,941 terminal labels for launch records from the RED PUMP cohort. The limited swap sample covers 294 mints. |
| Base / Clanker | 62,618 launches during the original observation window. |
| BNB Chain / Four.meme | 1,593,679 launches through the recorded snapshot block. |
| TRON / SunPump | 104,548 launches through the original collection cutoff. |

The original Base, BNB Chain and TRON `token_state_snapshots` files have **zero rows** by design. They preserve the original schema and are excluded from the preview configurations. These are historical reference counts. Consult the [file list](availability.csv) before assuming a chain's bulk records are present. Windows, contract scopes and observation units differ. Keep the chain identifier when linking records.

## Solana review and limitations

Arati Kamat's [RED-PUMP-2026-v1, version 1.2](https://doi.org/10.5281/zenodo.21383616), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), supplies the archived launch and outcome data. The [updated record](https://doi.org/10.5281/zenodo.20633486) supersedes some interpretations of this historical version.
**The 1,651 records labelled `graduated` reflect the collector's definition.** Do not interpret those labels as confirmed protocol migrations or infer a platform graduation rate from them. The archive retains the labels for reproducibility.
Pool windows measure transaction proxies. Pagination limits make the decoded volumes lower bounds. No token has complete decoded coverage at all three 1-, 7- and 30-day horizons. Manual source review remains open.

## Provenance and maintenance

The original manifest controls which files can be restored. The publisher reads the GitHub checkout, then checks the GitHub Release named `dataset-v1`, archived source revisions, the original public dataset when available, and the cited Zenodo archive. An exact digest match is required for reconstructed Parquet and CSV files.
The original v1 dataset card specifies CC BY 4.0. Retain attribution and any upstream terms. The [project documentation](https://github.com/Global-Nomad-Nexus/Web3AI4IO/tree/main/dataset) explains coverage and exclusions. The snapshot excludes token metadata tables, private working files and social message archives.
