"""Turn standard-template sheets into one long table: one row per record and field.

The template comes in two layouts. A wide sheet has one column per field code (4.1.1, 4.1.2, ...) and one
row per record; it is melted. A long 'Consolidated' sheet has a Reference column and a Value column. Many
files carry both with the same numbers, so the long layout is used only when a file has no wide sheet.
Sheets named 'Revisions' are kept separately: they are the CCP's own log of restatements.
"""
from __future__ import annotations

import csv
import re

import pandas as pd
from python_calamine import CalamineWorkbook

from .normalize import file_period, is_blank, key_name, norm_code, to_date, to_num
from .workdir import Workdir

LONG_COLUMNS = ["ccp_id", "src_path", "src_sheet", "file_period", "rec", "report_date", "report_level",
                "report_level_id", "currency", "description", "ccp_link", "system", "field", "value_raw",
                "value_num", "family"]
_OPTIONAL_KEYS = ["report_level", "report_level_id", "currency", "description", "ccp_link", "system"]
# These two CCPs publish per-section CSV files and a consolidated workbook with the same content.
CSV_ONLY = frozenset({"ice_clear_europe", "ice_clear_nl"})
_VALUE_TEXT_LIMIT = 500
_HEADER_SEARCH_ROWS = 15


def _header_index(rows: list[list]) -> int | None:
    for i, row in enumerate(rows[:_HEADER_SEARCH_ROWS]):
        if row and str(row[0]).strip().lower().replace(" ", "") == "reportdate":
            return i
    return None


def _text(value) -> str | None:
    return None if is_blank(value) else str(value).strip()


def parse_rows(rows: list[list], meta: dict, counts: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Records from one sheet, as (wide-layout records, long-layout records). One of the two is empty.

    Rows with no report date are skipped. Where such a row still holds a value, `counts["undated_rows"]`
    is increased, so the caller can report it.
    """
    wide, long_ = [], []
    h = _header_index(rows)
    if h is None:
        return wide, long_
    header = rows[h]
    columns = [(j, key_name(name), norm_code(name)) for j, name in enumerate(header)]
    field_columns = [(j, code) for j, _, code in columns if code]

    if field_columns:
        for sheet_row, r in enumerate(rows[h + 1:], start=h + 2):
            if not r or is_blank(r[0]):
                if r and counts is not None and any(j < len(r) and not is_blank(r[j]) for j, _ in field_columns):
                    counts["undated_rows"] = counts.get("undated_rows", 0) + 1
                continue
            base = dict(meta, rec=sheet_row)  # the sheet row links the fields of one record
            for j, key, _ in columns:
                if key and j < len(r) and key not in base:
                    base[key] = _text(r[j])
            base["report_date"] = to_date(r[0])
            for j, code in field_columns:
                if j >= len(r) or is_blank(r[j]):
                    continue
                wide.append(dict(base, field=code, value_raw=str(r[j]).strip()[:_VALUE_TEXT_LIMIT],
                                 value_num=to_num(r[j]), family="A"))
    elif any(re.sub(r"\W", "", str(name)).lower() == "reference" for name in header):
        index = {re.sub(r"[\W_]|1$", "", str(name)).lower(): j for j, name in enumerate(header)}

        def cell(r, key):
            j = index.get(key)
            return None if j is None or j >= len(r) else _text(r[j])

        for r in rows[h + 1:]:
            if not r or is_blank(r[0]):
                if r and counts is not None and cell(r, "value") is not None:
                    counts["undated_rows"] = counts.get("undated_rows", 0) + 1
                continue
            code, value = norm_code(cell(r, "reference") or ""), cell(r, "value")
            if not code or value is None:
                continue
            long_.append(dict(
                meta, report_date=to_date(r[0]), report_level=cell(r, "reportlevel"),
                report_level_id=cell(r, "reportlevelidentifier"), currency=cell(r, "currency"),
                description=cell(r, "description"), ccp_link=cell(r, "ccplink"), system=cell(r, "system"),
                field=code, value_raw=value[:_VALUE_TEXT_LIMIT], value_num=to_num(value), family="B"))
    return wide, long_


def parse_ccp(wd: Workdir, ccp_id: str, inventory: pd.DataFrame,
              issues: dict | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Long table and revisions table for one CCP, from the files the inventory marks as standard.

    A file that cannot be read in full is left out and recorded in `issues["unreadable"]` as
    (path, reason); `issues["undated_rows"]` counts skipped rows that held a value but no report date.
    """
    issues = issues if issues is not None else {}
    issues.setdefault("unreadable", [])
    wide, long_, revisions = [], [], []
    files = inventory[(inventory.ccp_id == ccp_id) & (inventory.std_sheets.fillna("") != "")]
    for f in files.itertuples():
        if ccp_id in CSV_ONLY and f.ext != "csv":
            continue
        path = wd.physical(f.path)
        meta = {"ccp_id": ccp_id, "src_path": f.path, "file_period": file_period(path.name)}
        n_wide, n_long, n_rev = len(wide), len(long_), len(revisions)
        try:
            if f.ext == "csv":
                with open(path, encoding="utf-8-sig", errors="replace") as fh:
                    rows = list(csv.reader(fh))
                a, b = parse_rows(rows, dict(meta, src_sheet=path.name), issues)
                wide += a
                long_ += b
            else:
                workbook = CalamineWorkbook.from_path(str(path))
                for sheet in f.std_sheets.split(";"):
                    rows = workbook.get_sheet_by_name(sheet).to_python()
                    if sheet.lower().startswith("revision"):
                        header = rows[0] if rows else []
                        revisions += [
                            dict(meta, src_sheet=sheet, **{str(k): str(v) for k, v in zip(header, r, strict=False)})
                            for r in rows[1:] if r and not is_blank(r[0])]
                        continue
                    a, b = parse_rows(rows, dict(meta, src_sheet=sheet), issues)
                    wide += a
                    long_ += b
        except Exception as exc:  # noqa: BLE001  one unreadable file must not stop the build
            del wide[n_wide:], long_[n_long:], revisions[n_rev:]
            issues["unreadable"].append((f.path, f"ERR {exc.__class__.__name__}: {str(exc)[:100]}"))
            continue
        if len(wide) > n_wide:  # the file has wide sheets: its long sheet would double count
            del long_[n_long:]

    df = pd.DataFrame(wide + long_)
    if df.empty:
        return pd.DataFrame(columns=LONG_COLUMNS), pd.DataFrame(revisions)
    for column in _OPTIONAL_KEYS + ["rec"]:
        if column not in df:
            df[column] = None
    df["report_date"] = df["report_date"].astype(str)
    df["value_num"] = pd.to_numeric(df["value_num"], errors="coerce")
    return df, pd.DataFrame(revisions)
