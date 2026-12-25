"""Extract the four Board series from saved release tables, without network access."""

import csv
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GROUPS = {"top100": "100 largest", "other": "Other banks"}
METRICS = {"del": "Delinquency", "chg": "Charge-Off"}
CATEGORIES = {
    "TOTAL": "All loans and leases",
    "CONCC": "Credit cards",
    "CONOTH": "Other consumer",
    "CI": "Commercial and industrial",
    "RECI": "Commercial real estate",
    "RERES": "Residential real estate",
    "REFARM": "Farmland real estate",
    "AG": "Agricultural loans",
    "LEASE": "Leases",
}
PERIODS = [f"{i // 4}:{i % 4 + 1}" for i in range(2015 * 4, 2026 * 4 + 3)]
FIELDS = ["Quarter", "Bank group", "Portfolio", "Delinquency bp", "Charge offs bp"]


def parse(path, group, metric):
    html = path.read_text(encoding="latin1")
    label = "100 Largest Banks" if group == "top100" else "Other Banks"
    if (
        f">{label}, SA</h5>" not in html
        or f"<h3>{METRICS[metric]} Rates</h3>" not in html
    ):
        raise ValueError(f"Wrong bank group, adjustment or metric: {path.name}")
    out = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.IGNORECASE | re.DOTALL):
        heading = re.search(r'<th id="(date\d+)">(\d{4}:[1-4])</th>', row)
        if not heading or heading[2] not in PERIODS:
            continue
        for headers, content in re.findall(
            r'<td [^>]*headers="([^"]+)">([^<]*)</td>', row
        ):
            *_, key, ref = headers.split()
            if key not in CATEGORIES:
                continue
            index = (heading[2], key)
            if index in out or ref != heading[1]:
                raise ValueError("Duplicate or shifted observation")
            p = Decimal(content.replace("&nbsp;", "").strip())
            if (
                not (Decimal(-100) <= p <= Decimal(100))
                or (metric == "del" and p < 0)
                or p * 100 != int(p * 100)
            ):
                raise ValueError("Unexpected rate or precision")
            # Net recoveries can make a published charge-off rate negative.
            out[index] = int(p * 100)
    if set(out) != {(q, k) for q in PERIODS for k in CATEGORIES}:
        raise ValueError(f"Incomplete data: {len(out)} in {path.name}")
    return out


def extract(folder, destination):
    records = []
    for g, group in GROUPS.items():
        tables = [parse(folder / f"{m}{g}sa.htm", g, m) for m in METRICS]
        for i, q in enumerate(PERIODS):
            date = f"{2015 + i // 4}-{1 + 3 * (i % 4):02}-01"
            for k, label in CATEGORIES.items():
                records.append([date, group, label, *(t[q, k] for t in tables)])
    destination.parent.mkdir(exist_ok=True, parents=True)
    with destination.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS)
        w.writerows(records)
    print(
        len(records),
        "group-portfolio-quarters from four complete seasonally adjusted tables",
    )


if __name__ == "__main__":
    extract(Path(sys.argv[1]), ROOT / "data" / "rates.csv")
