# Data builders

Use this directory to rebuild tables from source records. To read the data, start with the [data guide](../docs/data.md). To reproduce the figures and tables from saved results, use the [short workflow](../docs/reproduce.md).

## Rebuild from source

The source bundles must already be in the locations described by the [source registry](source_registry.json) and [source notes](../data/external/). Use a separate checkout because the builders also write release metadata. From the repository root, run

```sh
uv sync --project dataset --frozen
dataset/.venv/bin/python dataset/scripts/build_solana_core.py
dataset/.venv/bin/python dataset/scripts/build_crosschain_core.py
dataset/.venv/bin/python dataset/scripts/build_events.py
PYTHONPATH=dataset/src dataset/.venv/bin/python -m pytest dataset/tests
```

Local Parquet outputs go to `data/canonical/v1/`. The Solana quality report records source digests, row counts and swap coverage. The event builder writes two Parquet tables and a spreadsheet version at `data/release/v1/events.csv`.

The [v1 download](huggingface/README.md) has a different folder layout. Use the [download manifest](huggingface/release_manifest.json) to match each released path to its source. Some local inputs, including metadata enrichment, are outside the download.

## Data semantics

`pool_windows.transaction_proxy_count` is derived from bounded Solana RPC signature scans. It is not a decoded swap count. `decoded_swaps` and `token_horizons` preserve the delivered Moralis data and its page cap status. Use `coverage_ledger` before any downstream analysis.

The decoded swap snapshot is validation data only. The delivered Moralis state is preserved; additional decoded Solana swaps will not be collected. See the [coverage note](decoded_swap_limitation.md).

The local schema defines nine tables, including the enrichment table excluded from the download. These are `tokens`, `launches`, `protocol_config`, `pools`, `liquidity_initializations`, `lifecycle_events`, `token_metadata`, `token_state_snapshots`, and `coverage_ledger`.

Base is authoritative inside its declared scan window. Every one of the 62,618 fixed launches has observed creator and protocol configuration, one observed PoolManager Initialize event, and at least one observed positive launch transaction ModifyLiquidity event. Bonding curve graduation and migration are `not_applicable` for this direct Uniswap v4 launch mechanism. Decoded swaps, holder data, and trading outcomes are `not_collected_by_policy`.

Four.meme launch coverage comes from BNB Chain archive RPC contract events. The collected universe contains 1,593,679 unique `TokenCreate` events, split into 5,570 V1 and 1,588,109 V2 events, plus 106 `TradeStop` and 15,403 `LiquidityAdded` lifecycle events.

SunPump launch coverage comes from TronGrid contract events scanned to fingerprint exhaustion. The collected source contains 104,548 `TokenCreate`, 1,831 `TokenLaunched`, and one `NewImplementation` event.

The two 1,000 row official API snapshots are metadata enrichment subsets only. They do not define either launch universe or any chain level denominator. The canonical releases contain 1,593,679 BNB launches and 104,548 TRON launches. Receipt enrichment and canonical table generation passed the Phase 4 acceptance tests. Decoded trading, holder, and swap data are not collected for either chain.

## Publish updates

Use [GitHub Actions](../docs/dataset-sync.md) to publish additional CSV or Parquet batches from a release or a cloud build while preserving the v1 study sample.
