"""Flags on the point-in-time series. They are for review: nothing is removed from the panel.

repeat_value  A stock or flow value of 10,000 or more that is identical to the same series in an earlier
              quarter: usually a figure carried forward or copied. Checked in sections 6.1, 6.2, 6.6, 6.7,
              6.8, 16.2 and 23.1; fields measured over a twelve-month window repeat legitimately.
jump_x50      A series that moves by a factor of fifty or more from one quarter to the next: usually a
              change of unit or scale.
multi_value   More than one distinct value for one series in one quarter, outside the sections that
              hold several records by design (5, 18, 20, 23).
"""
from __future__ import annotations

import pandas as pd

SERIES_KEY = ["ccp_id", "field", "report_level_id", "description", "currency", "system", "file_segment"]
COLUMNS = ["flag"] + SERIES_KEY + ["quarter", "detail"]
_MULTI_RECORD_SECTIONS = r"^(5|18|20|23)\."
_NOT_SUMMABLE_SECTIONS = r"^(5|18|20)\."
_REPEAT_CHECKED = r"^(6\.[12678]|16\.2|23\.1)\."
_MIN_SIZE = 1e4
_JUMP = 50


def quality_flags(long_df: pd.DataFrame) -> pd.DataFrame:
    d = long_df[long_df.pit.astype(bool)].astype({k: str for k in SERIES_KEY})
    flags = []

    def add(flag, row, detail):
        flags.append({"flag": flag, **{k: getattr(row, k) for k in SERIES_KEY}, "quarter": row.quarter,
                      "detail": detail})

    single = d[~d.field.str.match(_MULTI_RECORD_SECTIONS)]
    distinct = single.groupby(SERIES_KEY + ["quarter"]).value_raw.nunique()
    for row in distinct[distinct > 1].reset_index().itertuples():
        add("multi_value", row, f"{row.value_raw} values")

    numeric = d[d.value_num.notna() & ~d.field.str.match(_NOT_SUMMABLE_SECTIONS)]
    s = (numeric.groupby(SERIES_KEY + ["quarter"]).value_num.sum().reset_index()
         .sort_values(SERIES_KEY + ["quarter"]))
    s["prev"] = s.groupby(SERIES_KEY).value_num.shift()
    s["prev_quarter"] = s.groupby(SERIES_KEY).quarter.shift()

    first_seen: dict[tuple, str] = {}
    for row in s[(s.value_num.abs() >= _MIN_SIZE) & s.field.str.match(_REPEAT_CHECKED)].itertuples():
        key = tuple(getattr(row, k) for k in SERIES_KEY) + (row.value_num,)
        if key in first_seen:
            add("repeat_value", row, f"= {first_seen[key]} ({row.value_num:,.0f})")
        else:
            first_seen[key] = row.quarter

    movable = s[(s.prev.abs() >= _MIN_SIZE) & (s.value_num.abs() >= 1)]
    ratio = (movable.value_num / movable.prev).abs()
    for row in movable[(ratio >= _JUMP) | (ratio <= 1 / _JUMP)].itertuples():
        add("jump_x50", row, f"{row.prev_quarter} {row.prev:,.0f} -> {row.value_num:,.0f}")

    return pd.DataFrame(flags, columns=COLUMNS)
