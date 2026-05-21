#!/usr/bin/env python3
"""Finalize three-model consensus coding for partner-quality features.

This script applies the project decision to treat all-three agreements and
two-of-three majorities as final consensus codes, while excluding rows with no
majority from final qualitative frequency and rating summaries.
"""

from __future__ import annotations

import csv
import statistics
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "analysis" / "llm_qualitative_coding"
FEATURE_FILE = PROJECT_ROOT / "analysis" / "tables" / "analysis_H1_qualitative_features_for_coding.csv"
SLUG = "qwen3_5_9b_gemma4_e4b_phi4_latest_schema_all"
CONSENSUS_STATUS_FILE = OUTPUT_DIR / f"three_model_consensus_status_{SLUG}.csv"

CATEGORIES = [
    "warmth_care_support",
    "physical_attractiveness_sexuality",
    "intelligence_wisdom_competence",
    "status_resources_ambition_work_ethic",
    "confidence_strength_resilience",
    "humor_playfulness",
    "love_affection_connection",
    "morality_loyalty_integrity",
    "parenting_family_caregiving",
    "creativity_talent_skill",
    "positive_personality_affect",
    "other_unclear",
]

CATEGORY_LABELS = {
    "warmth_care_support": "Warmth/care/support",
    "physical_attractiveness_sexuality": "Physical attractiveness/sexuality",
    "intelligence_wisdom_competence": "Intelligence/wisdom/competence",
    "status_resources_ambition_work_ethic": "Status/resources/ambition/work ethic",
    "confidence_strength_resilience": "Confidence/strength/resilience",
    "humor_playfulness": "Humor/playfulness",
    "love_affection_connection": "Love/affection/connection",
    "morality_loyalty_integrity": "Morality/loyalty/integrity",
    "parenting_family_caregiving": "Parenting/family/caregiving",
    "creativity_talent_skill": "Creativity/talent/skill",
    "positive_personality_affect": "Positive personality/affect",
    "other_unclear": "Other/unclear",
}

FINAL_CODED_FILE = OUTPUT_DIR / f"final_consensus_coded_features_{SLUG}.csv"
EXCLUDED_FILE = OUTPUT_DIR / f"final_excluded_no_majority_features_{SLUG}.csv"
SUMMARY_FILE = OUTPUT_DIR / f"final_consensus_summary_{SLUG}.csv"
CATEGORY_FILE = OUTPUT_DIR / f"final_category_frequencies_{SLUG}.csv"
PARTICIPANT_FILE = OUTPUT_DIR / f"final_participant_category_frequencies_{SLUG}.csv"
RATING_FILE = OUTPUT_DIR / f"final_awe_ratings_by_category_{SLUG}.csv"
REPORT_FILE = OUTPUT_DIR / f"final_consensus_report_{SLUG}.md"


