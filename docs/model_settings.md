# Model Settings and Consensus Procedure

## Coding Environment

The qualitative coding was conducted locally through Ollama. No cloud API was used for the coding passes.

- Ollama client recorded after analysis: `0.23.2`
- Computer recorded after analysis: MacBook Pro, 24 GB RAM, Apple M5 processor, macOS 26.4.1 build 25E253
- Prompt version: `partner_quality_theme_coding_v1_2026-05-18`

## Models

| Model tag | Local model ID | Recorded size |
| --- | --- | ---: |
| `qwen3.5:9b` | `6488c96fa5fa` | 6.6 GB |
| `gemma4:e4b` | `c6eb396dbd59` | 9.6 GB |
| `phi4:latest` | `ac896e5b8b34` | 9.1 GB |

## Generation Settings

Each model independently coded the same 815 feature rows with the same prompt, codebook, and JSON schema.

| Setting | Value |
| --- | --- |
| `stream` | `false` |
| `think` | `false` |
| `temperature` | `0` |
| `top_p` | `1` |
| `num_predict` | `900` |
| per-response timeout | 180 seconds |
| delay between calls | 0.05 seconds |
| output mode | schema-constrained JSON through Ollama `format` |

## Validation

The coding script validated that each response had parseable JSON, matched the input feature ID, used a permitted primary category, reported confidence in the expected 0-100 range, and returned valid Boolean secondary and ambiguity flags.

## Final Consensus Rule

Final coding retained all-three agreements and two-of-three majority categories. Rows without a three-model majority were excluded from final category-frequency and awe-rating summaries.

- Original valid feature rows: 815
- All-three agreements retained: 728
- Two-of-three majorities retained: 82
- No-majority rows excluded: 5
- Final consensus feature rows: 810
- Final participant denominator: 288
