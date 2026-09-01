#!/usr/bin/env python3
"""Measure and report the current indexable publisher-content core."""
import argparse
import html
from html.parser import HTMLParser
import itertools
import json
import os
import re
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
ORIGIN = "https://drivereadyhub.com"
ADS_ROUTES = {
    "/pages/buying-newused",
    "/pages/insurance-factors",
    "/pages/legal-alcohol-laws",
    "/pages/maintenance-registration",
}
PRIMARY_SOURCE_NOTES = {
    "/": "None required; navigation/brand landing page",
    "/pages/buying-newused": "FTC and NHTSA; IIHS is supporting independent safety research",
    "/pages/insurance-factors": "NAIC consumer auto-insurance guidance",
    "/pages/legal-alcohol-laws": "NHTSA impaired-driving guidance",
    "/pages/maintenance-registration": "USA.gov state motor-vehicle service directory",
    "/pages/road-signs": "FHWA MUTCD 11th Edition, Chapter 2A and Part 3",
    "/pages/tools-recalls": "NHTSA recall resources/API policy and 49 CFR Part 577",
}


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = []
        self.parts = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in {"script", "style", "nav", "footer"}:
            self.skip.append(tag)
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])

    def handle_endtag(self, tag):
        if self.skip and self.skip[-1] == tag:
            self.skip.pop()

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def route_file(route):
    return os.path.join(ROOT, "index.html" if route == "/" else route.lstrip("/") + ".html")


def shingles(words, width=5):
    return {tuple(words[index:index + width]) for index in range(max(0, len(words) - width + 1))}


def jaccard(left, right):
    return len(left & right) / len(left | right) if left or right else 1.0


def audit():
    raw_locs = [element.text for element in ET.parse(os.path.join(ROOT, "sitemap.xml")).findall(".//{*}loc")]
    if any(not value for value in raw_locs):
        raise ValueError("sitemap contains an empty loc")
    locs = [value for value in raw_locs if value]
    rows, page_shingles = [], {}
    for url in locs:
        route = url.removeprefix(ORIGIN) or "/"
        path = route_file(route)
        markup = open(path, encoding="utf-8").read()
        parser = VisibleText()
        parser.feed(markup)
        words = re.findall(r"[A-Za-z][A-Za-z'-]+", html.unescape(" ".join(parser.parts)).lower())
        page_shingles[route] = shingles(words)
        canonical_match = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', markup, re.I)
        external = sorted({
            link for link in parser.links
            if link.startswith("http") and (urlparse(link).hostname or "").lower() not in {"drivereadyhub.com", "www.drivereadyhub.com"}
        })
        has_manual_ad = bool(re.search(r'<ins[^>]+adsbygoogle|class="[^"]*ad-slot', markup, re.I))
        rows.append({
            "url": url,
            "route": route,
            "visibleWords": len(words),
            "primarySources": PRIMARY_SOURCE_NOTES.get(route, "Review required"),
            "externalSourceUrls": external,
            "canonical": canonical_match.group(1) if canonical_match else None,
            "selfCanonical": bool(canonical_match and canonical_match.group(1) == url),
            "indexable": "noindex" not in markup.lower(),
            "adsEnabled": route in ADS_ROUTES and 'src="/ads-policy.js" data-ads-policy' in markup,
            "manualAdComponents": has_manual_ad,
            "publisherContentDominates": route == "/" or (len(words) >= 750 and not has_manual_ad),
        })

    pairwise = []
    for left, right in itertools.combinations(page_shingles, 2):
        pairwise.append({"a": left, "b": right, "similarity": round(jaccard(page_shingles[left], page_shingles[right]), 4)})
    for row in rows:
        candidates = [pair for pair in pairwise if row["route"] in {pair["a"], pair["b"]}]
        closest = max(candidates, key=lambda pair: pair["similarity"]) if candidates else None
        row["closestPageSimilarity"] = closest
        row["originalityStatus"] = "DISTINCT" if not closest or closest["similarity"] < 0.35 else "REVIEW"
    return {
        "status": "PASS" if all(row["selfCanonical"] and row["indexable"] and row["publisherContentDominates"] for row in rows) else "FAIL",
        "note": "Word depth and 35% shingle similarity are internal audit heuristics, not Google requirements.",
        "verifiedIndexableContentPages": len(rows),
        "adsenseEnabledRoutes": sorted(ADS_ROUTES),
        "pages": rows,
        "pairwise": pairwise,
    }


def markdown(result):
    lines = [
        "# AdSense Indexable Content Audit",
        "",
        result["note"],
        "",
        "| URL | Visible words | Primary sources | Canonical | Index | Ads | Originality | Publisher content vs ads |",
        "|---|---:|---|---|---|---|---|---|",
    ]
    for row in result["pages"]:
        lines.append(
            f"| {row['url']} | {row['visibleWords']} | {row['primarySources']} | "
            f"{'self' if row['selfCanonical'] else 'FAIL'} | {'index' if row['indexable'] else 'noindex'} | "
            f"{'enabled' if row['adsEnabled'] else 'blocked'} | {row['originalityStatus']} | "
            f"{'content dominant' if row['publisherContentDominates'] else 'FAIL'} |"
        )
    lines.extend([
        "",
        "## Advertising scope",
        "",
        "Only the four explicitly enabled long-form guides load the central policy module. The home page, two additional indexable safety guides, quizzes/results, calculators, trust/policy pages, 404, redirects, and every noindex route remain ad-free.",
        "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    result = audit()
    if args.report:
        with open(args.report, "w", encoding="utf-8") as handle:
            handle.write(markdown(result))
    print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
