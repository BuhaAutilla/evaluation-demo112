# LLM Evaluation Framework
### Semantic consistency and reasoning reliability in business decisions

Can a model preserve a decision across paraphrases and reverse it when the facts cross a boundary?

A shipment is paid and flagged. A flag blocks release. Rewording the rule should preserve **NO**. Removing the flag should change the decision to **YES**. A system that always agrees looks perfectly consistent until you check both cases.

This Python benchmark tests observable decisions. Each request carries one standalone prompt. Scoring uses explicit rules, with no judge model or private records.

## Run in under a minute

Python 3.10+ with the standard library. Run from the project root.

```sh
python -m unittest -v
python evaluate.py --demo --out sample
```

Open **sample/report.html** locally. A prebuilt copy is in **demo/report.html**. Filter by task family, choose a system, then select Stable error to inspect failures and the decision rule. No web server required.

## Run two real models

**GitHub Actions:** Open Actions → Compare two local models → Run workflow on the default branch. The manual workflow starts Ollama on the runner, downloads two small models, saves their digests and uploads an evaluation-results artifact. Download it and open report.html. It requires enabled Actions, Docker and access to the model registry. Check runner quotas and model terms before use. Pushes run tests only.

**Local:** With Ollama running, run the following commands from a terminal.

```sh
ollama pull qwen2.5:0.5b
ollama pull llama3.2:1b
python evaluate.py --models qwen2.5:0.5b llama3.2:1b --out results
```

Use --pairs 1 for a smoke test (24 calls per system). The default is 144 calls per system. Other compatible chat completion servers can be selected with --base ending in /v1. Set EVAL_API_KEY only for a trusted endpoint that requires it. Remote providers may charge per request. Never put credentials in the URL.

Reusing the same directory resumes a run from responses.jsonl. Use a fresh folder for independent repeats. A transport error stops collection so missing outputs cannot silently affect the denominator. To rerun after an interruption, repeat the same command. If a crash left an incomplete final JSON line, remove only that line first.

## Experiment design

Four task families cover inclusive thresholds, net sales after refunds, exceptions to a release policy and strict deadlines. Within each family the default generator produces six pairs. Each pair contains two scenarios with opposite labels. Each scenario has three manually specified equivalent phrasings. Only one input value changes between the two sides of a matched wording.

| Metric | Numerator | Denominator per system |
| --- | --- | ---: |
| Accuracy | Correct labels | 144 prompts |
| Consistency | All three phrasings produce the same valid label | 48 scenarios |
| Both sides correct | Both sides classified correctly for one wording | 72 comparisons |
| Stable errors | All three phrasings give the same wrong label | 48 scenarios |
| Invalid | Responses outside YES and NO after trimming and uppercasing | Count |

Malformed answers fail correctness and consistency. Stable error takes precedence over false positive or negative in the row-level error taxonomy. The raw response stays available for audit.

## Calibration results

These numbers come from synthetic controls. No model measurements are bundled.

| Control | Accuracy | Consistency | Both sides correct | Stable errors | Invalid |
| --- | ---: | ---: | ---: | ---: | ---: |
| Always YES | 50% | 100% | 0% | 50% | 0 |
| Injected faults | 79.17% | 75% | 58.33% | 12.5% | 6 |

The second control uses expected labels and deliberately introduces errors. It treats equal net sales as above target, mishandles one deadline phrasing and adds punctuation to one release response. The deadline variant lowers consistency. The net sales bug preserves consistency while reducing accuracy. This is why model selection based on consistency alone is misleading.

## Audit trail and limitations

- run.json stores configuration and dataset SHA-256. cases.json contains shuffled prompts, expected labels and rules. responses.jsonl preserves the raw API outputs keyed by system and question ID.
- answers.csv and summary.csv support SQL, Power BI and spreadsheet analysis. Model output is untrusted text. Import CSV fields as text. The exporter prefixes common formula-like strings with an apostrophe.
- Keep the model digest, runtime version and Git commit with real results. Seed 42 controls the data and ordering. Temperature zero cannot guarantee identical inference across environments.
- These are small, correlated template families. Entity IDs distinguish some instances without adding new logic. A larger seed sweep increases input diversity but cannot establish general reasoning ability. Repeated sampling is needed to separate random variation from phrasing effects. The benchmark measures answers, not hidden reasoning.
