"""Small hand-built long tables for the vintage and quality tests."""
import pandas as pd

DEFAULTS = {
    "ccp_id": "x", "src_path": "raw/x/f_2026Q1.xlsx", "src_sheet": "s", "file_period": "2026Q1", "rec": 2,
    "report_date": "2026-03-31", "report_level": "CCP", "report_level_id": None, "currency": "EUR",
    "description": None, "ccp_link": None, "system": None, "field": "6.1.1", "value_raw": "1", "value_num": 1.0,
    "family": "A",
}


def frame(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame([{**DEFAULTS, **r} for r in rows])
