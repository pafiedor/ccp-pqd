"""Field definitions, read from the 'Guide' sheet that the disclosure workbooks carry."""
from __future__ import annotations

import re

import pandas as pd
from python_calamine import CalamineWorkbook

from .universe import ccp_ids
from .workdir import Workdir

COLUMNS = ["field", "title", "description", "values", "datatype", "guide_src"]


def _natural(code: str) -> list:
    return [int(p) if p.isdigit() else p for p in re.sub(r"([a-z])$", r".\1", code).split(".")]


def build_codebook(wd: Workdir, ccps: list[str] | None = None) -> pd.DataFrame:
    """One row per field code. Where workbooks differ, the last file in name order that defines it wins."""
    ccps = ccps if ccps is not None else ccp_ids()
    workbooks = [p for ccp in ccps for p in (wd.raw / ccp).glob("*.xlsx") if not p.name.startswith(".")]
    fields: dict[str, dict] = {}
    for path in sorted(workbooks, key=wd.logical, reverse=True):
        try:
            workbook = CalamineWorkbook.from_path(str(path))
        except Exception:  # noqa: BLE001  an unreadable workbook has no guide to offer
            continue
        for sheet in workbook.sheet_names:
            if sheet.strip().lower() != "guide":
                continue
            rows = workbook.get_sheet_by_name(sheet).to_python()
            h = next((i for i, r in enumerate(rows[:10]) if any("reference" in str(x).lower() for x in r)), None)
            if h is None:
                continue
            names = [re.sub(r"\W", "", str(x)).lower() for x in rows[h]]

            def column(test, names=names):
                return next((i for i, name in enumerate(names) if test(name)), None)

            ref = column(lambda n: "reference" in n)
            title = column(lambda n: "title" in n)
            desc = column(lambda n: n in ("disclosuredescription", "description"))
            values = column(lambda n: "values" in n)
            dtype = column(lambda n: "datatype" in n)
            for r in rows[h + 1:]:
                if ref >= len(r):
                    continue
                code = re.sub(r"[_,]", ".", str(r[ref]).strip()).strip(".")
                if not re.match(r"^\d+\.\d+", code) or code in fields:
                    continue

                def text(i, r=r):
                    return " ".join(str(r[i]).split()) if i is not None and i < len(r) else ""

                fields[code] = {"field": code, "title": text(title), "description": text(desc),
                                "values": text(values), "datatype": text(dtype), "guide_src": wd.logical(path)}
    book = pd.DataFrame(list(fields.values()), columns=COLUMNS)
    return book.sort_values("field", key=lambda s: s.map(_natural)).reset_index(drop=True)
