"""Attendance at NSW public schools, 2011 to 2024: join, check, count.

Usage: python analyse.py <attendance file.csv> <school details file.csv> <summary file to write.csv>
Both files come from the NSW Department of Education. Each school counts once.
"""
import sys

import pandas as pd

RULES = {  # years that were counted in the same way, so they can be compared with each other
    "2011-2014": range(2011, 2015),
    "2015-2017": range(2015, 2018),
    "2018-2019": range(2018, 2020),
    "2021-2024": range(2021, 2025),
}


def main(attendance_file, details_file, summary_file):
    # Read everything as text first, so that a code or a note is never changed by accident.
    att = pd.read_csv(attendance_file, dtype=str, encoding="utf-8-sig")
    det = pd.read_csv(details_file, dtype=str, encoding="utf-8-sig", encoding_errors="replace")
    for d in (att, det):
        d["School_code"] = d["School_code"].str.strip()
    years = [c for c in att.columns if c.isdigit()]

    # 1. Are the codes safe to join on?
    for name, d in (("attendance", att), ("details", det)):
        print(f"{name}: {len(d)} rows, {d.School_code.isna().sum()} without a code, "
              f"{d.School_code.dropna().duplicated().sum()} duplicate codes")
    joined = att.dropna(subset=["School_code"]).merge(det, on="School_code", how="left", indicator=True, suffixes=("", "_d"))
    print("matched:", (joined._merge == "both").sum(), " only in the attendance file:", (joined._merge == "left_only").sum())

    # 2. What is not a number? These stay out of the counts. They are never treated as zero.
    long = joined.melt(id_vars="School_code", value_vars=years, var_name="year", value_name="raw")
    long["rate"] = pd.to_numeric(long.raw, errors="coerce")
    notes = long[long.rate.isna()].raw.str.strip().str.lower().fillna("blank").value_counts()
    print("not a number:", notes.to_dict())
    print("outside 0 to 100:", int(((long.rate < 0) | (long.rate > 100)).sum()), " lowest:", long.rate.min(), " highest:", long.rate.max())

    # 3. Each year: the middle school, the spread, and the schools below 90 and 85.
    ok = long.dropna(subset=["rate"]).copy()
    ok["year"] = ok.year.astype(int)
    g = ok.groupby("year").rate
    s = pd.DataFrame({
        "schools": g.count(), "p10": g.quantile(0.1), "median": g.median(), "p90": g.quantile(0.9),
        "below_90_pct": g.apply(lambda x: 100 * (x < 90).mean()), "below_85_pct": g.apply(lambda x: 100 * (x < 85).mean()),
    }).round(1)
    s["counted_the_same_way"] = [next(k for k, v in RULES.items() if y in v) for y in s.index]
    s.to_csv(summary_file)
    print(s.to_string())


if __name__ == "__main__":
    main(*sys.argv[1:4])
