"""List every disclosure file in a workdir and say which sheets follow the standard template.

A sheet (or CSV file) is 'standard' when one of its first fifteen rows starts with 'ReportDate': that is
the header row of the CPMI-IOSCO quantitative disclosure template. Archives are unpacked into staging
first. A file that cannot be read is listed with a note; it never stops the run.
"""
from __future__ import annotations

import csv
import itertools
import os
import re
import zipfile
from pathlib import Path

import pandas as pd
from python_calamine import CalamineWorkbook

from .universe import ccp_ids
from .workdir import Workdir

COLUMNS = ["ccp_id", "path", "ext", "n_sheets", "std_sheets", "agg_sheet", "first_report_date", "note"]
_TABLE_MEMBER = re.compile(r"\.(xlsx|xlsm|xls|csv)$", re.IGNORECASE)
_AGGREGATE = re.compile(r"aggregat|consolidat", re.IGNORECASE)
_HEADER_SEARCH_ROWS = 15


def _is_header(row) -> bool:
    return bool(row) and str(row[0]).strip().lower().replace(" ", "") == "reportdate"


def _error_note(exc: Exception) -> str:
    return f"ERR {exc.__class__.__name__}: {str(exc)[:100]}"


def _files(top: Path) -> list[Path]:
    return [Path(root) / f for root, _, names in os.walk(top) for f in names if not f.startswith(".")]


def unzip_archives(wd: Workdir, ccps: list[str]) -> tuple[int, list[dict]]:
    """Unpack each archive under raw/<ccp> into staging/<ccp>/<archive name>/, table files only.

    Archives already unpacked are left alone. Returns the number unpacked and a record for each archive
    that could not be read.
    """
    done, failed = 0, []
    for ccp in ccps:
        for path in _files(wd.raw / ccp):
            if path.suffix.lower() != ".zip":
                continue
            out = wd.staging / ccp / path.stem
            if out.is_dir():
                continue
            try:
                with zipfile.ZipFile(path) as archive:
                    members = [m for m in archive.infolist() if not m.is_dir() and _TABLE_MEMBER.search(m.filename)]
                    out.mkdir(parents=True, exist_ok=True)
                    for m in members:
                        (out / os.path.basename(m.filename)).write_bytes(archive.read(m))
                done += 1
            except (zipfile.BadZipFile, OSError) as exc:
                failed.append(dict(ccp_id=ccp, path=wd.logical(path), ext="zip", n_sheets=0, std_sheets="",
                                   agg_sheet="", first_report_date="", note=_error_note(exc)))
    return done, failed


def classify_file(wd: Workdir, path: Path) -> dict:
    """Describe one file: which sheets are standard, which are aggregates, and the first report date."""
    logical = wd.logical(path)
    rec = dict(ccp_id=logical.split("/")[1], path=logical, ext=path.suffix.lstrip(".").lower(), n_sheets=0,
               std_sheets="", agg_sheet="", first_report_date="", note="")
    if not _TABLE_MEMBER.search(path.name):
        rec["note"] = "not a table file"
        return rec
    try:
        if rec["ext"] == "csv":
            with open(path, encoding="utf-8-sig", errors="replace", newline="") as fh:
                rows = list(itertools.islice(csv.reader(fh), _HEADER_SEARCH_ROWS))
            for i, row in enumerate(rows):
                if _is_header(row):
                    rec["std_sheets"] = path.name
                    rec["first_report_date"] = rows[i + 1][0][:10] if i + 1 < len(rows) else ""
                    if re.search(r"aggregat", str(path), re.IGNORECASE):
                        rec["agg_sheet"] = "csv"
                    break
            else:
                rec["note"] = "csv without ReportDate header"
        else:
            wb = CalamineWorkbook.from_path(str(path))
            rec["n_sheets"] = len(wb.sheet_names)
            standard = []
            for sheet in wb.sheet_names:
                rows = wb.get_sheet_by_name(sheet).to_python(nrows=_HEADER_SEARCH_ROWS)
                for i, row in enumerate(rows):
                    if _is_header(row):
                        standard.append(sheet)
                        if _AGGREGATE.search(sheet) and not rec["first_report_date"] and i + 1 < len(rows):
                            rec["first_report_date"] = str(rows[i + 1][0])[:10]
                        break
            rec["std_sheets"] = ";".join(standard)
            rec["agg_sheet"] = ";".join(s for s in standard if _AGGREGATE.search(s))
            if not standard:
                rec["note"] = "no ReportDate header; sheets: " + "|".join(wb.sheet_names[:10])
    except Exception as exc:  # an unreadable file is reported, not fatal
        rec["note"] = _error_note(exc)
    return rec


def build_inventory(wd: Workdir, ccps: list[str] | None = None) -> pd.DataFrame:
    """Unpack archives, classify every file of the given CCPs, and write inventory/files.csv."""
    ccps = list(ccps) if ccps is not None else ccp_ids()
    _, records = unzip_archives(wd, ccps)
    paths = [p for top in (wd.raw, wd.staging) for ccp in ccps for p in _files(top / ccp)
             if p.suffix.lower() != ".zip"]
    records += [classify_file(wd, p) for p in sorted(paths, key=wd.logical)]
    inv = pd.DataFrame(records, columns=COLUMNS)
    wd.inventory.mkdir(parents=True, exist_ok=True)
    inv.to_csv(wd.inventory / "files.csv", index=False)
    return inv
