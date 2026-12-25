"""Write the editable Tableau workbook and a portable TWBX."""

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from analysis import LOANS, ROOT, build
from extract import EXTRACT, make

INK = "#142f49"
BLUE = "#1559a1"
ORANGE = "#a54c04"
BG = "#edf2f6"
WHITE = "#ffffff"


def child(parent, tag, **attrs):
    return ET.SubElement(
        parent, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()}
    )


def quote(s):
    return '"' + s + '"'


def parameter(parent, k, caption, choices, default):
    c = child(
        parent,
        "column",
        caption=caption,
        datatype="string",
        name=f"[{k}]",
        param_domain_type="list",
        role="measure",
        type="nominal",
        value=quote(default),
    )
    child(c, "calculation", **{"class": "tableau"}, formula=quote(default))
    members = child(c, "members")
    for v in choices:
        child(members, "member", value=quote(v))
    return c


def column(parent, name, kind, formula=None, fmt=None):
    num = kind in ("integer", "real")
    attrs = {
        "name": f"[{name}]",
        "datatype": kind,
        "role": "measure" if num else "dimension",
        "type": "quantitative" if num else "ordinal" if kind == "date" else "nominal",
    }
    if fmt:
        attrs["default-format"] = fmt
    col = child(parent, "column", **attrs)
    if formula:
        child(col, "calculation", **{"class": "tableau"}, formula=formula)
    return col


