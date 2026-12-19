# Maintain the organization dataset

[Workflow](../workflows/publish-dataset.yml) · [Organization dataset](https://huggingface.co/datasets/global-nomad-nexus/web3ai4io-multichain-launchpad) · [Release inventory](../../dataset/huggingface/release_manifest.json)

Changes to the publisher, `dataset/` or `data/` on main trigger a sync. A daily check runs at 04:43 UTC. The Actions tab also accepts manual runs. Clear the publish checkbox to see a dry run. Only the named workflow on main has the Hub trusted publisher identity. It never writes to the original personal repository.

## Supply missing v1 files

1. Look up the path, byte count and SHA-256 in the release inventory. Keep the v1 sample and release definitions fixed.
2. Use the original `source_path`, or place the file under `dataset/huggingface/files/<dataset_path>`. Only use public GitHub for redistributable material.
3. For files too large to commit, an alternative is a non-draft, non-prerelease GitHub Release with tag `dataset-v1`. Replace every slash in `dataset_path` with two underscores to name the asset. For example, `canonical/v1/base/launches/part-00000.parquet` becomes `canonical__v1__base__launches__part-00000.parquet`. After uploading, use a manual run or wait for the daily check.
4. Inspect `availability.csv` on the Hub and the publication receipt. Unavailable rows identify gaps in the snapshot. The record for a zero-row table must match both the source schema and the recorded file digest.

Only manifest entries are accepted. A changed upstream file, unexplained deletion, external edit or concurrent commit can stop publication. Check the run and resolve the difference before retrying. Do not replace a historical hash simply to make a new export pass.

## Reconstruction scope

The four-chain snapshot uses the repository builders with PyArrow 25.0.1. Historical metadata uses exact source revisions where embedded paths changed during a rename. Zenodo provides two RED PUMP input files and four companion files. For the coverage ledger the runner checks the set of mints with positive decoded counts against the expected 294 and requires the resulting Parquet to reproduce byte for byte. The metadata intermediate stays on the runner. The historical event export uses stored file digests for the referenced chain tables and therefore does not independently establish the Base activation boundary.

This workflow only synchronizes the release. It does not collect new live chain events or publish decoded windows as complete observations.
