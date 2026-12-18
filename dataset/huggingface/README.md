---
pretty_name: Web3AI4IO · Token launches on four blockchains
license: cc-by-4.0
language:
  - en
tags:
  - web3
  - blockchain
  - solana
  - base
  - bnb-chain
  - tron
  - launchpads
---

# Token launches on four blockchains

Web3AI4IO follows tokens from creation to the start of trading. The table shows what each platform records and which milestone we can observe.

| Platform · chain | Observation window (UTC) | Records in v1 | Trading milestone |
| --- | --- | ---: | --- |
| Pump.fun · Solana | 8 May – 10 Jun 2026 | 832,941 outcomes | 1,651 graduations |
| Clanker · Base | 18 Aug – 1 Oct 2025 | 62,618 launches | 62,618 pools at launch |
| Four.meme · BNB Chain | 3 Jul 2024 – 12 Aug 2026 | 1,593,679 launches | 15,403 pools observed |
| SunPump · TRON | 9 Aug 2024 – 11 Aug 2026 | 104,548 launches | 1,831 pools observed |

**How to read the counts.** A pool lets people trade a token. On Pump.fun, tokens must reach a threshold to graduate to a pool. The remaining 831,290 tokens in this sample timed out. Clanker starts with a pool. On BNB Chain and TRON, tokens without a recorded pool may still reach one after the snapshot. A single success rate across all four would be misleading.

## Choose a file

The [v1 manifest](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad/blob/main/release_manifest.json) lists 84 files (3.19 GB). Start with the small CSV for a spreadsheet or use Parquet for analysis.

| What would you like to know? | Start here | What one row describes |
| --- | --- | --- |
| Which platform rules changed? | [events.csv](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad/resolve/main/metadata/events.csv) | One proposed event and its evidence status |
| When did a token launch? | `launches` | One launch, with time and token ID |
| What happened next? | `lifecycle_events` | One recorded event in a token’s life |
| Which observations are missing? | `coverage_ledger` | Data availability for one covered token |
| What can we see after graduation? | `pool_windows` · Solana only | Activity for one pool over a fixed period |

Find the tables in [canonical/v1](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad/tree/main/canonical/v1). Solana uses files such as `solana/launches.parquet`. Base, BNB Chain and TRON use folders such as `base/launches/part-00000.parquet`. Join token records by `chain_id` and `token_id`. A token can have many events.

## Try a small example

Open `metadata/events.csv` in a spreadsheet and filter on `eligibility_status`. Of four proposed events, the first observed adoption of Clanker v4.1 on Base is accepted for study. The PumpSwap migration is conditional. The BNB Chain and TRON candidates were rejected. Acceptance records the quality of the event evidence. It does not establish a causal effect.

## Before you compare platforms

- **Time.** BNB Chain membership follows blocks 40,138,454 through 115,357,949. Exclude invalid launch timestamps, including epoch placeholders, from time trends.
- **Trading.** The 173,102 decoded Solana swaps cover only 294 of 1,651 graduates. The provider capped the number of pages. Pool activity counts are proxies for transactions, and swap totals are lower bounds.
- **Coverage.** Solana’s coverage ledger describes graduates. The other chains lack decoded trading and holder histories. An empty field can mean that a measure was unavailable or did not apply. Check the ledger before assigning zero.
- **Scope.** The release excludes social messages, platform API enrichment tables (`token_metadata`) and model outputs. Please do not try to identify wallet owners.

## Reuse and citation

Record the dataset revision with your results. The [companion repository](https://github.com/Global-Nomad-Nexus/Web3AI4IO) contains the analysis code and reproduction instructions. Compare downloaded files with the byte counts and SHA-256 digests in the v1 manifest. Field definitions are under `metadata/` and source snapshots under `external/`.

Cite **Web3AI4IO, Token launches on four blockchains, v1** with the dataset URL and revision. Data are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