class Workbook:
    def __init__(self):
        self.root = ET.Element(
            "workbook",
            {
                "original-version": "18.1",
                "version": "18.1",
                "source-platform": "win",
                "xmlns:user": "http://www.tableausoftware.com/xml/user",
            },
        )
        self.root.set("source-build", "2025.1.0 (20251.25.0313.2002)")
        child(self.root, "preferences")
        sources = child(self.root, "datasources")
        params = child(
            sources,
            "datasource",
            name="Parameters",
            inline="true",
            hasconnection="false",
            version="18.1",
        )
        self.params = [
            parameter(
                params, "Portfolio choice", "Loan portfolio", LOANS, "Credit cards"
            ),
            parameter(params, "Horizon", "Quarters ahead", ["1", "2", "3", "4"], "1"),
        ]
        ds = child(
            sources,
            "datasource",
            caption="Federal Reserve quarterly rates",
            name="rates",
            inline="true",
            version="18.1",
        )
        con = child(ds, "connection", **{"class": "federated"})
        names = child(con, "named-connections")
        name = child(
            names, "named-connection", caption="trends.csv", name="textscan.rates"
        )
        child(
            name,
            "connection",
            **{
                "class": "textscan",
                "directory": "data",
                "filename": "trends.csv",
                "header": "yes",
                "separator": ",",
                "charset": "utf8",
            },
        )
        relation = child(
            con,
            "relation",
            connection="textscan.rates",
            name="trends.csv",
            table="[trends#csv]",
            type="table",
        )
        cols = child(
            relation,
            "columns",
            character_set="UTF-8",
            header="yes",
            locale="en_US",
            separator=",",
        )
        with (ROOT / "data/trends.csv").open() as f:
            fields = next(csv.reader(f))
        types = ["date", "string", "string", "real", "real"] + ["integer"] * 6
        for i, (k, t) in enumerate(zip(fields, types)):
            child(cols, "column", datatype=t, name=k, ordinal=i)
        self.fields = {}
        for k, t in zip(fields, types):
            self.fields[k] = column(ds, k, t, fmt="p0.00%" if t == "real" else None)
        selected = "[Portfolio] = [Parameters].[Portfolio choice]"
        forward = (
            "CASE [Parameters].[Horizon] "
            + " ".join(f'WHEN "{h}" THEN [Lead {h}]' for h in range(1, 5))
            + " END"
        )
        for k, formula, kind in [
            ("Current", "[Quarter] = #2026-07-01#", "boolean"),
            (
                "Loan type",
                'CASE [Portfolio] WHEN "Commercial and industrial" THEN "Business (C&I)" WHEN "Commercial real estate" THEN "Commercial RE" WHEN "Residential real estate" THEN "Residential RE" WHEN "Farmland real estate" THEN "Farmland RE" WHEN "Agricultural loans" THEN "Agriculture" WHEN "All loans and leases" THEN "All loans + leases" ELSE [Portfolio] END',
                "string",
            ),
            ("Chosen", selected, "boolean"),
            ("Later losses", forward, "integer"),
            (
                "Movement",
                'IF ISNULL([Later losses]) OR ISNULL([Delinquency change]) THEN "Unpaired" ELSEIF [Delinquency change]*[Later losses] < 0 THEN "Opposite" ELSEIF [Delinquency change]*[Later losses] = 0 THEN "Flat" ELSE "Same" END',
                "string",
            ),
            (
                "Complete",
                "NOT ISNULL([Later losses]) AND NOT ISNULL([Delinquency change])",
                "boolean",
            ),
            ("Pair count", "1", "integer"),
            (
                "Losses rose",
                "IF [Delinquency change] > 0 AND [Later losses] > 0 THEN 1 ELSE 0 END",
                "integer",
            ),
            (
                "Delinquencies rose",
                "IF [Delinquency change] > 0 THEN 1 ELSE 0 END",
                "integer",
            ),
        ]:
            self.fields[k] = column(ds, k, kind, formula)
        extract = child(ds, "extract", enabled="true", count="-1", units="records")
        hyper = child(
            extract,
            "connection",
            **{
                "class": "hyper",
                "dbname": EXTRACT.as_posix(),
                "schema": "Extract",
                "access_mode": "readonly",
                "server": "",
                "authentication": "auth-none",
            },
        )
        child(
            hyper, "relation", name="Extract", table="[Extract].[Extract]", type="table"
        )
        self.sheets = child(self.root, "worksheets")
        self.dashboards = child(self.root, "dashboards")
        self.windows = child(
            self.root,
            "windows",
            **{"saved-dpi-scale-factor": "1", "source-height": "850"},
        )
        self.sheet_names = []
        self.zid = 0

    def sheet(
        self,
        name,
        rows,
        cols,
        mark,
        filters,
        color="Bank group",
        details=(),
        label=None,
    ):
        self.sheet_names.append(name)
        ws = child(self.sheets, "worksheet", name=name)
        table = child(ws, "table")
        view = child(table, "view")
        sources = child(view, "datasources")
        child(
            sources,
            "datasource",
            caption="Federal Reserve quarterly rates",
            name="rates",
        )
        child(sources, "datasource", name="Parameters")
        dependencies = child(view, "datasource-dependencies", datasource="Parameters")
        for p in self.params:
            dependencies.append(p)
        dep = child(view, "datasource-dependencies", datasource="rates")
        for f in self.fields.values():
            dep.append(f)

        def local(k):
            if k == "Quarter":
                return "[none:Quarter:qk]"
            kind = self.fields[k].get("datatype")
            if kind in ("string", "boolean"):
                return "[none:" + k + ":nk]"
            if k in ("Pair count", "Losses rose", "Delinquencies rose"):
                return "[sum:" + k + ":qk]"
            return "[avg:" + k + ":qk]"

        def ref(k):
            return "[rates]." + local(k)

        for k in self.fields:
            derivation = local(k).split(":")[0][1:]
            child(
                dep,
                "column-instance",
                column=f"[{k}]",
                derivation=derivation.title(),
                name=local(k),
                pivot="key",
                type="quantitative" if local(k).endswith("qk]") else "nominal",
            )
        for k in filters:
            node = child(view, "filter", column=ref(k), **{"class": "categorical"})
            child(node, "groupfilter", function="member", level=local(k), member="true")
        child(view, "aggregation", value="true")
        child(table, "style")
        pane = child(
            child(table, "panes"),
            "pane",
            selection_relaxation_option="selection-relaxation-allow",
        )
        child(child(pane, "view"), "breakdown", value="auto")
        child(pane, "mark", **{"class": mark})
        enc = child(pane, "encodings")
        if color:
            child(enc, "color", column=ref(color))
        for k in details:
            child(enc, "lod", column=ref(k))
        if label:
            child(enc, "text", column=ref(label))
        pane_style = child(pane, "style")
        if label:
            r = child(pane_style, "style-rule", element="mark")
            child(r, "format", attr="mark-labels-show", value="true")
        for tag, items in [("rows", rows), ("cols", cols)]:
            expr = " / ".join(ref(k) for k in items)
            child(table, tag).text = "(" + expr + ")" if len(items) > 1 else expr

    def dashboard(self, title):
        self.dash = child(self.dashboards, "dashboard", name=title)
        child(self.dash, "style")
        child(
            self.dash,
            "size",
            maxheight=700,
            maxwidth=1120,
            minheight=700,
            minwidth=1120,
        )
        sources = child(self.dash, "datasources")
        child(sources, "datasource", name="Parameters")
        dep = child(self.dash, "datasource-dependencies", datasource="Parameters")
        for p in self.params:
            dep.append(p)
        self.zones = child(self.dash, "zones")
        win = child(self.windows, "window", **{"class": "dashboard", "name": title})
        self.views = child(win, "viewpoints")

    def zone(self, x, y, w, h, kind=None, bg=WHITE, **attrs):
        self.zid += 1
        if kind:
            attrs["type-v2"] = kind
        zone = child(
            self.zones,
            "zone",
            id=self.zid,
            x=round(x * 100000 / 1120),
            w=round(w * 100000 / 1120),
            y=round(y * 100000 / 700),
            h=round(h * 100000 / 700),
            **attrs,
        )
        return zone, bg

    def fill(self, z, bg, pad=6):
        style = child(z, "zone-style")
        child(style, "format", attr="background-color", value=bg)
        child(style, "format", attr="margin", value="0")
        child(style, "format", attr="padding", value=pad)

    def text(self, x, y, w, h, text, size=11, bg=WHITE, fg=INK, bold=True):
        z, b = self.zone(x, y, w, h, "text", bg)
        ft = child(z, "formatted-text")
        child(
            ft,
            "run",
            fontsize=size,
            fontcolor=fg,
            bold=str(bold).lower(),
            fontname="Tableau Book",
        ).text = text
        self.fill(z, b, 9)

    def chart(self, x, y, w, h, name):
        z, b = self.zone(x, y, w, h, name=name, show_title="false")
        self.fill(z, b)
        child(child(self.views, "viewpoint", name=name), "zoom", type="entire-view")

    def control(self, x, y, w, field):
        z, b = self.zone(
            x,
            y,
            w,
            65,
            "paramctrl",
            BG,
            param=f"[Parameters].[{field}]",
            mode="compact",
        )
        self.fill(z, b)

    def export(self):
        for w in self.windows:
            child(w, "active", id="-1")
            child(w, "device-preview")
        ET.indent(self.root, space="  ")
        body = ET.tostring(self.root, encoding="utf-8", xml_declaration=True)
        with TemporaryDirectory() as folder:
            db = Path(folder) / "credit.hyper"
            make(db)
            with ZipFile(ROOT / "Credit risk.twbx", "w") as z:
                for filename in [
                    "Credit risk.twb",
                    "data/trends.csv",
                    EXTRACT.as_posix(),
                ]:
                    source = db if filename == EXTRACT.as_posix() else ROOT / filename
                    payload = (
                        body if filename == "Credit risk.twb" else source.read_bytes()
                    )
                    z.writestr(
                        ZipInfo(filename, date_time=(2026, 12, 1, 0, 0, 0)),
                        payload,
                        compress_type=ZIP_DEFLATED,
                    )


