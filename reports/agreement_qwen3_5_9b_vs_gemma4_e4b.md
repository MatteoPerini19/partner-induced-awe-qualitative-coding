# Partner-Quality Coding Agreement

- Model A: `qwen3.5:9b`
- Model B: `gemma4:e4b`
- Valid model A rows: 815
- Valid model B rows: 815
- Common valid feature IDs: 815
- Exact category agreements: 749/815 (91.9%)
- Chance agreement: 12.8%
- Cohen's kappa: 0.907
- Disagreements needing adjudication: 66

## Outputs

- Agreement summary: `analysis/llm_qualitative_coding/agreement_qwen3_5_9b_vs_gemma4_e4b_schema_all.csv`
- Confusion matrix: `analysis/llm_qualitative_coding/confusion_matrix_qwen3_5_9b_vs_gemma4_e4b_schema_all.csv`
- Disagreement rows: `analysis/llm_qualitative_coding/disagreements_qwen3_5_9b_vs_gemma4_e4b_schema_all.csv`
- Frequency comparison: `analysis/llm_qualitative_coding/category_frequency_comparison_qwen3_5_9b_vs_gemma4_e4b_schema_all.csv`

Treat agreement as model-model reliability evidence. Final manuscript coding should use a documented adjudication or consensus rule before making strong claims from categories.
