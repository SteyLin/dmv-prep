#!/usr/bin/env python3
"""Focused local acceptance checks for AdSense safety, SEO, and quiz delivery."""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "https://drivereadyhub.com"
ADS_ALLOWLIST = {
    "/pages/buying-newused",
    "/pages/insurance-factors",
    "/pages/legal-alcohol-laws",
    "/pages/maintenance-registration",
}
SITEMAP_AD_FREE_GUIDES = {
    "/pages/road-signs",
    "/pages/tools-recalls",
}
SITEMAP_ALLOWLIST = {"/", *ADS_ALLOWLIST, *SITEMAP_AD_FREE_GUIDES}
PILOT_LINKS = {"/dmv/ca/", "/dmv/tx/", "/dmv/fl/", "/dmv/ny/"}
COUNTRY_QUIZZES = {"uk", "ca", "au", "ie", "de"}
ADS_HOST_PATTERN = re.compile(r"pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js|doubleclick\.net", re.I)
INTERNAL_GUIDE_WORD_FLOOR = 750  # Internal thin-page guard, not a Google rule.


def html_files():
    return glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)


def content(path):
    return open(path, encoding="utf-8").read()


def canonical(text):
    match = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', text, re.I)
    return match.group(1) if match else None


def visible_word_count(text):
    text = re.sub(r"<(script|style|nav|footer)\b[^>]*>.*?</\1>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return len(re.findall(r"[A-Za-z][A-Za-z'-]+", text))


def route_file(route):
    if route == "/":
        return os.path.join(ROOT, "index.html")
    return os.path.join(ROOT, route.lstrip("/") + ".html")


def validate_local():
    errors = []
    all_html = html_files()
    loader_pages = set()

    for path in all_html:
        text = content(path)
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        if ADS_HOST_PATTERN.search(text):
            errors.append(f"{rel}: direct Google ad-network script/reference is forbidden")
        has_loader = 'src="/ads-policy.js" data-ads-policy' in text
        has_meta = 'name="google-adsense-account"' in text
        noindex = bool(re.search(r'<meta\s+name="robots"\s+content="[^"]*noindex', text, re.I))
        if has_loader:
            loader_pages.add(rel)
        if noindex and (has_loader or has_meta or re.search(r"<ins[^>]+adsbygoogle|\(adsbygoogle", text, re.I)):
            errors.append(f"{rel}: noindex page contains an ad loader/component")

    expected_loader_pages = {route.lstrip("/") + ".html" for route in ADS_ALLOWLIST}
    if loader_pages != expected_loader_pages:
        errors.append(f"central ad loader pages mismatch: {sorted(loader_pages)}")

    policy = content(os.path.join(ROOT, "ads-policy.js"))
    for route in ADS_ALLOWLIST:
        if repr(route) not in policy and f"'{route}'" not in policy:
            errors.append(f"ads-policy.js missing allowlisted route {route}")
    if "hasNoindex" not in policy or "DriveReadyAds" not in policy:
        errors.append("ads-policy.js lacks noindex guard or public policy API")

    for route in SITEMAP_AD_FREE_GUIDES:
        text = content(route_file(route))
        if "ads-policy.js" in text or "adsbygoogle" in text or 'name="google-adsense-account"' in text:
            errors.append(f"{route}: indexable guide must remain ad-free")

    for route in ADS_ALLOWLIST:
        path = route_file(route)
        text = content(path)
        if re.search(r'<meta\s+name="robots"\s+content="[^"]*noindex', text, re.I):
            errors.append(f"{route}: allowlisted route is noindex")
        if canonical(text) != ORIGIN + route:
            errors.append(f"{route}: canonical mismatch")

    sitemap = ET.parse(os.path.join(ROOT, "sitemap.xml"))
    locs = [element.text for element in sitemap.findall(".//{*}loc")]
    if any(not loc for loc in locs):
        errors.append("sitemap contains an empty loc")
    routes = {(loc or "").removeprefix(ORIGIN) or "/" for loc in locs}
    if routes != SITEMAP_ALLOWLIST or len(locs) != len(SITEMAP_ALLOWLIST):
        errors.append(f"sitemap allowlist mismatch: {sorted(routes)}")
    for route in routes:
        path = route_file(route)
        if not os.path.exists(path):
            errors.append(f"sitemap route has no file: {route}")
            continue
        text = content(path)
        if "noindex" in text.lower():
            errors.append(f"sitemap route is noindex: {route}")
        expected = ORIGIN + ("/" if route == "/" else route)
        if canonical(text) != expected:
            errors.append(f"sitemap canonical mismatch: {route}")
        if route != "/":
            if visible_word_count(text) < INTERNAL_GUIDE_WORD_FLOOR:
                errors.append(f"{route}: below internal guide depth floor")
            external_links = re.findall(r'href="https?://(?!drivereadyhub\.com)[^"]+"', text, re.I)
            if not external_links:
                errors.append(f"{route}: indexable guide has no external primary/reference source")
        if route in ADS_ALLOWLIST and re.search(r'<ins[^>]+adsbygoogle|class="[^"]*ad-slot', text, re.I):
            errors.append(f"{route}: publisher content is interrupted by a manual ad component")

    robots = content(os.path.join(ROOT, "robots.txt"))
    if "User-agent: *" not in robots or "Allow: /" not in robots or f"Sitemap: {ORIGIN}/sitemap.xml" not in robots:
        errors.append("robots.txt contract mismatch")

    page404 = content(os.path.join(ROOT, "404.html"))
    if "noindex" not in page404.lower() or ADS_HOST_PATTERN.search(page404) or "ads-policy.js" in page404:
        errors.append("404.html must be noindex and ad-free")
    if re.search(r"meta[^>]+refresh|window\.location|location\.replace", page404, re.I):
        errors.append("404.html must not redirect")

    quiz_paths = glob.glob(os.path.join(ROOT, "dmv", "*", "index.html"))
    quiz_paths += [os.path.join(ROOT, country, "index.html") for country in COUNTRY_QUIZZES]
    if len(quiz_paths) != 40:
        errors.append(f"expected 40 dedicated quiz pages, found {len(quiz_paths)}")
    for path in quiz_paths:
        text = content(path)
        rel = os.path.relpath(path, ROOT)
        holder = re.search(r'<div id="qHolder">(.*?)</div>', text, re.S)
        options = re.search(r'<div id="opts">(.*?)</div>', text, re.S)
        if not holder or "q-text" not in holder.group(1) or not options or options.group(1).count('class="opt"') < 2:
            errors.append(f"{rel}: first question/options are not pre-rendered")
        if "ads-policy.js" in text or ADS_HOST_PATTERN.search(text) or re.search(r"<ins[^>]+adsbygoogle", text, re.I):
            errors.append(f"{rel}: quiz/review/result surface is not ad-free")

    home = content(os.path.join(ROOT, "index.html"))
    linked = set(re.findall(r'<a\s+[^>]*href="([^"]+)"', home, re.I))
    if not PILOT_LINKS.issubset(linked):
        errors.append("home page lacks crawlable pilot-state links")
    if not SITEMAP_AD_FREE_GUIDES.issubset(linked):
        errors.append("home page lacks crawlable featured-guide links")
    if "ads-policy.js" in home or ADS_HOST_PATTERN.search(home):
        errors.append("home page must remain ad-free during review")

    privacy = content(os.path.join(ROOT, "pages", "privacy-policy.html"))
    if privacy.count("<h1>Privacy Policy</h1>") != 1 or "cookie banner presented on your first visit" in privacy:
        errors.append("privacy policy remains duplicated or claims a nonexistent banner")

    question_test = subprocess.run(
        [sys.executable, os.path.join(ROOT, "_validate_question_bank.py"), "--json"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    if question_test.returncode != 0:
        errors.append("question-bank structural validator failed: " + question_test.stdout[:500])
    else:
        qresult = json.loads(question_test.stdout)
        if qresult["totalQuestions"] != 2193:
            errors.append(f"question total changed unexpectedly: {qresult['totalQuestions']}")

    # Explicit regression for the known California Basic Speed Law item.
    raw_questions = content(os.path.join(ROOT, "questions.js"))
    match = re.search(r"window\.QUESTIONS\s*=\s*(\{.*\})\s*;?\s*$", raw_questions, re.S)
    banks = json.loads(match.group(1)) if match else {}
    matching = [q for q in banks.get("ca", {}).get("questions", []) if "Basic Speed Law" in q.get("q", "")]
    if not matching:
        errors.append("California Basic Speed Law question missing")
    for question in matching:
        answer = question["options"][question["answer"]]
        if "safe" not in answer.lower() or "fastest" in answer.lower():
            errors.append(f"California Basic Speed Law has wrong keyed answer: {answer}")

    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "htmlFiles": len(all_html),
        "adAllowlist": sorted(ADS_ALLOWLIST),
        "sitemapRoutes": sorted(routes),
        "quizPagesChecked": len(quiz_paths),
    }


def runtime_checks(base_url):
    errors = []
    base = base_url.rstrip("/")
    try:
        urllib.request.urlopen(base + "/this-route-must-not-exist-adsense-audit", timeout=20)
        errors.append("unknown route returned success instead of 404")
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            errors.append(f"unknown route returned HTTP {exc.code}, expected 404")
        else:
            body = exc.read().decode("utf-8", "ignore")
            if "noindex" not in body.lower() or "ads-policy.js" in body or ADS_HOST_PATTERN.search(body):
                errors.append("runtime 404 body is not noindex/ad-free")
    for route in SITEMAP_ALLOWLIST:
        url = base + ("/" if route == "/" else route)
        try:
            response = urllib.request.urlopen(url, timeout=20)
            body = response.read().decode("utf-8", "ignore")
            if response.status != 200:
                errors.append(f"{route}: HTTP {response.status}")
            expected_canonical = ORIGIN + ("/" if route == "/" else route)
            if canonical(body) != expected_canonical or "noindex" in body.lower():
                errors.append(f"{route}: runtime canonical/indexability mismatch")
        except Exception as exc:
            errors.append(f"{route}: runtime request failed: {exc}")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", help="optional local Cloudflare Pages runtime URL")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = validate_local()
    if args.base_url:
        result["runtimeErrors"] = runtime_checks(args.base_url)
        result["errors"].extend(result["runtimeErrors"])
        result["status"] = "PASS" if not result["errors"] else "FAIL"
    print(json.dumps(result, indent=None if args.json else 2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
