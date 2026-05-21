# Qualitative Coding Scripts

These scripts reproduce the local-LLM coding workflow used for the partner-induced-awe open-text partner-quality responses.

The private input file is not included because it contains participant-generated text. To rerun the coding workflow with authorized data, provide a CSV with these columns:

- `participant_id_scored`
- `feature_rank`
- `feature_text`
- `pi_awe_rating_capped_1_10`

A blank template is available at `data/templates/features_for_coding_template.csv`.

Typical use:

```bash
python analysis/llm_qualitative_coding/run_partner_quality_coding.py \
  --input path/to/private_features.csv \
  --models qwen3.5:9b,gemma4:e4b,phi4:latest
```

The `.gitignore` blocks private input files, raw JSONL outputs, model-coding CSVs, and disagreement files that can contain open text or model rationales.
