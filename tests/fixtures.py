"""Writers for small synthetic disclosure files. No real CCP file is used in the tests."""
from __future__ import annotations

import zipfile
from pathlib import Path

from openpyxl import Workbook, load_workbook


def _sheet(path: Path, sheet: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        wb = load_workbook(path)
        ws = wb.create_sheet(sheet)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = sheet
    return wb, ws


def write_wide_xlsx(path: Path, sheet: str, header_row_index: int, columns: list, rows: list[list]) -> None:
    """A sheet with `header_row_index` filler rows, then the header, then the data rows.
    Adds the sheet if the workbook already exists."""
    wb, ws = _sheet(Path(path), sheet)
    for i in range(header_row_index):
        ws.append([f"note {i}"])
    ws.append(columns)
    for r in rows:
        ws.append(r)
    wb.save(path)


def write_long_xlsx(path: Path, sheet: str, rows: list[list]) -> None:
    """A sheet whose rows are given in full, header first."""
    wb, ws = _sheet(Path(path), sheet)
    for r in rows:
        ws.append(r)
    wb.save(path)


def write_zip(path: Path, members: dict[str, bytes]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
