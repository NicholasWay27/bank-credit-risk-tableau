"""Independent checks for financial calculations, timing, filters and delivery."""

import csv
import datetime
import json
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tableauhyperapi import Connection, HyperProcess, Telemetry

from analysis import DATES, GROUP, LOANS, ROOT, series
from extract import EXTRACT, raw_rows


def rows(name):
    with (ROOT / "data" / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


class CreditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = series()
        cls.records = rows("rates.csv")

    def test_keys(self):
        keys = {(r["Bank group"], r["Portfolio"], r["Quarter"]) for r in self.records}
        self.assertEqual(len(keys), 846)
        self.assertEqual(len(keys), len(self.records))
        self.assertEqual(len(self.data), 18)
        self.assertEqual(len({r["Quarter"] for r in self.records}), 47)
        self.assertEqual(DATES[-1], "2026-07-01")
        self.assertTrue(any(int(r["Charge offs bp"]) < 0 for r in self.records))

    def test_headlines(self):
        for p, rates, change in [
            ("All loans and leases", [59, 34], [-11, 1]),
            ("Credit cards", [354, 756], [-52, -126]),
            ("Commercial and industrial", [54, 61], [-4, 9]),
        ]:
            observed = [self.data[g, p] for g in GROUP]
            self.assertEqual([a[-1][1] for a in observed], rates)
            self.assertEqual([a[-1][1] - a[-5][1] for a in observed], change)
        self.assertEqual(
            [self.data[g, "Credit cards"][-1][0] for g in GROUP], [271, 673]
        )

    def test_date_joins(self):
        # Cross-check indexing using calendar keys, without an offset into the input rows.
        observed = {}
        for row in self.records:
            d = datetime.date.fromisoformat(row["Quarter"])
            q = d.year * 4 + (d.month - 1) // 3
            observed[row["Bank group"], row["Portfolio"], q] = (
                int(row["Delinquency bp"]),
                int(row["Charge offs bp"]),
            )
        trends = rows("trends.csv")
        self.assertEqual(len(trends), 846)
        for row in trends:
            d = datetime.date.fromisoformat(row["Quarter"])
            q = d.year * 4 + (d.month - 1) // 3
            g = row["Bank group"]
            p = row["Portfolio"]

            def at(i, g=g, p=p):
                return observed.get((g, p, i))

            def delta(i, k):
                return str(at(i)[k] - at(i - 4)[k]) if at(i) and at(i - 4) else ""

            self.assertAlmostEqual(float(row["Delinquency"]) * 10000, at(q)[0])
            self.assertAlmostEqual(float(row["Charge offs"]) * 10000, at(q)[1])
            self.assertEqual(row["Delinquency change"], delta(q, 0))
            self.assertEqual(row["Loss change"], delta(q, 1))
            for h in range(1, 5):
                self.assertEqual(
                    row["Lead " + str(h)], delta(q + h, 1) if at(q - 4) else ""
                )

    def test_timing(self):
        timing = rows("timing.csv")
        self.assertEqual(len(timing), 72)
        for r in timing:
            h = int(r["Quarters ahead"])
            group = r["Bank group"]
            p = r["Portfolio"]
            vals = self.data[group, p]
            pairs = [
                (b[0] - a[0], d[1] - c[1])
                for a, b, c, d in zip(vals, vals[4:], vals[h:], vals[4 + h :])
            ]
            expected = [
                43 - h,
                sum(x * y > 0 for x, y in pairs),
                sum(x * y < 0 for x, y in pairs),
                sum(x * y == 0 for x, y in pairs),
                sum(x > 0 for x, y in pairs),
                sum(x > 0 and y > 0 for x, y in pairs),
            ]
            self.assertEqual(
                [
                    int(r[k])
                    for k in (
                        "Pairs",
                        "Same",
                        "Opposite",
                        "Flat",
                        "After rise",
                        "Loss also rose",
                    )
                ],
                expected,
            )
            if p == "Credit cards" and h in (1, 4):
                # Unconditional and conditional counts used in the README.
                reference = {
                    (GROUP[0], 1): [26, 25, 24],
                    (GROUP[1], 1): [21, 23, 19],
                    (GROUP[0], 4): [23, 25, 18],
                    (GROUP[1], 4): [19, 23, 12],
                }
                self.assertEqual(
                    [sum(y > 0 for x, y in pairs), *expected[-2:]], reference[group, h]
                )

    def test_html_and_figure(self):
        html = (ROOT / "dashboard.html").read_text(encoding="utf8")
        rates = json.loads(html.split("const data=")[1].split(";")[0])
        self.assertEqual(set(rates), set(LOANS))
        for p in rates:
            for i, g in enumerate(GROUP):
                self.assertEqual(rates[p][i], list(map(list, self.data[g, p])))
        ET.parse(ROOT / "comparison.svg")
        self.assertNotIn("__RATES__", html)

    def test_tableau(self):
        with ZipFile(ROOT / "Credit risk.twbx") as z:
            self.assertEqual(
                set(z.namelist()),
                {"Credit risk.twb", "data/trends.csv", EXTRACT.as_posix()},
            )
            self.assertIsNone(z.testzip())
            self.assertEqual(
                z.read("data/trends.csv"), (ROOT / "data/trends.csv").read_bytes()
            )
            twb = z.read("Credit risk.twb").decode()
            self.assertNotRegex(
                twb,
                r"(?i)[a-z]:[/\\]users|password=|username=|https?://(?!www.tableausoftware.com)",
            )
            root = ET.fromstring(twb)
            self.assertEqual(len(root.findall("dashboards/dashboard")), 2)
            names = {ws.get("name") for ws in root.findall("worksheets/worksheet")}
            self.assertEqual(len(names), 7)
            self.assertEqual(
                names,
                {
                    n.get("name")
                    for n in root.findall("dashboards/dashboard/zones/zone")
                    if n.get("name")
                },
            )
            self.assertEqual(
                root.find(".//extract/connection").get("dbname"), EXTRACT.as_posix()
            )
            for node, choices in zip(
                root.findall("datasources/datasource[@name='Parameters']/column"),
                [LOANS, ["1", "2", "3", "4"]],
                strict=True,
            ):
                self.assertEqual(
                    [
                        json.loads(x.get("value"))
                        for x in node.findall("members/member")
                    ],
                    choices,
                )
            with tempfile.TemporaryDirectory() as td:
                db = Path(td) / "check.hyper"
                db.write_bytes(z.read(EXTRACT.as_posix()))
                with (
                    HyperProcess(
                        Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,
                        parameters={"log_config": ""},
                    ) as hp,
                    Connection(hp.endpoint, str(db)) as con,
                ):
                    result = con.execute_list_query('SELECT * FROM "Extract"."Extract"')
                    self.assertEqual(
                        sorted((str(d), *v) for d, *v in result),
                        sorted((str(d), *v) for d, *v in raw_rows()[1]),
                    )


if __name__ == "__main__":
    unittest.main()
