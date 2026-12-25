"""Make each comparison at the same quarter and within the same portfolio."""

import csv

from prepare import CATEGORIES, FIELDS, GROUPS, PERIODS, ROOT

GROUP = list(GROUPS.values())
LOANS = list(CATEGORIES.values())
HORIZONS = (1, 2, 3, 4)
DATES = [f"{2015 + i // 4}-{1 + 3 * (i % 4):02}-01" for i in range(len(PERIODS))]


def series(path=ROOT / "data" / "rates.csv"):
    result = {(g, p): [None] * len(DATES) for g in GROUP for p in LOANS}
    with path.open(encoding="utf8") as f:
        reader = csv.reader(f)
        if next(reader) != FIELDS:
            raise ValueError("Unexpected columns")
        for d, g, p, x, y in reader:
            i = DATES.index(d)
            values = result[g, p]
            if values[i] is not None:
                raise ValueError("Duplicate quarter")
            if not 0 <= int(x) <= 10000 or abs(int(y)) > 10000:
                raise ValueError("Invalid basis points")
            values[i] = (int(x), int(y))
    if any(None in observations for observations in result.values()):
        raise ValueError("Incomplete series")
    return result


def difference(values, i, k):
    if 4 <= i < len(values):
        return values[i][k] - values[i - 4][k]
    return None


def pairs(values, h):
    for i in range(4, len(values) - h):
        x = difference(values, i, 0)
        y = difference(values, i + h, 1)
        yield (
            DATES[i],
            DATES[i + h],
            x,
            y,
            "Opposite" if x * y < 0 else "Same" if x * y > 0 else "Flat",
        )


def save(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


def build():
    data = series()
    points = [
        [
            "Quarter",
            "Bank group",
            "Portfolio",
            "Delinquency",
            "Charge offs",
            "Delinquency change",
            "Loss change",
            *[f"Lead {h}" for h in HORIZONS],
        ]
    ]
    timing = [
        [
            "Portfolio",
            "Bank group",
            "Quarters ahead",
            "Pairs",
            "Same",
            "Opposite",
            "Flat",
            "After rise",
            "Loss also rose",
        ]
    ]
    for (g, p), values in data.items():
        for i, (x, y) in enumerate(values):
            points.append(
                [
                    DATES[i],
                    g,
                    p,
                    f"{x / 10000:.4f}",
                    f"{y / 10000:.4f}",
                    difference(values, i, 0),
                    difference(values, i, 1),
                    *[
                        difference(values, i + h, 1) if i >= 4 else None
                        for h in HORIZONS
                    ],
                ]
            )
        for h in HORIZONS:
            pairs_h = list(pairs(values, h))
            flags = [r[-1] for r in pairs_h]
            increases = [r[3] for r in pairs_h if r[2] > 0]
            timing.append(
                [
                    p,
                    g,
                    h,
                    len(flags),
                    *[flags.count(s) for s in ("Same", "Opposite", "Flat")],
                    len(increases),
                    sum(y > 0 for y in increases),
                ]
            )
    save(ROOT / "data" / "trends.csv", points)
    save(ROOT / "data" / "timing.csv", timing)
    return data


if __name__ == "__main__":
    build()