def workbook():
    w = Workbook()
    w.sheet(
        "Snapshot",
        ["Loan type", "Bank group"],
        ["Charge offs"],
        "Bar",
        ["Current"],
        label="Charge offs",
    )
    w.sheet("Delinquency history", ["Delinquency"], ["Quarter"], "Line", ["Chosen"])
    w.sheet("Loss history", ["Charge offs"], ["Quarter"], "Line", ["Chosen"])
    w.sheet(
        "Direction",
        ["Later losses"],
        ["Bank group", "Delinquency change"],
        "Circle",
        ["Chosen", "Complete"],
        "Bank group",
        ["Quarter", "Movement"],
    )
    for k in ["Pair count", "Delinquencies rose", "Losses rose"]:
        w.sheet(
            k, ["Bank group"], [], "Text", ["Chosen", "Complete"], color=None, label=k
        )
    w.dashboard("01   Portfolio comparison")
    w.text(
        0,
        0,
        1120,
        58,
        "   CREDIT RISK     /     Where are loss rates highest?",
        19,
        INK,
        WHITE,
    )
    w.text(
        0,
        58,
        1120,
        42,
        "   2026 Q3     •     Card charge-offs were 402 bp higher at other banks, even as their overall rate was 25 bp lower.",
        12,
        BG,
    )
    w.text(0, 100, 250, 42, "   Blue   /   100 largest", 11, WHITE, BLUE)
    w.text(250, 100, 216, 42, "   Orange   /   Other", 11, WHITE, ORANGE)
    w.text(0, 142, 468, 40, "  Net charge-offs   /   2026 Q3, annualized", 12)
    w.chart(0, 182, 468, 469, "Snapshot")
    w.text(468, 100, 12, 551, " ", 8, BG)
    w.text(480, 100, 338, 65, "  Trends   /   2015–2026", 13)
    w.control(818, 100, 302, "Portfolio choice")
    w.text(480, 165, 640, 36, "  Delinquency rate   /   quarter end", 11)
    w.chart(480, 201, 640, 201, "Delinquency history")
    w.text(480, 402, 640, 36, "  Net charge-off rate   /   annualized", 11)
    w.chart(480, 438, 640, 213, "Loss history")
    w.text(
        0,
        651,
        1120,
        49,
        "   Federal Reserve Board   /   Seasonally adjusted rates    •    Choose a portfolio for both trends. Open tab 02 for timing.",
        10,
        INK,
        WHITE,
        False,
    )
    w.dashboard("02   Timing")
    w.text(
        0,
        0,
        1120,
        58,
        "   CREDIT RISK     /     Do losses follow higher delinquency?",
        19,
        INK,
        WHITE,
    )
    w.text(0, 58, 544, 65, "   Match year-over-year changes in basis points", 13, BG)
    w.control(544, 58, 322, "Portfolio choice")
    w.control(866, 58, 254, "Horizon")
    w.text(
        0,
        123,
        1120,
        41,
        "   Each dot is a quarter. Both rates rose in the upper right and fell in the lower left. Elsewhere, they diverged or one was flat.",
        10,
    )
    w.chart(0, 164, 1120, 327, "Direction")
    w.text(
        0,
        491,
        1120,
        40,
        "   Horizontal axis    /    change in delinquency      •      Vertical axis    /    later change in net charge-offs      •      Hover for quarter and direction.",
        10,
        BG,
        INK,
        False,
    )
    for i, (name, title) in enumerate(
        [
            ("Pair count", "Matched quarters"),
            ("Delinquencies rose", "Of those, delinquency rose"),
            ("Losses rose", "Of those, later losses rose"),
        ]
    ):
        w.text(375 * i, 531, 370, 36, "   " + title, 11)
        w.chart(375 * i, 567, 370, 84, name)
    w.text(
        0,
        651,
        1120,
        49,
        "   Federal Reserve Board     /     Overlapping annual changes are descriptive. Bank groups and loan composition can change over time.",
        10,
        INK,
        WHITE,
        False,
    )
    w.export()


if __name__ == "__main__":
    build()
    workbook()
