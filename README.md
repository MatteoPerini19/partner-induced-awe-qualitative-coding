# Partner-induced awe qualitative coding with local LLMs

Reproducible qualitative coding workflow using local large language models for open-text descriptions of awe-inspiring romantic-partner qualities.

This public repository documents and shares the code, prompt, codebook, model settings, reliability summaries, consensus outputs, and disclosure-safe derived participant-level qualitative data for the partner-induced-awe manuscript. The raw open-text responses are not public because they may contain sensitive or identifying personal information.

## What This Repository Contains

- A structured codebook and prompt for coding partner-induced-awe open-text responses.
- Python scripts for local Ollama coding, JSON validation, model-model agreement, three-model consensus, and final summary tables.
- Public derived qualitative data with randomized participant and feature IDs.
- Aggregate category frequencies, awe-rating descriptives, and model-agreement statistics.
- A GitHub Pages landing page suitable for sharing in a CV or project page.

## Key Results From the Coding Workflow

| Quantity | Value |
| --- | ---: |
| Valid open-text feature rows coded | 815 |
| Local LLM coding passes | 3 |
| All-three agreements | 728 |
| Two-of-three majorities | 82 |
| No-majority rows excluded | 5 |
| Final retained consensus-coded feature rows | 810 |
| Final participant denominator | 288 |

Pairwise agreement was high across the three model passes: Cohen’s kappa = .907 for qwen3.5:9b vs. gemma4:e4b, .903 for qwen3.5:9b vs. phi4:latest, and .938 for gemma4:e4b vs. phi4:latest.

## Repository Structure

```text
analysis/llm_qualitative_coding/   Coding, validation, agreement, and consensus scripts
codebook/                          Locked prompt and category codebook
data/public/                       Disclosure-safe derived qualitative data
data/templates/                    Empty private-input template
reports/                           Model, agreement, and consensus reports
docs/                              GitHub Pages site and method documentation
```

## Privacy Boundary

The public files do not include raw participant text, raw Qualtrics or Prolific files, ResponseId, IP/location metadata, partner-name fields, raw model JSONL outputs, or model rationales/comments. Participant and feature identifiers in the public data are randomized; the crosswalk is not published.

The public derived data should be interpreted as spontaneous participant-generated category presence and category counts. They are not objective partner-trait measurements and are not equivalent to the fixed quantitative partner-trait ratings used elsewhere in the manuscript.

## Reproducing the Workflow With Authorized Private Text

Install and run Ollama locally, then make sure the three model tags used in the manuscript workflow are available:

```bash
ollama pull qwen3.5:9b
ollama pull gemma4:e4b
ollama pull phi4:latest
```

Prepare a private CSV matching `data/templates/features_for_coding_template.csv`, then run:

```bash
python analysis/llm_qualitative_coding/run_partner_quality_coding.py \
  --input path/to/private_features.csv \
  --models qwen3.5:9b,gemma4:e4b,phi4:latest
```

The scripts use deterministic generation settings and schema-constrained JSON output. See [`docs/model_settings.md`](docs/model_settings.md) for full settings.

## OSF Materials

The broader study materials and data-sharing package will be hosted on OSF. OSF repository: link to be added.

## License

Code is released under the MIT License. Documentation and public derived data are released under CC BY 4.0; see `LICENSE-DATA.md`.

## Citation

If you use this workflow, please cite this repository and the associated partner-induced-awe manuscript when available. A machine-readable citation file is provided in `CITATION.cff`.
