# Publish dataset updates from GitHub

The [sync workflow](../.github/workflows/sync-huggingface.yml) sends the [dataset card](../dataset/huggingface/README.md) and new data batches to the existing [Hugging Face dataset](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad). It runs on a GitHub-hosted machine. The computer that pushed the code can be offline.

## Enable once

1. In the [dataset settings](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad/settings), add a [Trusted Publisher](https://huggingface.co/docs/hub/trusted-publishers) for GitHub Actions. Select write access to this dataset only. Set all three restrictions below.
2. Once the workflow is on `main`, open [Actions](https://github.com/Global-Nomad-Nexus/Web3AI4IO/actions/workflows/sync-huggingface.yml), choose **Run workflow** on `main` and leave **Write verified changes** unchecked. Inspect the proposed paths and confirm the dataset and all matching releases are intended for publication.
3. To enable automatic writes, set the [repository variable](https://github.com/Global-Nomad-Nexus/Web3AI4IO/settings/variables/actions) `HF_SYNC_ENABLED` to `true`. Run the workflow with the box checked for the initial sync. Remove the variable to stop future automatic writes.

| Trusted publisher field | Required value |
| --- | --- |
| Repository | `Global-Nomad-Nexus/Web3AI4IO` |
| Branch | `main` |
| Workflow | `sync-huggingface.yml` |

GitHub exchanges an OpenID Connect identity for a short-lived Hub token. No personal access token is stored. Protect changes to the workflow and publication scripts on the main branch. Confirm that the first manual run reaches the Hub check and that the queued jobs run serially. [GitHub concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) uses `queue: max` to keep pending builds. The dry run reads the Hub and checks new files on the runner without committing.

## Daily collection

At **03:37 UTC** the same workflow checks for missing UTC days from **17 December 2026** onwards. The `HF_SYNC_ENABLED` and `HF_COLLECT_ENABLED` repository variables must both equal `true`. Set the latter to `false` to pause scheduled collection while keeping ordinary sync active. The runner uses public read-only JSON-RPC for finalized boundaries and Base and TRON logs. BNB logs come from the [SQD finalized archive](https://docs.sqd.dev/en/portal/evm/api) with both boundary hashes cross-checked against PublicNode. The job uses the existing Trusted Publisher and temporary storage. No long-lived API key, local machine or public data artifact is needed.

| File inside `updates/daily-YYYY-MM-DD/` | Source and scope |
| --- | --- |
| `base.csv` | Clanker v4 factory on Base, TokenCreated |
| `bnb.csv` | Four.meme V1 and V2 managers, TokenCreate, TradeStop and LiquidityAdded |
| `tron.csv` | SunPump on TRON, TokenCreate, TokenLaunched and NewImplementation |
| `coverage.csv` | One row per network with endpoint, block boundaries and hashes, contract and topic filters, query span, count, CSV SHA-256 and source commit |

The new series covers these [fixed contracts](../dataset/src/web3ai4io_dataset/contracts.py). It has a gap after the historical sample. Solana remains frozen until a comparable RED PUMP feed is available. These observations describe contract events. Reconstructing the v1 research tables would also require the original cohort rules and enrichment steps. Public providers can omit logs or throttle requests. The hashes establish exactly which data were used, without proving that an upstream provider returned every log.

Each event includes the UTC day, block timestamp (seconds), chain, event, token, block number and hash, transaction hash, log index, contract, original topics (separated by `|`) and ABI data. Treat token addresses as text. TRON uses hex with prefix `41`, EVM chains use `0x`. Upgrades have no token. Identify events by chain, block hash, transaction hash and log index. A header-only file means a completed query returned zero matching logs. A missing day means coverage is unavailable.

### Repeat a daily observation

1. Pin the Hub revision and look up the day in [the batch index](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad/blob/main/updates/index.json). Check each downloaded file against the recorded SHA-256. This snapshot is the reproducible input even if an RPC provider later changes its archive.
2. For a fresh independent query, check out the Git commit in `coverage.csv`. In an isolated environment with Python 3.12 run `python dataset/scripts/collect_daily.py 2026-12-17 /tmp/replay-2026-12-17`, using a new output directory. Compare boundary hashes, counts and CSV digests. The query starts at the first block of the UTC day and stops before the first block of the next day. Both boundaries must be finalized and are checked again after reading logs. The next day must begin at the previous exclusive end block with the same hash on every chain.
3. To preview missing days on GitHub, run **Sync Hugging Face dataset** on `main` with **Collect missing complete UTC days** checked and **Write verified changes** unchecked. Select both for a manual catch-up. Only days closed for at least two hours qualify. The published index determines the next day. Each run collects at most two consecutive days and commits all three networks together. No new days means no new daily files.

A failed query, inconsistent boundary or incomplete batch stops publication. Retry the workflow after the provider recovers. For a failure after the Hub commit, check the Hub revision and repeat the dry run first. A published day cannot be replaced. Use a new, clearly documented correction release if needed. Check the [Actions history](https://github.com/Global-Nomad-Nexus/Web3AI4IO/actions/workflows/sync-huggingface.yml) periodically. [GitHub can disable public repository schedules](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows) after 60 days without repository activity.

## Choose one source for each batch

**GitHub Releases.** Publish a non-prerelease with a tag such as `dataset-2026-12-18` or `dataset-2026-12-18-b`. Only attach CSV and Parquet files you intend to share. Each matching file is included automatically. Upload all parts before publishing. Keep filenames simple, such as `solana-launches-2026-12.csv`. Only names starting with a letter or digit and containing ASCII letters, digits, underscores, periods and hyphens are eligible. Use lowercase extensions. The workflow checks the byte count and SHA-256 supplied by GitHub.

**GitHub Actions.** A producer named `Build dataset` in `.github/workflows/build-dataset.yml` can pass its files directly to the sync job. Run it on `main` via a push, schedule or manual dispatch. After the producer validates the data, add this final step. The folder should contain only approved CSV or Parquet files in a single level.

```yaml
- name: Hand off validated data
  uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7
  with:
    name: hf-dataset
    path: ${{ runner.temp }}/approved-data/
    if-no-files-found: error
    retention-days: 2
```

The sync job checks the successful upstream run and consumes its artifact as data. It never runs code from the artifact. The producer must supply the observations and validate their scientific meaning. Pick one route for a batch so that it is not published twice under different identifiers.

## What changes on the Hub?

| GitHub source | Hugging Face destination |
| --- | --- |
| Daily scan | `updates/daily-YYYY-MM-DD/` |
| Dataset card on `main` | `README.md`, with an additional data section once batches exist |
| Published data release | `updates/<release-tag>/` |
| Successful build artifact | `updates/run-<run-id>/` |
| File inventory with sizes and SHA-256 digests | `updates/index.json` |

The [v1 manifest](../dataset/huggingface/release_manifest.json) is the baseline for the study. The sync compares the release metadata, published paths, roles, byte counts and SHA-256 digests with the Hub manifest at a fixed revision. Local source paths may reflect older directory names. It checks the size and SHA-256 of every v1 file before writing. The runner reads small Git files at that revision and uses Hub SHA-256 metadata for LFS files. It leaves v1 files and other Hub paths untouched. The original sample counts stay labelled v1. New batches may overlap, so check observation dates and token identifiers before combining data.

Every push to `main` reconciles the card and published data releases. Release notifications dispatch the workflow on `main`. If another workflow creates a release with `GITHUB_TOKEN`, [GitHub can suppress the release event](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow). Use the artifact route or explicitly dispatch the sync on `main` after release creation.

## Verify or recover

Each run stages only new batches and commits the data, index and card together against the previously read Hub revision. It compares the complete file list and object identifiers before and after the commit, verifies the batch index and reads back the new README byte for byte. An unexpected change fails the job. Inspect the printed revision before retrying a failed readback, since the commit may already exist. Record that identifier with any analysis. Repeating the same batch creates no new commit.

If a batch changes under an existing identifier, restore the original release assets and publish the correction with a fresh tag. If a build handoff fails, rerun the failed sync before its artifact expires. A baseline mismatch or concurrent Hub edit stops publication. Compare the two revisions before retrying. Never regenerate the study manifest just to bypass a mismatch.

For local tests without credentials, run

```sh
make check-release
```
