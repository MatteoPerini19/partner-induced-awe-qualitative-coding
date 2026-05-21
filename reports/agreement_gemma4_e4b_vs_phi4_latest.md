# Partner-Quality Coding Agreement

- Model A: `gemma4:e4b`
- Model B: `phi4:latest`
- Valid model A rows: 815
- Valid model B rows: 815
- Common valid feature IDs: 815
- Exact category agreements: 771/815 (94.6%)
- Chance agreement: 12.9%
- Cohen's kappa: 0.938
- Disagreements needing adjudication: 44

## Outputs

- Agreement summary: `analysis/llm_qualitative_coding/agreement_gemma4_e4b_vs_phi4_latest_schema_all.csv`
- Confusion matrix: `analysis/llm_qualitative_coding/confusion_matrix_gemma4_e4b_vs_phi4_latest_schema_all.csv`
- Disagreement rows: `analysis/llm_qualitative_coding/disagreements_gemma4_e4b_vs_phi4_latest_schema_all.csv`
- Frequency comparison: `analysis/llm_qualitative_coding/category_frequency_comparison_gemma4_e4b_vs_phi4_latest_schema_all.csv`

Treat agreement as model-model reliability evidence. Final manuscript coding should use a documented adjudication or consensus rule before making strong claims from categories.
