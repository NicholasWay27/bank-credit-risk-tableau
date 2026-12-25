"""Generate the offline dashboard and a small README figure from the pinned data."""

import json

from analysis import GROUP, LOANS, ROOT, series


def make_svg(data):
    def text(x, y, label, size=17, color="#142f49", weight=500, anchor="start"):
        return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{label}</text>'

    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="414" viewBox="0 0 1020 414" font-family="Segoe UI,Arial,sans-serif" role="img" aria-labelledby="title description">',
        '<title id="title">Net charge-off rates by bank group, 2026 Q3</title>',
        '<desc id="description">Other banks have a lower overall net charge-off rate but a much higher credit card rate than the largest banks.</desc>',
        '<rect width="1020" height="414" rx="14" fill="#f0f5f8"/>',
        text(36, 40, "BANK CREDIT   /   2026 Q3", 15, "#46617b", 700),
        text(976, 40, "NET CHARGE-OFFS  ·  ANNUALIZED", 15, "#46617b", 700, "end"),
        text(36, 87, "The comparison reverses for credit cards", 34, "#142f49", 700),
    ]
    for i, p in enumerate(LOANS[:2]):
        y = 137 + i * 126
        out.append(text(36, y, p, 20, "#142f49", 700))
        large, other = [data[g, p][-1][1] for g in GROUP]
        out.append(
            text(
                976,
                y,
                f"{other - large:+d} bp  ·  other minus largest",
                16,
                "#395770",
                600,
                "end",
            )
        )
        for j, (group, rate, c) in enumerate(
            zip(GROUP, [large, other], ["#1559a1", "#007d73"])
        ):
            ypos = y + 31 + 32 * j
            out.extend(
                [
                    text(36, ypos, group, 16, c, 650),
                    f'<rect x="185" y="{ypos - 15}" width="692" height="17" rx="3" fill="#dae6ed"/>',
                    f'<rect x="185" y="{ypos - 15}" width="{692 * rate / 800:.3f}" height="17" rx="3" fill="{c}"/>',
                    text(976, ypos, f"{rate / 100:.2f}%", 19, c, 700, "end"),
                ]
            )
    out.append(
        text(
            36,
            389,
            "Federal Reserve Board   /   Seasonally adjusted   •   Common scale of 0–8%   •   100 bp = 1 percentage point",
            15,
            "#425c71",
        )
    )
    out.append("</svg>")
    return "\n".join(out)


def preview():
    data = series()
    packed = {p: [data[g, p] for g in GROUP] for p in LOANS}
    template = (ROOT / "dashboard.in.html").read_text(encoding="utf8")
    (ROOT / "dashboard.html").write_text(
        template.replace("__RATES__", json.dumps(packed, separators=(",", ":"))),
        encoding="utf8",
        newline="\n",
    )
    (ROOT / "comparison.svg").write_text(make_svg(data), encoding="utf8", newline="\n")


if __name__ == "__main__":
    preview()