def read_rows(path: Path) -> list[dict[str, Any]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_rows(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    if fields is None:
        fields = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def feature_id(participant_id: str, feature_rank: str) -> str:
    return f"{participant_id}_feature_{int(float(feature_rank)):02d}"


def read_feature_ratings(path: Path) -> dict[str, str]:
    rows = read_rows(path)
    ratings: dict[str, str] = {}
    for row in rows:
        participant_id = str(row.get("participant_id_scored", "")).strip()
        rank = str(row.get("feature_rank", "")).strip()
        text = str(row.get("feature_text", "")).strip()
        if not participant_id or not rank or not text:
            continue
        ratings[feature_id(participant_id, rank)] = str(row.get("pi_awe_rating_capped_1_10", "")).strip()
    return ratings


def parse_float(value: str) -> float | None:
    stripped = str(value).strip()
    if not stripped or stripped.upper() == "NA":
        return None
    try:
        return float(stripped)
    except ValueError:
        return None


def sample_sd(values: list[float]) -> float | None:
    return statistics.stdev(values) if len(values) >= 2 else None


def format_number(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.6f}"


def main() -> int:
    status_rows = read_rows(CONSENSUS_STATUS_FILE)
    ratings = read_feature_ratings(FEATURE_FILE)

    final_rows: list[dict[str, Any]] = []
    excluded_rows: list[dict[str, Any]] = []

    for row in status_rows:
        status = str(row.get("agreement_status", "")).strip()
        category = str(row.get("provisional_majority_category", "")).strip()
        final_category = category if status in {"all_three_agree", "two_of_three_majority"} else ""
        feature = str(row.get("feature_id", "")).strip()
        output_row = {
            "feature_id": feature,
            "participant_id_scored": row.get("participant_id_scored", ""),
            "feature_rank": row.get("feature_rank", ""),
            "feature_text": row.get("feature_text", ""),
            "pi_awe_rating_capped_1_10": ratings.get(feature, ""),
            "qwen3.5:9b_category": row.get("qwen3.5:9b_category", ""),
            "gemma4:e4b_category": row.get("gemma4:e4b_category", ""),
            "phi4:latest_category": row.get("phi4:latest_category", ""),
            "agreement_status": status,
            "final_consensus_category": final_category,
            "final_consensus_label": CATEGORY_LABELS.get(final_category, ""),
            "included_in_final_consensus": status != "no_majority",
            "exclusion_reason": "" if status != "no_majority" else "no_three_model_majority",
        }
        if status == "no_majority":
            excluded_rows.append(output_row)
        else:
            final_rows.append(output_row)

    total_rows = len(status_rows)
    final_total = len(final_rows)
    excluded_total = len(excluded_rows)
    status_counts = Counter(str(row["agreement_status"]) for row in status_rows)

    if total_rows != 815:
        raise SystemExit(f"Expected 815 total consensus-status rows, found {total_rows}")
    if status_counts.get("no_majority", 0) != 5:
        raise SystemExit(f"Expected 5 no-majority rows, found {status_counts.get('no_majority', 0)}")
    if final_total != 810:
        raise SystemExit(f"Expected 810 final consensus rows, found {final_total}")
    if excluded_total != 5:
        raise SystemExit(f"Expected 5 excluded rows, found {excluded_total}")
    if any(row["agreement_status"] == "no_majority" for row in final_rows):
        raise SystemExit("No-majority row entered final consensus file")

    category_counts = Counter(str(row["final_consensus_category"]) for row in final_rows)
    category_rows = [
        {
            "final_consensus_category": category,
            "category_label": CATEGORY_LABELS[category],
            "feature_n": category_counts.get(category, 0),
            "feature_percent": format_number(100 * category_counts.get(category, 0) / final_total),
            "valid_feature_total": final_total,
            "excluded_no_majority_n": excluded_total,
            "original_feature_total": total_rows,
        }
        for category in CATEGORIES
    ]
    category_rows.sort(key=lambda item: (-int(item["feature_n"]), str(item["final_consensus_category"])))

    participant_mentions: dict[str, set[str]] = {category: set() for category in CATEGORIES}
    for row in final_rows:
        participant = str(row["participant_id_scored"]).strip()
        category = str(row["final_consensus_category"]).strip()
        if participant and category in participant_mentions:
            participant_mentions[category].add(participant)
    participants = sorted({str(row["participant_id_scored"]).strip() for row in final_rows if row["participant_id_scored"]})
    participant_total = len(participants)
    participant_rows = [
        {
            "final_consensus_category": category,
            "category_label": CATEGORY_LABELS[category],
            "participant_n": len(participant_mentions[category]),
            "participant_percent": format_number(100 * len(participant_mentions[category]) / participant_total),
            "valid_participant_total": participant_total,
        }
        for category in CATEGORIES
    ]
    participant_rows.sort(key=lambda item: (-int(item["participant_n"]), str(item["final_consensus_category"])))

    rating_rows = []
    for category in CATEGORIES:
        ratings_for_category = [
            parsed
            for row in final_rows
            if row["final_consensus_category"] == category
            for parsed in [parse_float(str(row["pi_awe_rating_capped_1_10"]))]
            if parsed is not None
        ]
        if ratings_for_category:
            rating_rows.append(
                {
                    "final_consensus_category": category,
                    "category_label": CATEGORY_LABELS[category],
                    "rating_n": len(ratings_for_category),
                    "rating_missing_n": category_counts.get(category, 0) - len(ratings_for_category),
                    "rating_mean": format_number(statistics.mean(ratings_for_category)),
                    "rating_sd": format_number(sample_sd(ratings_for_category)),
                    "rating_median": format_number(statistics.median(ratings_for_category)),
                    "rating_min": format_number(min(ratings_for_category)),
                    "rating_max": format_number(max(ratings_for_category)),
                }
            )
        else:
            rating_rows.append(
                {
                    "final_consensus_category": category,
                    "category_label": CATEGORY_LABELS[category],
                    "rating_n": 0,
                    "rating_missing_n": category_counts.get(category, 0),
                    "rating_mean": "",
                    "rating_sd": "",
                    "rating_median": "",
                    "rating_min": "",
                    "rating_max": "",
                }
            )
    rating_rows.sort(key=lambda item: (-int(item["rating_n"]), str(item["final_consensus_category"])))

    summary_rows = [
        {
            "metric": "original_valid_feature_rows",
            "n": total_rows,
            "percent_of_original": "100.000000",
        },
        {
            "metric": "all_three_agree",
            "n": status_counts.get("all_three_agree", 0),
            "percent_of_original": format_number(100 * status_counts.get("all_three_agree", 0) / total_rows),
        },
        {
            "metric": "two_of_three_majority",
            "n": status_counts.get("two_of_three_majority", 0),
            "percent_of_original": format_number(100 * status_counts.get("two_of_three_majority", 0) / total_rows),
        },
        {
            "metric": "excluded_no_majority",
            "n": excluded_total,
            "percent_of_original": format_number(100 * excluded_total / total_rows),
        },
        {
            "metric": "final_consensus_feature_rows",
            "n": final_total,
            "percent_of_original": format_number(100 * final_total / total_rows),
        },
        {
            "metric": "final_consensus_participants",
            "n": participant_total,
            "percent_of_original": "",
        },
    ]

    write_rows(FINAL_CODED_FILE, final_rows)
    write_rows(EXCLUDED_FILE, excluded_rows)
    write_rows(SUMMARY_FILE, summary_rows)
    write_rows(CATEGORY_FILE, category_rows)
    write_rows(PARTICIPANT_FILE, participant_rows)
    write_rows(RATING_FILE, rating_rows)

    top_rows = category_rows[:5]
    top_lines = [
        f"- {row['category_label']}: {row['feature_n']}/{final_total} ({float(row['feature_percent']):.1f}%)"
        for row in top_rows
    ]
    report_lines = [
        "# Final Three-Model Partner-Quality Consensus Coding",
        "",
        "## Decision Rule",
        "",
        "Final consensus coding uses the category assigned by all three models when all three agreed and the two-of-three category when two models agreed. Rows with no three-model majority are excluded from final category-frequency and awe-rating summaries.",
        "",
        "## Final Counts",
        "",
        f"- Original valid feature rows: {total_rows}",
        f"- All-three agreements retained: {status_counts.get('all_three_agree', 0)}",
        f"- Two-of-three majorities retained: {status_counts.get('two_of_three_majority', 0)}",
        f"- No-majority rows excluded: {excluded_total}",
        f"- Final consensus feature rows: {final_total}",
        f"- Final participant denominator: {participant_total}",
        "",
        "## Top Final Feature-Level Categories",
        "",
        *top_lines,
        "",
        "## Outputs",
        "",
        f"- Final row-level consensus coding: `{FINAL_CODED_FILE.relative_to(PROJECT_ROOT)}`",
        f"- Excluded no-majority rows: `{EXCLUDED_FILE.relative_to(PROJECT_ROOT)}`",
        f"- Final consensus summary: `{SUMMARY_FILE.relative_to(PROJECT_ROOT)}`",
        f"- Final feature-level frequencies: `{CATEGORY_FILE.relative_to(PROJECT_ROOT)}`",
        f"- Final participant-level frequencies: `{PARTICIPANT_FILE.relative_to(PROJECT_ROOT)}`",
        f"- Final awe ratings by category: `{RATING_FILE.relative_to(PROJECT_ROOT)}`",
        "",
    ]
    REPORT_FILE.write_text("\n".join(report_lines), encoding="utf-8")

    print(f"Final consensus rows: {final_total}/{total_rows}")
    print(f"Excluded no-majority rows: {excluded_total}")
    print(f"Final participant denominator: {participant_total}")
    print(f"Final report: {REPORT_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
