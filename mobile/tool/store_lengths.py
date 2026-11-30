"""Checks the store texts of store/listing.md against the stores' limits: `python3 tool/store_lengths.py` in `mobile/`.

Each text sits between `<!-- name -->` and `<!-- /name -->`. App Store keywords are counted in bytes too (Polish
letters take two), the rest in characters as the consoles count them.
"""

import re
import sys
from pathlib import Path

LIMITS = {
    "name": 30,  # App Store and Google Play
    "subtitle": 30,  # App Store
    "promotional": 170,  # App Store
    "keywords": 100,  # App Store
    "description": 4000,  # both
    "release_notes": 500,  # Google Play allows 500, App Store 4000
    "review_notes": 4000,  # App Store
    "short_description": 80,  # Google Play
}

text = (Path(__file__).resolve().parent.parent / "store" / "listing.md").read_text(encoding="utf-8")
problems = []
for name, limit in LIMITS.items():
    found = re.search(rf"<!-- {name} -->\n(.*?)\n<!-- /{name} -->", text, re.S)
    if not found:
        problems.append(f"{name}: missing")
        continue
    value = found.group(1).strip()
    size = len(value.encode("utf-8")) if name == "keywords" else len(value)
    print(f"{name:18} {size:5} / {limit}")
    if size > limit:
        problems.append(f"{name}: {size} > {limit}")
    if name == "keywords" and (" ," in value or ", " in value):
        problems.append("keywords: no spaces around commas")
for problem in problems:
    print(problem, file=sys.stderr)
sys.exit(1 if problems else 0)
