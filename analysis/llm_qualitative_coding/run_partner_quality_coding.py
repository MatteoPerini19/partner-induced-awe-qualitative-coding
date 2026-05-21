#!/usr/bin/env python3
"""Code partner-induced-awe open-text qualities with local Ollama models.

This script is modeled on the local LLM scoring workflow used in the
awe-depth project: it writes a manifest, calls Ollama deterministically,
validates strict JSON outputs, saves raw JSONL responses, writes normalized
CSV codings, and produces provisional category-frequency reports.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_ROOT / "analysis" / "tables" / "analysis_H1_qualitative_features_for_coding.csv"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "analysis" / "llm_qualitative_coding"
DEFAULT_PROMPT_FILE = SCRIPT_DIR / "partner_quality_coding_prompt.txt"
DEFAULT_MODELS = ["qwen3.5:9b"]
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
DEFAULT_TAGS_URL = "http://127.0.0.1:11434/api/tags"
PROMPT_VERSION = "partner_quality_theme_coding_v1_2026-05-18"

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

SECONDARY_FLAGS = [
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
]

CODING_FLAGS = [
    "ambiguous",
    "too_vague",
    "typo_or_language_issue",
    "not_partner_quality",
    "difficult_to_code",
]

JSON_TEMPLATE = json.dumps(
    {
        "feature_id": "string",
        "primary_category": "one category name",
        "secondary_flags": {name: False for name in SECONDARY_FLAGS},
        "rationale": "one short sentence",
        "confidence": 0,
        "flags": {name: False for name in CODING_FLAGS},
        "overall_comment": "short string",
    },
    ensure_ascii=False,
)

JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "feature_id": {"type": "string"},
        "primary_category": {"type": "string", "enum": CATEGORIES},
        "secondary_flags": {
            "type": "object",
            "additionalProperties": False,
            "properties": {name: {"type": "boolean"} for name in SECONDARY_FLAGS},
            "required": SECONDARY_FLAGS,
        },
        "rationale": {"type": "string"},
        "confidence": {"type": "number"},
        "flags": {
            "type": "object",
            "additionalProperties": False,
            "properties": {name: {"type": "boolean"} for name in CODING_FLAGS},
            "required": CODING_FLAGS,
        },
        "overall_comment": {"type": "string"},
    },
    "required": [
        "feature_id",
        "primary_category",
        "secondary_flags",
        "rationale",
        "confidence",
        "flags",
        "overall_comment",
    ],
}


@dataclass(frozen=True)
class FeatureRecord:
    feature_id: str
    participant_id: str
    feature_rank: str
    feature_text: str
    awe_rating: str
    source_row: int


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Code partner-induced-awe qualitative feature text with local Ollama models."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--prompt-file", type=Path, default=DEFAULT_PROMPT_FILE)
    parser.add_argument("--models", default=",".join(DEFAULT_MODELS))
    parser.add_argument("--ollama-generate-url", default=DEFAULT_OLLAMA_URL)
    parser.add_argument("--ollama-tags-url", default=DEFAULT_TAGS_URL)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--top-p", type=float, default=1.0)
    parser.add_argument("--num-predict", type=int, default=900)
    parser.add_argument(
        "--format-mode",
        choices=["none", "json", "schema"],
        default="schema",
    )
    parser.add_argument("--timeout-seconds", type=float, default=180.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.05)
    parser.add_argument(
        "--max-features",
        type=int,
        default=0,
        help="Maximum number of features to score; 0 means all.",
    )
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="Write manifest and prompt template without calling Ollama.",
    )
    return parser.parse_args()


def parse_model_list(value: str) -> list[str]:
    models = [item.strip() for item in value.split(",") if item.strip()]
    if not models:
        raise SystemExit("--models did not contain any model names")
    return models


def model_slug(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", model).strip("_")


def run_slug(models: list[str], format_mode: str, max_features: int) -> str:
    scope = "all" if max_features == 0 else f"n{max_features}"
    return f"{'_'.join(model_slug(model) for model in models)}_{format_mode}_{scope}"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_features(path: Path, max_features: int = 0) -> list[FeatureRecord]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    required = {
        "participant_id_scored",
        "feature_rank",
        "feature_text",
        "pi_awe_rating_capped_1_10",
    }
    missing = required - set(rows[0].keys() if rows else [])
    if missing:
        raise SystemExit(f"Input file is missing required columns: {', '.join(sorted(missing))}")

    features: list[FeatureRecord] = []
    for index, row in enumerate(rows, start=1):
        participant_id = str(row["participant_id_scored"]).strip()
        feature_rank = str(row["feature_rank"]).strip()
        feature_text = str(row["feature_text"]).strip()
        if not participant_id or not feature_rank or not feature_text:
            continue
        feature_id = f"{participant_id}_feature_{int(float(feature_rank)):02d}"
        features.append(
            FeatureRecord(
                feature_id=feature_id,
                participant_id=participant_id,
                feature_rank=feature_rank,
                feature_text=feature_text,
                awe_rating=str(row.get("pi_awe_rating_capped_1_10", "")).strip(),
                source_row=index,
            )
        )
    if max_features > 0:
        features = features[:max_features]
    return features


def write_manifest(path: Path, features: list[FeatureRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "feature_id",
        "participant_id_scored",
        "feature_rank",
        "feature_text",
        "pi_awe_rating_capped_1_10",
        "source_row",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for item in features:
            writer.writerow(
                {
                    "feature_id": item.feature_id,
                    "participant_id_scored": item.participant_id,
                    "feature_rank": item.feature_rank,
                    "feature_text": item.feature_text,
                    "pi_awe_rating_capped_1_10": item.awe_rating,
                    "source_row": item.source_row,
                }
            )


def build_prompt(template: str, feature: FeatureRecord) -> str:
    return template.format(
        feature_id=feature.feature_id,
        participant_id=feature.participant_id,
        feature_rank=feature.feature_rank,
        awe_rating=feature.awe_rating or "missing",
        feature_text=feature.feature_text,
        json_template=JSON_TEMPLATE,
    )


def installed_ollama_models(tags_url: str, timeout: float) -> tuple[set[str], str]:
    request = urllib.request.Request(tags_url, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        models = {str(item.get("name", "")) for item in data.get("models", [])}
        return {name for name in models if name}, "ollama_api_tags"
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        try:
            completed = subprocess.run(
                ["ollama", "list"],
                check=False,
                capture_output=True,
                text=True,
                timeout=15,
            )
        except (OSError, subprocess.SubprocessError) as cli_exc:
            raise RuntimeError(
                "Could not reach Ollama API and could not run `ollama list`: "
                f"API error={exc}; CLI error={cli_exc}"
            ) from cli_exc
        if completed.returncode != 0:
            raise RuntimeError(
                "Could not reach Ollama API and `ollama list` failed: "
                f"API error={exc}; CLI stderr={completed.stderr.strip()}"
            )
        names = set()
        for line in completed.stdout.splitlines()[1:]:
            parts = line.split()
            if parts:
                names.add(parts[0])
        return names, "ollama_cli_list"


def call_ollama(
    generate_url: str,
    model: str,
    prompt: str,
    temperature: float,
    top_p: float,
    num_predict: int,
    format_mode: str,
    timeout: float,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "options": {
            "temperature": temperature,
            "top_p": top_p,
            "num_predict": num_predict,
        },
    }
    if format_mode == "schema":
        payload["format"] = JSON_SCHEMA
    elif format_mode == "json":
        payload["format"] = "json"
    request = urllib.request.Request(
        generate_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def extract_json_from_response(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    text = re.sub(r"(?is)<think>.*?</think>", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(text[start : end + 1])
    raise


def validate_parsed(parsed: dict[str, Any], feature: FeatureRecord) -> list[str]:
    errors: list[str] = []
    if parsed.get("feature_id") != feature.feature_id:
        errors.append("feature_id mismatch")
    if parsed.get("primary_category") not in CATEGORIES:
        errors.append("primary_category outside codebook")
    confidence = parsed.get("confidence")
    if not isinstance(confidence, (int, float)) or confidence < 0 or confidence > 100:
        errors.append("confidence outside 0-100")

    secondary = parsed.get("secondary_flags")
    if not isinstance(secondary, dict):
        errors.append("secondary_flags is not an object")
    else:
        for name in SECONDARY_FLAGS:
            if not isinstance(secondary.get(name), bool):
                errors.append(f"secondary_flags.{name} is not boolean")

    flags = parsed.get("flags")
    if not isinstance(flags, dict):
        errors.append("flags is not an object")
    else:
        for name in CODING_FLAGS:
            if not isinstance(flags.get(name), bool):
                errors.append(f"flags.{name} is not boolean")

    if not isinstance(parsed.get("rationale"), str) or not parsed.get("rationale", "").strip():
        errors.append("rationale missing")
    if not isinstance(parsed.get("overall_comment"), str):
        errors.append("overall_comment missing")
    return errors


def flatten_result(
    feature: FeatureRecord,
    model: str,
    parsed: dict[str, Any] | None,
    parse_ok: bool,
    validation_errors: list[str],
    error: str,
    prompt_sha: str,
    response_seconds: float | None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "feature_id": feature.feature_id,
        "participant_id_scored": feature.participant_id,
        "feature_rank": feature.feature_rank,
        "feature_text": feature.feature_text,
        "pi_awe_rating_capped_1_10": feature.awe_rating,
        "source_row": feature.source_row,
        "model": model,
        "parse_ok": parse_ok,
        "validation_ok": parse_ok and not validation_errors,
        "validation_errors": "; ".join(validation_errors),
        "error": error,
        "prompt_sha256": prompt_sha,
        "response_seconds": f"{response_seconds:.3f}" if response_seconds is not None else "",
        "prompt_version": PROMPT_VERSION,
    }
    if parsed is None:
        row.update(
            {
                "primary_category": "",
                "confidence": "",
                "rationale": "",
                "overall_comment": "",
            }
        )
        for name in SECONDARY_FLAGS:
            row[f"secondary_{name}"] = ""
        for name in CODING_FLAGS:
            row[f"flag_{name}"] = ""
        return row

    row["primary_category"] = parsed.get("primary_category", "")
    row["confidence"] = parsed.get("confidence", "")
    row["rationale"] = parsed.get("rationale", "")
    row["overall_comment"] = parsed.get("overall_comment", "")
    secondary = parsed.get("secondary_flags") if isinstance(parsed.get("secondary_flags"), dict) else {}
    flags = parsed.get("flags") if isinstance(parsed.get("flags"), dict) else {}
    for name in SECONDARY_FLAGS:
        row[f"secondary_{name}"] = secondary.get(name, "")
    for name in CODING_FLAGS:
        row[f"flag_{name}"] = flags.get(name, "")
    return row


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def category_frequencies(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    valid = [row for row in rows if str(row.get("validation_ok")) == "True" or row.get("validation_ok") is True]
    total = len(valid)
    out: list[dict[str, Any]] = []
    by_category = {cat: 0 for cat in CATEGORIES}
    for row in valid:
        category = str(row.get("primary_category", ""))
        if category in by_category:
            by_category[category] += 1
    for category, n in sorted(by_category.items(), key=lambda item: (-item[1], item[0])):
        out.append(
            {
                "primary_category": category,
                "feature_n": n,
                "feature_percent": 100 * n / total if total else 0,
                "valid_feature_total": total,
            }
        )
    return out


def participant_frequencies(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    valid = [row for row in rows if str(row.get("validation_ok")) == "True" or row.get("validation_ok") is True]
    participants = sorted({str(row.get("participant_id_scored", "")) for row in valid})
    total_participants = len(participants)
    mentions: dict[str, set[str]] = {cat: set() for cat in CATEGORIES}
    for row in valid:
        category = str(row.get("primary_category", ""))
        participant = str(row.get("participant_id_scored", ""))
        if category in mentions and participant:
            mentions[category].add(participant)
    out = []
    for category, ids in sorted(mentions.items(), key=lambda item: (-len(item[1]), item[0])):
        out.append(
            {
                "primary_category": category,
                "participant_n": len(ids),
                "participant_percent": 100 * len(ids) / total_participants if total_participants else 0,
                "valid_participant_total": total_participants,
            }
        )
    return out


def cohen_kappa(categories_a: list[str], categories_b: list[str]) -> tuple[float, float, float]:
    if len(categories_a) != len(categories_b):
        raise ValueError("Category vectors have different lengths")
    n = len(categories_a)
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    po = sum(a == b for a, b in zip(categories_a, categories_b)) / n
    pe = 0.0
    for category in CATEGORIES:
        pa = sum(a == category for a in categories_a) / n
        pb = sum(b == category for b in categories_b) / n
        pe += pa * pb
    if pe == 1:
        return float("nan"), po, pe
    return (po - pe) / (1 - pe), po, pe


def agreement_tables(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    models = sorted({str(row["model"]) for row in rows})
    if len(models) < 2:
        return [], []
    by_model_feature = {
        (str(row["model"]), str(row["feature_id"])): row
        for row in rows
        if row.get("validation_ok") is True or str(row.get("validation_ok")) == "True"
    }
    agreement_rows: list[dict[str, Any]] = []
    confusion_rows: list[dict[str, Any]] = []
    for i, model_a in enumerate(models):
        for model_b in models[i + 1 :]:
            common_ids = sorted(
                {
                    feature_id
                    for model, feature_id in by_model_feature
                    if model == model_a and (model_b, feature_id) in by_model_feature
                }
            )
            cats_a = [str(by_model_feature[(model_a, fid)]["primary_category"]) for fid in common_ids]
            cats_b = [str(by_model_feature[(model_b, fid)]["primary_category"]) for fid in common_ids]
            kappa, po, pe = cohen_kappa(cats_a, cats_b)
            agreement_rows.append(
                {
                    "model_a": model_a,
                    "model_b": model_b,
                    "n_common_features": len(common_ids),
                    "percent_agreement": po * 100,
                    "chance_agreement": pe * 100,
                    "cohen_kappa": kappa,
                }
            )
            counts: dict[tuple[str, str], int] = {}
            for a, b in zip(cats_a, cats_b):
                counts[(a, b)] = counts.get((a, b), 0) + 1
            for (cat_a, cat_b), count in sorted(counts.items()):
                confusion_rows.append(
                    {
                        "model_a": model_a,
                        "model_b": model_b,
                        "model_a_category": cat_a,
                        "model_b_category": cat_b,
                        "n": count,
                    }
                )
    return agreement_rows, confusion_rows


def write_report(
    path: Path,
    *,
    models: list[str],
    installed_source: str,
    missing_models: list[str],
    features: list[FeatureRecord],
    rows: list[dict[str, Any]],
    feature_freq: list[dict[str, Any]],
    participant_freq: list[dict[str, Any]],
    agreement_rows: list[dict[str, Any]],
    elapsed_seconds: float,
) -> None:
    valid_rows = [row for row in rows if row.get("validation_ok") is True]
    parse_ok = sum(1 for row in rows if row.get("parse_ok") is True)
    validation_ok = sum(1 for row in rows if row.get("validation_ok") is True)
    response_times = [
        float(row["response_seconds"])
        for row in rows
        if str(row.get("response_seconds", "")).strip()
    ]
    lines = [
        "# Partner-Quality Local LLM Coding Report",
        "",
        f"Generated by `run_partner_quality_coding.py` using prompt version `{PROMPT_VERSION}`.",
        "",
        "## Source Files",
        "",
        "- Input features: `analysis/tables/analysis_H1_qualitative_features_for_coding.csv`",
        "- Prompt template: `analysis/llm_qualitative_coding/partner_quality_coding_prompt.txt`",
        "",
        "## Models",
        "",
        f"- Requested models: {', '.join(models)}",
        f"- Installed-model source: `{installed_source}`",
        f"- Missing models: {', '.join(missing_models) if missing_models else 'none'}",
        "",
        "## Processing Summary",
        "",
        f"- Features selected: {len(features)}",
        f"- Model-feature rows attempted: {len(rows)}",
        f"- Parseable JSON rows: {parse_ok}/{len(rows)}",
        f"- Schema-valid rows: {validation_ok}/{len(rows)}",
        f"- Elapsed wall time: {elapsed_seconds / 60:.2f} minutes",
    ]
    if response_times:
        lines.extend(
            [
                f"- Mean Ollama response time: {statistics.mean(response_times):.2f}s",
                f"- Median Ollama response time: {statistics.median(response_times):.2f}s",
                f"- Response-time range: {min(response_times):.2f}-{max(response_times):.2f}s",
            ]
        )
    lines.extend(["", "## Feature-Level Frequencies", ""])
    lines.append("| primary_category | n | % |")
    lines.append("| --- | ---: | ---: |")
    for row in feature_freq:
        lines.append(
            f"| {row['primary_category']} | {row['feature_n']} | {float(row['feature_percent']):.1f} |"
        )
    lines.extend(["", "## Participant-Level Frequencies", ""])
    lines.append("| primary_category | participants | % |")
    lines.append("| --- | ---: | ---: |")
    for row in participant_freq:
        lines.append(
            f"| {row['primary_category']} | {row['participant_n']} | {float(row['participant_percent']):.1f} |"
        )
    lines.extend(["", "## Agreement", ""])
    if agreement_rows:
        lines.append("| model_a | model_b | n | agreement % | kappa |")
        lines.append("| --- | --- | ---: | ---: | ---: |")
        for row in agreement_rows:
            lines.append(
                f"| {row['model_a']} | {row['model_b']} | {row['n_common_features']} | "
                f"{float(row['percent_agreement']):.1f} | {float(row['cohen_kappa']):.3f} |"
            )
    else:
        lines.append(
            "Only one validated coder/model is currently available, so Cohen's kappa is not yet computed. "
            "Run a second local model on the same manifest to compute model-model agreement."
        )
    ambiguous_count = sum(
        1
        for row in valid_rows
        if str(row.get("flag_ambiguous", "")).casefold() == "true"
        or str(row.get("flag_difficult_to_code", "")).casefold() == "true"
    )
    lines.extend(
        [
            "",
            "## Review Notes",
            "",
            f"- Rows flagged ambiguous or difficult to code: {ambiguous_count}",
            "- Treat single-model category frequencies as provisional until a second model or human coder is added.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    models = parse_model_list(args.models)
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    slug = run_slug(models, args.format_mode, args.max_features)

    features = read_features(args.input, args.max_features)
    if not features:
        raise SystemExit("No features found to code")
    prompt_template = args.prompt_file.read_text(encoding="utf-8")
    manifest_file = output_dir / f"feature_manifest_{slug}.csv"
    write_manifest(manifest_file, features)
    (output_dir / f"prompt_template_{slug}.txt").write_text(prompt_template, encoding="utf-8")

    if args.prepare_only:
        print(f"Prepared manifest: {manifest_file}")
        print(f"Features: {len(features)}")
        return 0

    installed, installed_source = installed_ollama_models(args.ollama_tags_url, args.timeout_seconds)
    missing = [model for model in models if model not in installed]
    scored_models = [model for model in models if model in installed]
    if not scored_models:
        raise SystemExit(
            "None of the requested models are installed in Ollama. "
            f"Requested: {', '.join(models)}; installed: {', '.join(sorted(installed)) or 'none'}"
        )

    raw_file = output_dir / f"raw_outputs_{slug}.jsonl"
    scores_file = output_dir / f"model_codings_{slug}.csv"
    feature_freq_file = output_dir / f"category_frequencies_{slug}.csv"
    participant_freq_file = output_dir / f"participant_category_frequencies_{slug}.csv"
    agreement_file = output_dir / f"agreement_{slug}.csv"
    confusion_file = output_dir / f"confusion_matrix_{slug}.csv"
    report_file = output_dir / f"coding_report_{slug}.md"

    rows: list[dict[str, Any]] = []
    start_all = time.time()
    with raw_file.open("w", encoding="utf-8") as raw_handle:
        for model in scored_models:
            for index, feature in enumerate(features, start=1):
                prompt = build_prompt(prompt_template, feature)
                prompt_sha = sha256_text(prompt)
                parsed: dict[str, Any] | None = None
                parse_ok = False
                validation_errors: list[str] = []
                error = ""
                response_seconds: float | None = None
                raw_response: dict[str, Any] | None = None
                try:
                    start = time.time()
                    raw_response = call_ollama(
                        args.ollama_generate_url,
                        model,
                        prompt,
                        args.temperature,
                        args.top_p,
                        args.num_predict,
                        args.format_mode,
                        args.timeout_seconds,
                    )
                    response_seconds = time.time() - start
                    parsed = extract_json_from_response(str(raw_response.get("response", "")))
                    parse_ok = True
                    validation_errors = validate_parsed(parsed, feature)
                except Exception as exc:  # noqa: BLE001 - preserve row-level errors
                    error = repr(exc)

                rows.append(
                    flatten_result(
                        feature,
                        model,
                        parsed,
                        parse_ok,
                        validation_errors,
                        error,
                        prompt_sha,
                        response_seconds,
                    )
                )
                raw_handle.write(
                    json.dumps(
                        {
                            "feature_id": feature.feature_id,
                            "participant_id_scored": feature.participant_id,
                            "feature_rank": feature.feature_rank,
                            "feature_text": feature.feature_text,
                            "model": model,
                            "parse_ok": parse_ok,
                            "validation_errors": validation_errors,
                            "error": error,
                            "prompt_sha256": prompt_sha,
                            "response_seconds": response_seconds,
                            "raw_response": raw_response,
                            "parsed": parsed,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                if index % 25 == 0 or index == len(features):
                    print(
                        f"{model}: coded {index}/{len(features)} features",
                        file=sys.stderr,
                        flush=True,
                    )
                time.sleep(args.sleep_seconds)

    write_rows(scores_file, rows)
    feature_freq = category_frequencies(rows)
    participant_freq = participant_frequencies(rows)
    agreement_rows, confusion_rows = agreement_tables(rows)
    write_rows(feature_freq_file, feature_freq)
    write_rows(participant_freq_file, participant_freq)
    write_rows(agreement_file, agreement_rows)
    write_rows(confusion_file, confusion_rows)
    write_report(
        report_file,
        models=models,
        installed_source=installed_source,
        missing_models=missing,
        features=features,
        rows=rows,
        feature_freq=feature_freq,
        participant_freq=participant_freq,
        agreement_rows=agreement_rows,
        elapsed_seconds=time.time() - start_all,
    )

    print(f"Features coded: {len(features)}")
    print(f"Models scored: {', '.join(scored_models)}")
    if missing:
        print(f"Missing models: {', '.join(missing)}")
    print(f"Scores: {scores_file}")
    print(f"Report: {report_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
