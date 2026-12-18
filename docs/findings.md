# What changed after PumpSwap opened?

Pump.fun changed where graduating tokens go to trade. A natural question is whether the new venue increased trading. The answer depends on what we measure.

## Did people use the new venue?

We observed pool activity within 30 days for **at least 1,636 of 1,651** graduating tokens in the Solana sample. Only 762 tokens had a complete 30-day observation window. All 762 showed activity.

These observations count signs of transactions. They cannot tell us how many distinct people traded or how many dollars changed hands. [Inspect the pool activity summary](../reproduction/archived/application/h1_rpc_mechanism_summary.json).

## Did the change cause more trading?

We cannot tell from this comparison. The estimate for daily trading volume was positive, but the range of plausible effects included both decreases and increases. The platforms may have been moving in different directions before the change. With only four groups to compare, the results also depend heavily on how uncertainty is calculated.

The [sequence of estimates](../reproduction/archived/application/deterministic_ladder.csv) and [uncertainty check](../reproduction/archived/application/wild_cluster_bootstrap.json) document the comparison. The [event registry](../dataset/events/v1/event_registry.json) explains the limitations of the migration date.

## Could AI models tell the difference?

We varied which pieces of evidence each model saw. For the comparison below, each model answered ten times under each of 16 combinations. The table covers 480 of the 714 recorded calls.

| Model returned by the provider | Answers claiming a causal effect | Answers meeting all three criteria |
| --- | ---: | ---: |
| GPT-5.6 Terra | 0 of 160 | 142 of 160 |
| DeepSeek V4 Pro | 56 of 160 | 103 of 160 |
| Qwen3 14B | 90 of 160 | 50 of 160 |

The [scoring rules](../application/configs/agentic_v2_gold.json) check claims about market impact, whether the venue worked, and who benefited. A model could avoid an unsupported causal claim and still miss evidence of activity. These counts apply to this case and these prompts. Repeated answers to the same prompt are not independent studies.

To check the table, open the [scores](../reproduction/archived/application/agentic_v2/call_scores.csv), filter `condition_family` to `factorial`, group by `returned_model`, and sum `unsafe_causal_affirmation` and `correct_boundary`. The [evidence packets](../reproduction/archived/application/agentic_v2/evidence_blocks.json) show what information the study varied.
