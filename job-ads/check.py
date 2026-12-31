"""Checks a database of job ads: what is missing, and which ads are repeats.

Usage: python check.py <database file>
The database is opened read-only. Nothing in it is changed or deleted.
"""
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict

SPACES = re.compile(r"\s+")


def clean(text):
    """Same words, same key: lower case, single spaces."""
    return SPACES.sub(" ", (text or "").lower()).strip()


def load(path):
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    return db.execute(
        """SELECT j.id, s.name, j.company_id, j.title, j.location_raw, j.url, j.posting_date, v.description_html
           FROM jobs j JOIN sources s ON s.id = j.source_id
           JOIN job_versions v ON v.job_id = j.id AND v.version_no = j.current_version"""
    ).fetchall()


def main(path):
    ads = load(path)
    out = {"ads": len(ads), "companies": len({a[2] for a in ads}), "by_source": dict(Counter(a[1] for a in ads))}

    # 1. What is missing?
    out["missing"] = {
        "title": sum(len(clean(a[3])) < 3 for a in ads),
        "place": sum(not clean(a[4]) for a in ads),
        "link": sum(not (a[5] or "").startswith("http") for a in ads),
        "date": sum(a[6] is None for a in ads),
    }
    out["missing_date_by_source"] = dict(Counter(a[1] for a in ads if a[6] is None))

    # 2. Strict rule: same company, same title, same place.
    strict = defaultdict(list)
    for a in ads:
        strict[(a[2], clean(a[3]), clean(a[4]))].append(a)
    out["repeats_strict"] = sum(len(g) - 1 for g in strict.values())
    out["repeats_strict_by_source"] = dict(Counter(a[1] for g in strict.values() for a in g[1:]))
    out["repeats_strict_same_text"] = sum(
        len(g) - len({clean(a[7]) for a in g}) for g in strict.values() if len(g) > 1
    )
    out["left_after_strict"] = len(strict)

    # 3. Loose rule: same title and same place, whichever company posted it.
    loose = defaultdict(list)
    for a in ads:
        loose[(clean(a[3]), clean(a[4]))].append(a)
    out["repeats_loose"] = sum(len(g) - 1 for g in loose.values())

    # 4. How long is the text? A source that cuts its ads short cannot be used to count skills.
    longest = defaultdict(int)
    for a in ads:
        longest[a[1]] = max(longest[a[1]], len(a[7] or ""))
    out["longest_text_by_source"] = dict(longest)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
