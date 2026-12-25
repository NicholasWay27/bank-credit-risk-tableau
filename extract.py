"""Build a local Tableau Hyper extract with typed fields and no credentials."""

import csv
import datetime as dt
from pathlib import Path

from tableauhyperapi import (
    Connection,
    CreateMode,
    HyperProcess,
    Inserter,
    SqlType,
    TableDefinition,
    TableName,
    Telemetry,
)

from prepare import ROOT

EXTRACT = Path("Data/Extracts/credit.hyper")
NAME = TableName("Extract", "Extract")


def raw_rows():
    with (ROOT / "data/trends.csv").open(encoding="utf8") as f:
        header, *rows = csv.reader(f)
    return header, [
        (
            dt.date.fromisoformat(d),
            group,
            portfolio,
            float(x),
            float(y),
            *(int(v) if v else None for v in rest),
        )
        for d, group, portfolio, x, y, *rest in rows
    ]


def make(path):
    fields, rows = raw_rows()
    types = [
        SqlType.date(),
        SqlType.text(),
        SqlType.text(),
        SqlType.double(),
        SqlType.double(),
    ] + [SqlType.big_int()] * 6
    table = TableDefinition(
        NAME,
        columns=[
            TableDefinition.Column(k, t) for k, t in zip(fields, types, strict=True)
        ],
    )
    with (
        HyperProcess(
            Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""}
        ) as proc,
        Connection(proc.endpoint, str(path), CreateMode.CREATE) as con,
    ):
        con.catalog.create_schema("Extract")
        con.catalog.create_table(table)
        with Inserter(con, table) as ins:
            ins.add_rows(rows)
            ins.execute()
        actual = con.execute_list_query('SELECT * FROM "Extract"."Extract"')
        if sorted((str(d), *vals) for d, *vals in actual) != sorted(
            (str(d), *vals) for d, *vals in rows
        ):
            raise ValueError("Extract differs from the CSV")
