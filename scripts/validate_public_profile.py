#!/usr/bin/env python3
"""Validate the public profile README and static portfolio before/after deployment.

Uses only the Python standard library. Exits non-zero on any failed check.
"""
from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
PORTFOLIO = ROOT / "docs" / "index.html"
NOJEKYLL = ROOT / "docs" / ".nojekyll"

FORBIDDEN_PATTERNS = {
    "prohibited university reference": "islam" + "ic" + r"\s+" + "az" + "ad",
    "prohibited postgraduate degree abbreviation": r"\bm" + "sc" + r"\b",
    "prohibited undergraduate degree abbreviation": r"\bb" + "sc" + r"\b",
    "prohibited degree field": "appl" + "ied" + r"\s+" + "mathe" + "matics",
    "forbidden repository reference": "tabe" + "_" + "football",
    "placeholder email": "your-" + "email|your-" + "profile|example" + r"\.com",
    "placeholder text": "lorem" + " ipsum|" + r"\bTO" + r"DO\b",
}

README_REQUIRED = [
    "Reza Ahmadi",
    "Shahid Beheshti University Alumnus · Computer Science · AI · Machine Learning · Data Science",
    "## Professional Introduction",
    "## Education",
    "## Computer Science & AI Interests",
    "## Technology Stack",
    "## Featured Projects",
    "## Tabe Football — Flagship Project",
    "## Portfolio",
    "## Contact",
    "Pantomime",
    "Neurabot",
    "NeuraQueen",
    "Auto-DS",
    "Exchange_Rate_Api",
    "Social Innovation and the Energy Transition",
    "https://tabefotbal.ir/",
    "https://rezasbu.github.io/RezaSbu/",
    "https://github.com/RezaSbu",
    "https://t.me/RezaSbu",
]

PORTFOLIO_REQUIRED = [
    "Shahid Beheshti University",
    "Computer Science",
    "Tabe Football",
    "Pantomime",
    "Neurabot",
    "NeuraQueen",
    "Auto-DS",
    "Exchange_Rate_Api",
    "Social Innovation",
    "https://tabefotbal.ir/",
    "https://rezasbu.github.io/RezaSbu/",
]

REQUIRED_IDS = {"main", "flagship", "projects", "focus", "education", "contact"}

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}


class PortfolioHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.ids: list[str] = []
        self.hrefs: list[str] = []
        self.tags: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        attr_map = dict(attrs)
        if attr_map.get("id"):
            self.ids.append(attr_map["id"] or "")
        if tag == "a" and attr_map.get("href"):
            self.hrefs.append(attr_map["href"] or "")
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        attr_map = dict(attrs)
        if attr_map.get("id"):
            self.ids.append(attr_map["id"] or "")
        if tag == "a" and attr_map.get("href"):
            self.hrefs.append(attr_map["href"] or "")

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        if not self.stack:
            self.errors.append(f"Unexpected closing tag: </{tag}>")
            return
        if self.stack[-1] == tag:
            self.stack.pop()
            return
        self.errors.append(f"Mismatched closing tag </{tag}>; open stack tail={self.stack[-5:]}")
        if tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.stack.pop()
            if self.stack:
                self.stack.pop()


def check_forbidden(name: str, text: str) -> list[str]:
    errors = []
    for label, pattern in FORBIDDEN_PATTERNS.items():
        m = re.search(pattern, text, re.I | re.S)
        if m:
            errors.append(f"{name}: forbidden/placeholder pattern found ({label}): {m.group(0)!r}")
    return errors


def check_required(name: str, text: str, required: list[str]) -> list[str]:
    return [f"{name}: required text missing: {item!r}" for item in required if item not in text]


def main() -> int:
    errors: list[str] = []

    for path in (README, PORTFOLIO, NOJEKYLL):
        if not path.is_file():
            errors.append(f"Missing required file: {path.relative_to(ROOT)}")
    if errors:
        print("\n".join(errors))
        return 1

    readme = README.read_text(encoding="utf-8")
    html = PORTFOLIO.read_text(encoding="utf-8")

    errors += check_forbidden("README.md", readme)
    errors += check_forbidden("docs/index.html", html)
    errors += check_required("README.md", readme, README_REQUIRED)
    errors += check_required("docs/index.html", html, PORTFOLIO_REQUIRED)

    # README link sanity: only http(s) URLs and no broken-looking placeholders.
    urls = re.findall(r"https?://[^\s)\"<>]+", readme)
    if not urls:
        errors.append("README.md: no links found")
    for url in urls:
        if " " in url or url.endswith(("(", ")", "[", "]", ",")):
            errors.append(f"README.md: malformed URL: {url!r}")

    parser = PortfolioHTMLParser()
    parser.feed(html)
    parser.close()
    errors += [f"docs/index.html: {e}" for e in parser.errors]
    if parser.stack:
        errors.append(f"docs/index.html: unclosed tags: {parser.stack}")

    if len(parser.ids) != len(set(parser.ids)):
        dupes = sorted({i for i in parser.ids if parser.ids.count(i) > 1})
        errors.append(f"docs/index.html: duplicate ids: {dupes}")

    missing_ids = sorted(REQUIRED_IDS - set(parser.ids))
    if missing_ids:
        errors.append(f"docs/index.html: missing required ids: {missing_ids}")

    for href in parser.hrefs:
        if href.startswith("#"):
            target = href[1:]
            if target not in parser.ids:
                errors.append(f"docs/index.html: internal link target missing: {href}")
        elif not href.startswith(("https://", "http://")):
            errors.append(f"docs/index.html: unexpected link scheme: {href}")
    for tag in ("html", "head", "body", "header", "main", "footer"):
        if tag not in parser.tags:
            errors.append(f"docs/index.html: missing <{tag}> tag")

    if errors:
        print("VALIDATION FAILED")
        print("\n".join(f"- {e}" for e in errors))
        return 1

    print("VALIDATION PASSED")
    print(f"README.md: {len(readme.encode('utf-8'))} bytes; {len(urls)} links")
    print(f"docs/index.html: {len(html.encode('utf-8'))} bytes; {len(parser.hrefs)} links; {len(parser.ids)} ids")
    print("Forbidden academic/placeholder terms: 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
