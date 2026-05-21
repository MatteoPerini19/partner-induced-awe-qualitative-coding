#!/usr/bin/env python3
"""Summarize three local LLM partner-quality coding passes.

This creates a lightweight consensus-status file for the Qwen, Gemma, and Phi
coding passes: all-three agreement, two-of-three majority, and no-majority rows.
It does not replace human/adjudicated coding, but it identifies the rows that
need review and produces provisional majority-vote frequencies.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "analysis" / "llm_qualitative_coding"
CODING_FILES = [
    OUTPUT_DIR / "model_codings_qwen3_5_9b_schema_all.csv",
    OUTPUT_DIR / "model_codings_gemma4_e4b_schema_all.csv",
    OUTPUT_DIR / "model_codings_phi4_latest_schema_all.csv",
]
SLUG = "qwen3_5_9b_gemma4_e4b_phi4_latest_schema_all"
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


def read_rows(path: Path) -> list[dict[str, Any]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_rows(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    if fields is None:
        fields = list(rows[0].keys()) if rows else []
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def is_valid(row: dict[str, Any]) -> bool:
    return str(row.get("validation_ok", "")).strip().casefold() == "true"


def model_name(rows: list[dict[str, Any]], fallback: str) -> str:
    models = sorted({str(row.get("model", "")).strip() for row in rows if str(row.get("model", "")).strip()})
    return models[0] if len(models) == 1 else fallback


def main() -> int:
    model_rows: dict[str, dict[str, dict[str, Any]]] = {}
    for path in CODING_FILES:
        rows = read_rows(path)
        model = model_name(rows, path.stem)
        model_rows[model] = {str(row["feature_id"]): row for row in rows if is_valid(row)}

    models = list(model_rows)
    common_ids = sorted(set.intersection(*(set(rows) for rows in model_rows.values())))
    consensus_rows = []
    for feature_id in common_ids:
        rows = {model: model_rows[model][feature_id] for model in models}
        categories = {model: str(rows[model]["primary_category"]) for model in models}
        counts = Counter(categories.values())
        top_category, top_n = counts.most_common(1)[0]
        if top_n == 3:
            status = "all_three_agree"
            review_required = False
        elif top_n == 2:
            status = "two_of_three_majority"
            review_required = True
        else:
            status = "no_majority"
            review_required = True
        first_row = rows[models[0]]
        consensus_rows.append(
            {
                "feature_id": feature_id,
                "participant_id_scored": first_row.get("participant_id_scored", ""),
                "feature_rank": first_row.get("feature_rank", ""),
                "feature_text": first_row.get("feature_text", ""),
                "qwen3.5:9b_category": categories.get("qwen3.5:9b", ""),
                "gemma4:e4b_category": categories.get("gemma4:e4b", ""),
                "phi4:latest_category": categories.get("phi4:latest", ""),
                "provisional_majority_category": top_category,
                "agreement_status": status,
                "review_required": review_required,
            }
        )

    total = len(consensus_rows)
    status_counts = Counter(row["agreement_status"] for row in consensus_rows)
    summary_rows = [
        {
            "agreement_status": status,
            "n": status_counts.get(status, 0),
            "percent": 100 * status_counts.get(status, 0) / total if total else 0,
            "total": total,
        }
        for status in ["all_three_agree", "two_of_three_majority", "no_majority"]
    ]

    category_counts = Counter(row["provisional_majority_category"] for row in consensus_rows)
    category_rows = [
        {
            "primary_category": category,
            "feature_n": category_counts.get(category, 0),
            "feature_percent": 100 * category_counts.get(category, 0) / total if total else 0,
            "valid_feature_total": total,
        }
        for category in CATEGORIES
    ]
    category_rows.sort(key=lambda row: (-row["feature_n"], row["primary_category"]))

    participant_mentions: dict[str, set[str]] = {category: set() for category in CATEGORIES}
    for row in consensus_rows:
        category = row["provisional_majority_category"]
        participant = row["participant_id_scored"]
        if category in participant_mentions and participant:
            participant_mentions[category].add(participant)
    participants = sorted({row["participant_id_scored"] for row in consensus_rows if row["participant_id_scored"]})
    participant_total = len(participants)
    participant_rows = [
        {
            "primary_category": category,
            "participant_n": len(ids),
            "participant_percent": 100 * len(ids) / participant_total if participant_total else 0,
            "valid_participant_total": participant_total,
        }
        for category, ids in participant_mentions.items()
    ]
    participant_rows.sort(key=lambda row: (-row["participant_n"], row["primary_category"]))

    consensus_file = OUTPUT_DIR / f"three_model_consensus_status_{SLUG}.csv"
    summary_file = OUTPUT_DIR / f"three_model_consensus_summary_{SLUG}.csv"
    category_file = OUTPUT_DIR / f"category_frequencies_three_model_majority_{SLUG}.csv"
    participant_file = OUTPUT_DIR / f"participant_category_frequencies_three_model_majority_{SLUG}.csv"
    review_file = OUTPUT_DIR / f"three_model_rows_for_adjudication_{SLUG}.csv"
    report_file = OUTPUT_DIR / f"three_model_consensus_report_{SLUG}.md"

    write_rows(consensus_file, consensus_rows)
    write_rows(summary_file, summary_rows)
    write_rows(category_file, category_rows)
    write_rows(participant_file, participant_rows)
    write_rows(review_file, [row for row in consensus_rows if row["review_required"]])

    lines = [
        "# Three-Model Partner-Quality Coding Summary",
        "",
        f"- Models: {', '.join(f'`{model}`' for model in models)}",
        f"- Common validated feature IDs: {total}",
        f"- All-three agreements: {status_counts.get('all_three_agree', 0)}/{total} ({100 * status_counts.get('all_three_agree', 0) / total:.1f}%)",
        f"- Two-of-three majorities: {status_counts.get('two_of_three_majority', 0)}/{total} ({100 * status_counts.get('two_of_three_majority', 0) / total:.1f}%)",
        f"- No-majority rows: {status_counts.get('no_majority', 0)}/{total} ({100 * status_counts.get('no_majority', 0) / total:.1f}%)",
        f"- Rows requiring adjudication if using strict review of any disagreement: {status_counts.get('two_of_three_majority', 0) + status_counts.get('no_majority', 0)}",
        "",
        "## Outputs",
        "",
        f"- Consensus status: `{consensus_file.relative_to(PROJECT_ROOT)}`",
        f"- Summary: `{summary_file.relative_to(PROJECT_ROOT)}`",
        f"- Majority-vote feature frequencies: `{category_file.relative_to(PROJECT_ROOT)}`",
        f"- Majority-vote participant frequencies: `{participant_file.relative_to(PROJECT_ROOT)}`",
        f"- Rows for adjudication: `{review_file.relative_to(PROJECT_ROOT)}`",
        "",
        "Treat majority-vote frequencies as provisional. Final manuscript coding still needs a documented adjudication or consensus rule.",
    ]
    report_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Consensus report: {report_file}")
    print(f"All-three agreements: {status_counts.get('all_three_agree', 0)}/{total}")
    print(f"Rows for adjudication: {status_counts.get('two_of_three_majority', 0) + status_counts.get('no_majority', 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
