# Web3AI4IO

**What happens after a token launches, and how much can AI infer from the evidence?**

People use launch platforms to create digital tokens. Each platform sets its own rules for when trading can begin. We study four platforms and test whether AI models can distinguish a change in trading activity from evidence about its cause.

[Data guide](docs/data.md) · [Hugging Face](https://huggingface.co/datasets/kl41r3/web3ai4io-multichain-launchpad) · [Reproduce the results](docs/reproduce.md) · [Cite the study](docs/publications/README.md)

## Start with a question

| Question | Where to start |
| --- | --- |
| How many tokens reached the next stage of trading? | [Compare the four platforms](dataset/huggingface/README.md) |
| Which rule changes can we study? | [Check the evidence for each event](docs/data.md#can-i-use-these-records-to-estimate-effects) |
| When do AI models overstate the evidence? | [Read the PumpSwap results](docs/findings.md) and [inspect the scores](reproduction/archived/application/agentic_v2/call_scores.csv) |

For example, **1,651 of 832,941** tokens in the Solana sample graduated from Pump.fun to a trading pool. On Base, Clanker creates a pool at launch. Comparing the two platforms by graduation rate would count different events as the same outcome.

## Reproduce the results

From the repository root, with [uv](https://docs.astral.sh/uv/) and Make installed, run

```sh
uv sync --frozen
make reproduce
```

The workflow checks the archived evidence, rebuilds **two tables and nine charts** in `reproduction/build/`, and compares the tables with the saved versions. Once dependencies are installed, it works offline without the full dataset, manuscript or API keys.

[Check the data files](docs/reproduce.md#verify-a-dataset-download) · [Trace a result to its source](reproduction/artifact_manifest.csv) · [Browse the code](docs/reproduce.md#repository-guide)

Code is available under the [MIT license](LICENSE). The v1 dataset uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
