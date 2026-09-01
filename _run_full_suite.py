#!/usr/bin/env python3
"""Run the complete local quality/build suite for the static site."""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
GENERATORS = ("_gen_states.py", "_gen_uk.py", "_gen_ca.py", "_gen_au.py", "_gen_ie.py", "_gen_de.py")
COUNTRIES = ("uk", "ca", "au", "ie", "de")
NODE = "/Users/kadir/.hermes/node/bin/node"


def run(command, expected=0):
    process = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if process.returncode != expected:
        raise AssertionError({
            "command": command,
            "expected": expected,
            "actual": process.returncode,
            "stdout": process.stdout[-3000:],
            "stderr": process.stderr[-3000:],
        })
    return process.stdout


def hash_file(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def parse_questions():
    raw = open(os.path.join(ROOT, "questions.js"), encoding="utf-8").read()
    match = re.search(r"window\.QUESTIONS\s*=\s*(\{.*\})\s*;?\s*$", raw, re.S)
    if not match:
        raise AssertionError("questions.js is not parseable")
    return json.loads(match.group(1))


def write_state_intermediate():
    with open("/tmp/states.json", "w", encoding="utf-8") as handle:
        json.dump(parse_questions(), handle, ensure_ascii=False)


def quiz_outputs():
    outputs = glob.glob(os.path.join(ROOT, "dmv", "*", "index.html"))
    outputs.extend(os.path.join(ROOT, country, "index.html") for country in COUNTRIES)
    if len(outputs) != 40:
        raise AssertionError(f"expected 40 quiz outputs, found {len(outputs)}")
    return sorted(outputs)


def validate_inline_scripts():
    checked = 0
    for path in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True):
        text = open(path, encoding="utf-8").read()
        for attributes, body in re.findall(r"<script([^>]*)>(.*?)</script>", text, re.S | re.I):
            if re.search(r"type=[\"']application/ld\+json[\"']", attributes, re.I):
                json.loads(body)
                checked += 1
                continue
            if "src=" in attributes.lower() or not body.strip():
                continue
            fd, temp_path = tempfile.mkstemp(prefix="hermes-inline-js-", suffix=".js")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(body)
                process = subprocess.run([NODE, "--check", temp_path], capture_output=True, text=True)
                if process.returncode:
                    raise AssertionError(f"inline JS failed in {os.path.relpath(path, ROOT)}: {process.stderr}")
                checked += 1
            finally:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
    return checked


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", help="optional local Cloudflare Pages runtime")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    root_python = sorted(glob.glob(os.path.join(ROOT, "*.py")))
    run([sys.executable, "-m", "py_compile", *root_python])
    for path in sorted(glob.glob(os.path.join(ROOT, "*.js"))):
        run([NODE, "--check", path])

    ET.parse(os.path.join(ROOT, "sitemap.xml"))
    json.load(open(os.path.join(ROOT, "state_official_sources.json"), encoding="utf-8"))
    json.load(open(os.path.join(ROOT, "pilot_state_guides.json"), encoding="utf-8"))

    question_result = json.loads(run([sys.executable, "_validate_question_bank.py", "--json"]))
    if question_result["status"] != "PASS":
        raise AssertionError(question_result)
    if question_result["manualDuplicateSignalsRemaining"] != 0:
        raise AssertionError("unresolved duplicate signals remain")

    duplicate_report = open("reports/question-duplicate-adjudication.md", encoding="utf-8").read()
    for required in ("Original groups reviewed: **47**", "Unresolved duplicate signals: **0**"):
        if required not in duplicate_report:
            raise AssertionError(f"duplicate adjudication report lacks: {required}")
    source_report = open("reports/high-risk-question-source-audit.md", encoding="utf-8").read()
    for required in ("Total sampled: **39**", "Questions changed after official-source review: **15**", "Sampled questions left unresolved: **0**"):
        if required not in source_report:
            raise AssertionError(f"high-risk source audit lacks: {required}")

    site_command = [sys.executable, "_validate_site_quality.py", "--json"]
    if args.base_url:
        site_command.extend(["--base-url", args.base_url])
    site_result = json.loads(run(site_command))
    if site_result["status"] != "PASS":
        raise AssertionError(site_result)

    content_result = json.loads(run([sys.executable, "_audit_indexable_content.py", "--json"]))
    if content_result["status"] != "PASS":
        raise AssertionError(content_result)

    # The future pilot-indexing gate must currently stay closed because only a
    # minority of the 247 pilot questions carry complete official provenance.
    pilot_result = json.loads(run([sys.executable, "_validate_pilot_banks.py", "--json"], expected=1))
    if pilot_result["status"] != "FAIL":
        raise AssertionError("pilot promotion gate unexpectedly opened")
    for state in ("ca", "tx", "fl", "ny"):
        text = open(os.path.join(ROOT, "dmv", state, "index.html"), encoding="utf-8").read()
        if "noindex,follow" not in text or "ads-policy.js" in text:
            raise AssertionError(f"pilot safety gate failed for {state}")

    inline_scripts = validate_inline_scripts()

    outputs = quiz_outputs()
    before = {path: hash_file(path) for path in outputs}
    write_state_intermediate()
    for generator in GENERATORS:
        run([sys.executable, generator])
    first = {path: hash_file(path) for path in outputs}
    for generator in GENERATORS:
        run([sys.executable, generator])
    second = {path: hash_file(path) for path in outputs}
    if first != second:
        raise AssertionError("generator outputs are not byte-idempotent")
    # A build may legitimately update stale generated output; report it rather
    # than failing. The second build must always be stable.
    changed_by_build = sum(before[path] != first[path] for path in outputs)

    run(["git", "diff", "--check"])

    result = {
        "status": "PASS",
        "fullSuiteGreen": True,
        "buildPassed": True,
        "pythonFilesCompiled": len(root_python),
        "javascriptFilesChecked": len(glob.glob(os.path.join(ROOT, "*.js"))),
        "inlineScriptOrJsonLdBlocksChecked": inline_scripts,
        "questionBankQuestions": question_result["totalQuestions"],
        "questionHardErrors": len(question_result["hardErrors"]),
        "manualDuplicateSignalsRemaining": question_result["manualDuplicateSignalsRemaining"],
        "originalCrossBankGroupsAdjudicated": 47,
        "currentCrossBankInformationalGroups": question_result["crossBankDuplicateGroups"],
        "siteHtmlFiles": site_result["htmlFiles"],
        "verifiedIndexableContentPages": content_result["verifiedIndexableContentPages"],
        "quizPages": site_result["quizPagesChecked"],
        "pilotPromotionGate": "CLOSED_AS_EXPECTED",
        "generatedOutputs": len(outputs),
        "changedByFirstBuild": changed_by_build,
        "secondBuildIdempotent": len(outputs),
        "runtimeChecked": bool(args.base_url),
        "diffCheck": "PASS",
    }
    print(json.dumps(result, indent=None if args.json else 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
