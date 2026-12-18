# How to read the data

A launch is the moment a new token appears on a platform. A trading pool holds assets that people can exchange. Some platforms open a pool immediately. Others wait until a token reaches a threshold, a step known as graduation.

[Dataset overview](../dataset/huggingface/README.md) · [Hugging Face](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad) · [Check a download](reproduce.md#verify-a-dataset-download)

## Which tokens are counted?

| Platform | How tokens entered the sample | Period or boundary (UTC) |
| --- | --- | --- |
| Pump.fun and PumpSwap on Solana | RED PUMP recorded 832,941 distinct outcomes after cleaning, including 1,651 graduations and 831,290 timeouts. | 8 May – 10 Jun 2026 |
| Clanker on Base | The scan found 62,618 token creation events. Every launch had a pool. | 18 Aug – 1 Oct 2025 |
| Four.meme on BNB Chain | Contract logs recorded 1,593,679 launches and 15,403 pools. Membership follows verified blocks. | Blocks 40,138,454–115,357,949 through 12 Aug 2026 |
| SunPump on TRON | The scan read confirmed events through the last available page, covering 104,548 launches and 1,831 pools. | 9 Aug 2024 – 11 Aug 2026 |

For BNB Chain, exclude zero timestamps and dates outside the verified window from time trends. For BNB Chain and TRON, a pool that did not appear by the last observation could still open later.

## Which data are updated daily?

Starting 17 December 2026 UTC, [daily event files](dataset-sync.md#daily-collection) follow selected launch contracts on Base, BNB Chain and TRON. The time gap after each v1 window is unobserved. The v1 tables and Solana cohort remain fixed. Use the daily coverage file to distinguish a missing day from a day with zero results.

## How should I handle a missing observation?

Check the coverage ledger before replacing missing values with zero.

| Status | Meaning |
| --- | --- |
| `observed` | The source recorded the event or value. |
| `processed_zero_rows` | The query finished and found no matching rows. |
| `not_collected` | The measure could apply, but no data were acquired. |
| `not_applicable` | The mechanism does not exist here, as with graduation on Clanker. |
| `not_collected_by_policy` | The collection plan excluded this measure. |

The [decoded Solana swaps](../dataset/decoded_swap_limitation.md) cover 294 of 1,651 graduates. The provider limited pagination, so these counts are lower bounds. Base, BNB Chain and TRON lack decoded trading and holder histories. Small API samples used for enrichment do not define the population. The v1 download excludes token metadata enrichment, social messages and total value locked panels.

## Can I use these records to estimate effects?

The [event registry](../dataset/events/v1/event_registry.json) evaluates four candidates using [six evidence records](../dataset/events/v1/event_evidence.json). The first observed adoption of Clanker v4.1 on Base qualifies for study. The PumpSwap migration date has conditional support. BNB Chain and TRON lack suitable events in v1. The separate creator-fee study has a verified activation but no accepted comparison platform.

A reliable date alone cannot tell us what would have happened without a rule change. These records cannot establish a single effect across chains or total welfare changes.

[Field definitions](../dataset/schemas/v1/) · [Release counts](../dataset/releases/v1/) · [Data builders](../dataset/README.md)

The dataset uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please do not try to identify wallet owners.
