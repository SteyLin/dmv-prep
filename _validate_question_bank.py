#!/usr/bin/env python3
"""Static quality audit for every DriveReady Hub question bank."""
import argparse
import ast
import collections
import json
import os
import re
import sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_FILES = ("_uk_data.py", "_ca_data.py", "_au_data.py", "_ie_data.py", "_de_data.py")
ARTIFICIAL = re.compile(r"\b(query|fulfills|perfectly matches|absolute restriction perfectly)\b", re.I)
SUSPICIOUS = (
    (re.compile(r"basic speed law", re.I), re.compile(r"fastest (car|vehicle)", re.I), "California Basic Speed Law must not key the fastest-vehicle option."),
)


def normalize(value):
    return re.sub(r"\W+", " ", str(value).lower()).strip()


def load_states():
    raw = open(os.path.join(ROOT, "questions.js"), encoding="utf-8").read()
    match = re.search(r"window\.QUESTIONS\s*=\s*(\{.*\})\s*;?\s*$", raw, re.S)
    if not match:
        raise ValueError("questions.js does not contain parseable JSON")
    data = json.loads(match.group(1))
    return [(f"us-{code}", item["questions"], "standard") for code, item in sorted(data.items())]


def literal_assignment(path):
    tree = ast.parse(open(path, encoding="utf-8").read(), path)
    assignments = [node for node in tree.body if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)]
    if len(assignments) != 1:
        raise ValueError(f"{os.path.basename(path)} must contain one top-level data assignment")
    target = assignments[0].targets[0]
    if not isinstance(target, ast.Name):
        raise ValueError(f"{os.path.basename(path)} assignment target must be a name")
    return target.id.lower(), ast.literal_eval(assignments[0].value)


def load_countries():
    banks = []
    for filename in DATA_FILES:
        code, data = literal_assignment(os.path.join(ROOT, filename))
        if "questions" in data:
            banks.append((code, data["questions"], "standard"))
        else:
            questions = []
            for category in data.get("categories", []):
                questions.extend(category.get("questions", []))
            banks.append((code, questions, "bilingual" if code == "de" else "standard"))
    return banks


def fields(question, mode):
    if mode == "bilingual":
        return question.get("q_en"), question.get("options_en"), question.get("e_en")
    return question.get("q"), question.get("options"), question.get("explanation")


def audit():
    banks = load_states() + load_countries()
    hard_errors = []
    manual = []
    bank_rows = []
    total = 0
    sourced = 0
    verified_claims = 0
    exact_global = collections.defaultdict(list)

    for bank, questions, mode in banks:
        exact_local = collections.defaultdict(list)
        bank_hard_before = len(hard_errors)
        bank_manual_before = len(manual)
        for number, question in enumerate(questions, 1):
            total += 1
            prefix = f"{bank}#{number}"
            stem, options, explanation = fields(question, mode)
            if not isinstance(stem, str) or not stem.strip():
                hard_errors.append(f"{prefix}: empty question")
                continue
            if not isinstance(options, list) or len(options) < 2 or any(not isinstance(option, str) or not option.strip() for option in options):
                hard_errors.append(f"{prefix}: empty or invalid options")
                continue
            answer = question.get("answer")
            if not isinstance(answer, int) or answer < 0 or answer >= len(options):
                hard_errors.append(f"{prefix}: answer index outside option range")
                continue
            if len({normalize(option) for option in options}) != len(options):
                hard_errors.append(f"{prefix}: duplicate option text")
            if not isinstance(explanation, str) or not explanation.strip():
                hard_errors.append(f"{prefix}: empty explanation")
            elif ARTIFICIAL.search(explanation):
                manual.append(f"{prefix}: artificial evaluator wording in explanation")

            source_url = question.get("officialSourceUrl")
            source_title = question.get("officialSourceTitle")
            source_section = question.get("officialSourceSection")
            verified_date = question.get("lastVerified")
            claimed_verified = question.get("needsManualReview") is False or any((source_url, source_title, source_section, verified_date))
            if source_url:
                parsed = urlparse(source_url)
                if parsed.scheme != "https" or not parsed.hostname:
                    hard_errors.append(f"{prefix}: invalid officialSourceUrl")
                else:
                    sourced += 1
            if claimed_verified:
                verified_claims += 1
                if not all((source_url, source_title, source_section, verified_date)):
                    hard_errors.append(f"{prefix}: verified claim lacks complete source URL/title/section/date")
            if question.get("needsManualReview") is True:
                manual.append(f"{prefix}: explicitly marked needsManualReview")

            for stem_pattern, answer_pattern, message in SUSPICIOUS:
                if stem_pattern.search(stem) and answer_pattern.search(options[answer]):
                    hard_errors.append(f"{prefix}: {message}")

            key = normalize(stem)
            exact_local[key].append(number)
            exact_global[key].append(prefix)

        local_duplicates = [numbers for numbers in exact_local.values() if len(numbers) > 1]
        for numbers in local_duplicates:
            manual.append(f"{bank}: exact duplicate question numbers {numbers}")
        bank_rows.append({
            "bank": bank,
            "questions": len(questions),
            "hardErrors": len(hard_errors) - bank_hard_before,
            "manualReviewSignals": len(manual) - bank_manual_before,
        })

    cross_duplicates = [locations for locations in exact_global.values() if len(locations) > 1]
    # Cross-jurisdiction repeats are tracked separately from unresolved manual
    # review. They are adjudicated in reports/question-duplicate-adjudication.md;
    # merging them would erase jurisdiction-specific bank context.

    return {
        "status": "PASS" if not hard_errors else "FAIL",
        "totalQuestions": total,
        "banks": bank_rows,
        "questionsWithOfficialSourceUrl": sourced,
        "verifiedClaims": verified_claims,
        "hardErrors": hard_errors,
        "manualReviewSignals": manual,
        "manualDuplicateSignalsRemaining": sum("exact duplicate" in item for item in manual),
        "crossBankDuplicateGroups": len(cross_duplicates),
        "crossBankDuplicateLocations": cross_duplicates,
    }


def write_report(result, path):
    lines = [
        "# Question Bank Manual Review Report",
        "",
        "Generated by `_validate_question_bank.py`. Structural failures block release; review signals do not prove an error and must be checked against the relevant official source.",
        "",
        f"- Total questions: **{result['totalQuestions']}**",
        f"- Structural status: **{result['status']}**",
        f"- Questions with an official source URL: **{result['questionsWithOfficialSourceUrl']}**",
        f"- Explicit verified claims: **{result['verifiedClaims']}**",
        f"- Cross-bank exact-stem groups: **{result['crossBankDuplicateGroups']}**",
        "",
        "## Bank summary",
        "",
        "| Bank | Questions | Hard errors | Manual-review signals |",
        "|---|---:|---:|---:|",
    ]
    for row in result["banks"]:
        lines.append(f"| {row['bank']} | {row['questions']} | {row['hardErrors']} | {row['manualReviewSignals']} |")
    lines.extend(["", "## Structural errors", ""])
    lines.extend([f"- {item}" for item in result["hardErrors"]] or ["- None."])
    lines.extend(["", "## Manual review signals", ""])
    lines.extend([f"- {item}" for item in result["manualReviewSignals"]] or ["- None."])
    lines.extend(["", "## Scope note", "", "A valid answer index proves only that an option is selected. Questions without complete question-level official-source fields are not represented here as semantically verified. They remain outside any newly promoted indexable pilot scope until reviewed against the responsible authority.", ""])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    result = audit()
    if args.report:
        write_report(result, args.report)
    print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
