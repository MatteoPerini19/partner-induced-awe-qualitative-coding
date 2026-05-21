# Public Data Dictionary

The public data are derived from qualitative coding outputs. Raw open-text responses, raw model JSONL outputs, model rationales/comments, and direct source identifiers are not included.

## `data/public/feature_consensus_coding_public.csv`

| Column | Description |
| --- | --- |
| `feature_id` | Randomized public feature identifier; no crosswalk is published. |
| `participant_id` | Randomized public participant identifier; no crosswalk is published. |
| `feature_rank` | Order in which the participant listed the feature, from 1 to 3. |
| `pi_awe_rating_capped_1_10` | Participant rating of how awe-inspiring the listed feature was, capped to the valid 1-10 scale. |
| `qwen3_5_9b_category` | Primary category assigned by qwen3.5:9b. |
| `gemma4_e4b_category` | Primary category assigned by gemma4:e4b. |
| `phi4_latest_category` | Primary category assigned by phi4:latest. |
| `agreement_status` | Whether the three model assignments showed all-three agreement, two-of-three majority, or no majority. |
| `final_consensus_category` | Final retained category for all-three agreements and two-of-three majorities; blank for excluded no-majority rows. |
| `final_consensus_label` | Human-readable label for the final retained category. |
| `included_in_final_consensus` | Whether the row was retained in final category-frequency and awe-rating summaries. |
| `exclusion_reason` | Reason for exclusion when the row was not retained. |

## `data/public/participant_qualitative_summary_public.csv`

| Column | Description |
| --- | --- |
| `participant_id` | Randomized public participant identifier; no crosswalk is published. |
| `final_consensus_feature_n` | Number of retained final consensus-coded features for the participant. |
| `qual_final_awe_mean` | Mean 1-10 awe rating across the participant’s retained final consensus-coded features. |
| `qual_final_awe_rating_n` | Number of retained final consensus-coded features with a non-missing awe rating. |
| `qual_cat_warmth_care_support_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_warmth_care_support_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_physical_attractiveness_sexuality_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_physical_attractiveness_sexuality_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_intelligence_wisdom_competence_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_intelligence_wisdom_competence_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_status_resources_ambition_work_ethic_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_status_resources_ambition_work_ethic_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_confidence_strength_resilience_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_confidence_strength_resilience_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_humor_playfulness_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_humor_playfulness_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_love_affection_connection_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_love_affection_connection_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_morality_loyalty_integrity_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_morality_loyalty_integrity_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_parenting_family_caregiving_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_parenting_family_caregiving_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_creativity_talent_skill_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_creativity_talent_skill_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_positive_personality_affect_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_positive_personality_affect_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |
| `qual_cat_other_unclear_n` | Count of retained features in this consensus category for the participant. |
| `qual_cat_other_unclear_present` | Indicator for whether the participant had at least one retained feature in this consensus category. |

Aggregate CSV files in `data/public/` report category frequencies, consensus summaries, pairwise agreement, and category-level awe-rating descriptives.
