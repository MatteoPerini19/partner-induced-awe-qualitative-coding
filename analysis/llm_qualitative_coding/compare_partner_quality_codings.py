#!/usr/bin/env python3
"""Compare two partner-quality LLM coding passes.

The main coding script computes agreement only when two models are scored in
the same run. This companion script compares two existing validated coding CSVs
so a second model can be added without rerunning the first model.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "analysis" / "llm_qualitative_coding"
DEFAULT_A = DEFAULT_OUTPUT_DIR / "model_codings_qwen3_5_9b_schema_all.csv"
DEFAULT_B = DEFAULT_OUTPUT_DIR / "model_codings_gemma4_e4b_schema_all.csv"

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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare two LLM partner-quality coding CSVs.")
    parser.add_argument("--coding-a", type=Path, default=DEFAULT_A)
    parser.add_argument("--coding-b", type=Path, default=DEFAULT_B)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--slug", default="")
    return parser.parse_args()


def slugify(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_")


def read_rows(path: Path) -> list[dict[str, Any]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_rows(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def is_valid(row: dict[str, Any]) -> bool:
    return str(row.get("validation_ok", "")).strip().casefold() == "true"


def model_name(rows: list[dict[str, Any]], fallback: str) -> str:
    models = sorted({str(row.get("model", "")).strip() for row in rows if str(row.get("model", "")).strip()})
    return models[0] if len(models) == 1 else fallback


def cohen_kappa(categories_a: list[str], categories_b: list[str]) -> tuple[float, float, float]:
    if len(categories_a) != len(categories_b):
        raise ValueError("Category vectors have different lengths")
    n = len(categories_a)
    if n == 0:
        return math.nan, math.nan, math.nan
    observed = sum(a == b for a, b in zip(categories_a, categories_b)) / n
    expected = 0.0
    for category in CATEGORIES:
        pa = sum(a == category for a in categories_a) / n
        pb = sum(b == category for b in categories_b) / n
        expected += pa * pb
    if expected == 1:
        return math.nan, observed, expected
    return (observed - expected) / (1 - expected), observed, expected


def frequency_rows(model: str, categories: list[str], total: int) -> dict[str, dict[str, Any]]:
    counts = Counter(categories)
    return {
        category: {
            f"{model}_n": counts.get(category, 0),
            f"{model}_percent": 100 * counts.get(category, 0) / total if total else 0,
        }
        for category in CATEGORIES
    }


def main() -> int:
    args = parse_args()
    rows_a = read_rows(args.coding_a)
    rows_b = read_rows(args.coding_b)
    model_a = model_name(rows_a, args.coding_a.stem)
    model_b = model_name(rows_b, args.coding_b.stem)
    slug = args.slug or f"{slugify(model_a)}_vs_{slugify(model_b)}_schema_all"

    valid_a = {str(row["feature_id"]): row for row in rows_a if is_valid(row)}
    valid_b = {str(row["feature_id"]): row for row in rows_b if is_valid(row)}
    common_ids = sorted(set(valid_a) & set(valid_b))
    cats_a = [str(valid_a[fid]["primary_category"]) for fid in common_ids]
    cats_b = [str(valid_b[fid]["primary_category"]) for fid in common_ids]
    kappa, observed, expected = cohen_kappa(cats_a, cats_b)

    agreement_file = args.output_dir / f"agreement_{slug}.csv"
    confusion_file = args.output_dir / f"confusion_matrix_{slug}.csv"
    disagreement_file = args.output_dir / f"disagreements_{slug}.csv"
    frequency_file = args.output_dir / f"category_frequency_comparison_{slug}.csv"
    report_file = args.output_dir / f"coding_agreement_report_{slug}.md"

    agreement_rows = [
        {
            "model_a": model_a,
            "model_b": model_b,
            "n_valid_model_a": len(valid_a),
            "n_valid_model_b": len(valid_b),
            "n_common_features": len(common_ids),
            "n_agree": sum(a == b for a, b in zip(cats_a, cats_b)),
            "percent_agreement": observed * 100,
            "chance_agreement": expected * 100,
            "cohen_kappa": kappa,
        }
    ]
    write_rows(agreement_file, agreement_rows)

    confusion_counts = Counter(zip(cats_a, cats_b))
    confusion_rows = [
        {
            "model_a": model_a,
            "model_b": model_b,
            "model_a_category": category_a,
            "model_b_category": category_b,
            "n": count,
        }
        for (category_a, category_b), count in sorted(confusion_counts.items())
    ]
    write_rows(confusion_file, confusion_rows)

    disagreements = []
    for fid, category_a, category_b in zip(common_ids, cats_a, cats_b):
        if category_a == category_b:
            continue
        row_a = valid_a[fid]
        row_b = valid_b[fid]
        disagreements.append(
            {
                "feature_id": fid,
                "participant_id_scored": row_a.get("participant_id_scored", ""),
                "feature_rank": row_a.get("feature_rank", ""),
                "feature_text": row_a.get("feature_text", ""),
                "model_a": model_a,
                "model_a_category": category_a,
                "model_a_confidence": row_a.get("confidence", ""),
                "model_a_rationale": row_a.get("rationale", ""),
                "model_b": model_b,
                "model_b_category": category_b,
                "model_b_confidence": row_b.get("confidence", ""),
                "model_b_rationale": row_b.get("rationale", ""),
            }
        )
    write_rows(disagreement_file, disagreements)

    freq_a = frequency_rows(model_a, cats_a, len(common_ids))
    freq_b = frequency_rows(model_b, cats_b, len(common_ids))
    frequency_rows_out = []
    for category in CATEGORIES:
        row = {"primary_category": category}
        row.update(freq_a[category])
        row.update(freq_b[category])
        row["n_difference_model_b_minus_model_a"] = row[f"{model_b}_n"] - row[f"{model_a}_n"]
        row["percent_difference_model_b_minus_model_a"] = (
            row[f"{model_b}_percent"] - row[f"{model_a}_percent"]
        )
        frequency_rows_out.append(row)
    frequency_rows_out.sort(key=lambda row: (-row[f"{model_a}_n"], row["primary_category"]))
    write_rows(frequency_file, frequency_rows_out)

    lines = [
        "# Partner-Quality Coding Agreement",
        "",
        f"- Model A: `{model_a}`",
        f"- Model B: `{model_b}`",
        f"- Valid model A rows: {len(valid_a)}",
        f"- Valid model B rows: {len(valid_b)}",
        f"- Common valid feature IDs: {len(common_ids)}",
        f"- Exact category agreements: {agreement_rows[0]['n_agree']}/{len(common_ids)} ({observed * 100:.1f}%)",
        f"- Chance agreement: {expected * 100:.1f}%",
        f"- Cohen's kappa: {kappa:.3f}",
        f"- Disagreements needing adjudication: {len(disagreements)}",
        "",
        "## Outputs",
        "",
        f"- Agreement summary: `{agreement_file.relative_to(PROJECT_ROOT)}`",
        f"- Confusion matrix: `{confusion_file.relative_to(PROJECT_ROOT)}`",
        f"- Disagreement rows: `{disagreement_file.relative_to(PROJECT_ROOT)}`",
        f"- Frequency comparison: `{frequency_file.relative_to(PROJECT_ROOT)}`",
        "",
        "Treat agreement as model-model reliability evidence. Final manuscript coding should use a documented adjudication or consensus rule before making strong claims from categories.",
    ]
    report_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Agreement: {agreement_file}")
    print(f"Report: {report_file}")
    print(f"Cohen's kappa: {kappa:.3f}")
    print(f"Percent agreement: {observed * 100:.1f}")
    print(f"Disagreements: {len(disagreements)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
