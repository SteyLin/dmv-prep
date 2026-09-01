#!/usr/bin/env python3
"""Fail-closed structural audit for the four indexable pilot DMV banks.

This does not replace manual official-source verification. It enforces the
machine-checkable contract after that review is merged into questions.js.
"""
import argparse
import collections
import difflib
import json
import os
import re
import sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
EXPECTED = {"ca": 58, "tx": 54, "fl": 50, "ny": 85}
ALLOWED = {
    "ca": {"dmv.ca.gov"},
    "tx": {"dps.texas.gov", "txdot.gov", "statutes.capitol.texas.gov", "tcss.legis.texas.gov"},
    "fl": {"flhsmv.gov", "leg.state.fl.us", "flsenate.gov"},
    "ny": {"dmv.ny.gov", "nysenate.gov", "ny.gov"},
}
REQUIRED = (
    "q", "options", "answer", "explanation", "officialSourceUrl",
    "officialSourceTitle", "officialSourceSection", "lastVerified",
    "whyOtherChoicesAreWrong", "needsManualReview",
)
BANNED = re.compile(r"\b(query|fulfills|perfectly matches|absolute restriction perfectly)\b", re.I)
DATE = "2026-08-22"


def norm(value):
    return re.sub(r"\W+", " ", value.lower()).strip()


def official_host(state, value):
    host = (urlparse(value).hostname or "").lower()
    return any(host == allowed or host.endswith("." + allowed) for allowed in ALLOWED[state])


def load_questions():
    raw = open(os.path.join(ROOT, "questions.js"), encoding="utf-8").read()
    match = re.search(r"window\.QUESTIONS\s*=\s*(\{.*\})\s*;?\s*$", raw, re.S)
    if not match:
        raise ValueError("questions.js does not contain parseable window.QUESTIONS JSON")
    return json.loads(match.group(1))


def audit():
    banks = load_questions()
    guides = json.load(open(os.path.join(ROOT, "pilot_state_guides.json"), encoding="utf-8"))
    errors, warnings, state_results = [], [], {}
    all_questions = []

    for state, expected_count in EXPECTED.items():
        questions = banks.get(state, {}).get("questions", [])
        if len(questions) != expected_count:
            errors.append(f"{state}: expected {expected_count} questions, found {len(questions)}")
        exact = collections.defaultdict(list)
        for number, question in enumerate(questions, 1):
            prefix = f"{state}#{number}"
            missing = [field for field in REQUIRED if question.get(field) in (None, "", [])]
            if missing:
                errors.append(f"{prefix}: missing {missing}")
                continue
            options = question["options"]
            answer = question["answer"]
            if len(options) != 3 or answer not in {0, 1, 2}:
                errors.append(f"{prefix}: requires exactly three options and answer index 0..2")
                continue
            if len({norm(str(option)) for option in options}) != 3:
                errors.append(f"{prefix}: duplicate option text")
            if question["needsManualReview"] is not False:
                errors.append(f"{prefix}: needsManualReview must be false")
            if question["lastVerified"] != DATE:
                errors.append(f"{prefix}: lastVerified must be {DATE}")
            if not official_host(state, question["officialSourceUrl"]):
                errors.append(f"{prefix}: non-official source host {question['officialSourceUrl']}")
            if len(question["explanation"].strip()) < 40:
                errors.append(f"{prefix}: explanation is not sufficiently instructional")
            text = " ".join([question["q"], question["explanation"]])
            if BANNED.search(text):
                errors.append(f"{prefix}: evaluator/artificial wording detected")
            wrong = question["whyOtherChoicesAreWrong"]
            expected_wrong = {0, 1, 2} - {answer}
            got_wrong = {item.get("optionIndex") for item in wrong}
            if len(wrong) != 2 or got_wrong != expected_wrong:
                errors.append(f"{prefix}: wrong-choice coverage mismatch")
            else:
                for item in wrong:
                    index = item["optionIndex"]
                    if item.get("option") != options[index]:
                        errors.append(f"{prefix}: wrong-choice option text mismatch at {index}")
                    explanation = item.get("explanation", "").strip()
                    if len(explanation) < 24 or BANNED.search(explanation):
                        errors.append(f"{prefix}: weak/artificial wrong-choice explanation at {index}")
            # If the keyed option contains a distinctive number, the teaching
            # explanation must repeat at least one such number.
            answer_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", str(options[answer])))
            explanation_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", question["explanation"]))
            if answer_numbers and not answer_numbers.intersection(explanation_numbers):
                errors.append(f"{prefix}: numeric key is not reflected in explanation")
            exact[norm(question["q"])].append(number)
            all_questions.append((state, number, question["q"]))
        duplicates = [numbers for numbers in exact.values() if len(numbers) > 1]
        if duplicates:
            errors.append(f"{state}: exact duplicate stems {duplicates}")
        state_results[state] = {
            "questions": len(questions),
            "sourced": sum(
                all(q.get(field) not in (None, "", []) for field in REQUIRED)
                and q.get("needsManualReview") is False
                for q in questions
            ),
            "needsManualReview": sum(q.get("needsManualReview") is True for q in questions),
        }

    # High similarity is a review signal, not automatically an error; distinct
    # red/yellow signal or state-specific variants can legitimately be similar.
    for i, (state_a, num_a, stem_a) in enumerate(all_questions):
        for state_b, num_b, stem_b in all_questions[i + 1:]:
            ratio = difflib.SequenceMatcher(None, norm(stem_a), norm(stem_b)).ratio()
            if ratio >= 0.94:
                warnings.append({"type": "near_duplicate", "a": f"{state_a}#{num_a}", "b": f"{state_b}#{num_b}", "ratio": round(ratio, 3)})

    if set(guides) != set(EXPECTED):
        errors.append("pilot_state_guides.json must contain exactly ca, tx, fl, ny")
    heading_sequences = []
    for state in EXPECTED:
        guide = guides.get(state, {})
        sections = guide.get("sections", [])
        resources = guide.get("officialResources", [])
        if not guide.get("lastVerified") or len(sections) < 5 or len(resources) < 3:
            errors.append(f"{state}: incomplete pilot guide")
        headings = tuple(section.get("heading") for section in sections)
        heading_sequences.append(headings)
        for section_number, section in enumerate(sections, 1):
            for paragraph_number, paragraph in enumerate(section.get("paragraphs", []), 1):
                urls = paragraph.get("sourceUrls", [])
                if not paragraph.get("text") or not urls:
                    errors.append(f"{state} guide {section_number}.{paragraph_number}: missing text/source")
                for url in urls:
                    if not official_host(state, url):
                        errors.append(f"{state} guide {section_number}.{paragraph_number}: non-official URL {url}")
        for resource in resources:
            if not resource.get("label") or not official_host(state, resource.get("url", "")):
                errors.append(f"{state}: invalid official resource {resource}")
    if len(set(heading_sequences)) != 4:
        errors.append("pilot guides reuse the same heading sequence")

    return {
        "status": "PASS" if not errors else "FAIL",
        "expectedTotal": sum(EXPECTED.values()),
        "actualTotal": sum(result["questions"] for result in state_results.values()),
        "states": state_results,
        "errors": errors,
        "warnings": warnings,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="print compact JSON")
    args = parser.parse_args()
    result = audit()
    print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
