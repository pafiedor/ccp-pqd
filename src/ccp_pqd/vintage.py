"""Which quarter a row describes, which publication it came from, and which rows form a point-in-time panel.

Every row gets two periods. `quarter` is the quarter the value describes, read from the report date when
that is a quarter-end date and from the filename otherwise. `vintage` is the publication the row came from,
read from the filename. A file can carry earlier quarters as history, so the two differ.

Three selections follow:
- `as_published`: quarter == vintage, the value as first printed in its own file.
- `pit`: the row comes from the earliest publication that reports that CCP and quarter. Use this for a
  point-in-time panel; it also covers quarters that survive only as history in later files.
- `latest`: the row comes from the most recent publication, so it carries any restatement.

The rules below also repair the dating mistakes found in published files. Each repair is recorded in
`quarter_src` or `vintage_src`, so a reader can see which rows were touched and why.
"""
from __future__ import annotations

import pandas as pd

from .normalize import quarter_from_date

RECORD_KEY = ["ccp_id", "quarter", "field", "report_level_id", "description", "currency", "system",
              "file_segment", "src_sheet", "rec"]
# fetch --recheck saves changed content beside the original as <name>.rev<YYYYMMDD><ext>
_REVISED_COPY = r"\.rev(\d{8})(?=\.[^./]+$)"
_CCP_AUSTRIA_SEGMENTS = {"Electricity": "Electricity Spot Market", "Securities": "Securities Market"}


def _most_common(values: pd.Series):
    return values.value_counts().idxmax()


def assign_vintage(df: pd.DataFrame) -> pd.DataFrame:
    """Add quarter_date, vintage, quarter, quarter_src, vintage_src, as_published and file_segment.

    Rows whose report date contains no digit (totals, notes) are removed; the count per CCP is left in
    `attrs["dropped_rows"]`.
    """
    dated = df.report_date.str.contains(r"\d", na=False)
    dropped = df.loc[~dated, "ccp_id"].value_counts().to_dict()
    df = df[dated].copy()

    by_date = {d: quarter_from_date(d) for d in df.report_date.unique()}
    df["quarter_date"] = df.report_date.map(by_date)
    named_period = df.file_period.replace("", None)
    df["vintage"] = named_period
    df["quarter"] = df.quarter_date.fillna(df.vintage)
    df["quarter_src"] = df.quarter_date.notna().map({True: "date", False: "file"})

    # Report date with the wrong year: a file with no row at its own period, whose usual date has the right
    # quarter of the year but another year, is re-dated to the period in its filename.
    has_own_period = df.quarter.eq(df.vintage).groupby(df.src_path).transform("any")
    typo = ((~has_own_period) & df.vintage.notna() & df.quarter_date.notna()
            & (df.quarter_date.str[-2:] == df.vintage.str[-2:]) & (df.quarter_date != df.vintage))
    usual = df[typo].groupby("src_path").quarter_date.agg(_most_common)
    typo &= df.quarter_date.eq(df.src_path.map(usual))
    df.loc[typo, "quarter"] = df.loc[typo, "vintage"]
    df.loc[typo, "quarter_src"] = "file_reportdate_typo"

    # Filename gives a year only (annual workbooks): the vintage is the latest quarter the file reports.
    unnamed = df[df.vintage.isna() & df.quarter.notna()].astype({"quarter": str})
    df["vintage"] = df.vintage.fillna(df.src_path.map(unnamed.groupby("src_path").quarter.max()))
    df["vintage_src"] = named_period.notna().map({True: "file", False: "max_quarter_in_file"})

    # A file cannot report a quarter after its own period. If most of a file is later than its filename
    # says, the filename is wrong: the vintage becomes the file's most common quarter.
    usual_quarter = df.dropna(subset=["quarter"]).astype({"quarter": str}).groupby("src_path").quarter.agg(_most_common)
    misnamed = df.vintage.notna() & (df.src_path.map(usual_quarter) > df.vintage)
    df.loc[misnamed, "vintage"] = df.loc[misnamed, "src_path"].map(usual_quarter)
    df.loc[misnamed, "vintage_src"] = "modal_quarter_in_file"

    # Rows still dated after their file's period are report-date mistakes: re-dated to the vintage.
    future = df.quarter.notna() & df.vintage.notna() & (df.quarter.astype(str) > df.vintage.astype(str))
    df.loc[future, "quarter"] = df.loc[future, "vintage"]
    df.loc[future, "quarter_src"] = "future_date_typo"

    df["as_published"] = df.quarter == df.vintage

    # CCP Austria publishes its two markets in separate workbooks that share one report-level identifier.
    df["file_segment"] = None
    austria = df.ccp_id.eq("ccp_austria")
    for word, segment in _CCP_AUSTRIA_SEGMENTS.items():
        df.loc[austria & df.src_path.str.contains(word), "file_segment"] = segment

    df.attrs["dropped_rows"] = dropped
    return df


def select_point_in_time(df: pd.DataFrame) -> pd.DataFrame:
    """Add pit, latest and multi_row (see the module text). Expects the columns assign_vintage adds."""
    df = df.copy()
    vintage = df.vintage.fillna("").astype(str)
    per_quarter = vintage.groupby([df.ccp_id, df.quarter.fillna("")])
    usable = df.quarter.notna() & df.vintage.notna()
    # A revised copy of a file is the same publication, changed later at the source: the original stays
    # the point-in-time version and the newest copy is the latest.
    copy_date = df.src_path.str.extract(_REVISED_COPY)[0].fillna("")
    per_file = copy_date.groupby(df.src_path.str.replace(_REVISED_COPY, "", regex=True))
    df["pit"] = usable & vintage.eq(per_quarter.transform("min")) & copy_date.eq(per_file.transform("min"))
    df["latest"] = usable & vintage.eq(per_quarter.transform("max")) & copy_date.eq(per_file.transform("max"))

    key = df[RECORD_KEY].astype(str).agg("|".join, axis=1)
    # The same record with the same value in two files of one vintage is a re-upload: keep one copy.
    reupload = df.pit & (key + "|" + df.value_raw.astype(str)).where(df.pit).duplicated(keep="first")
    df.loc[reupload, "pit"] = False
    # Two files of one vintage that disagree: prefer the file whose name states the period.
    conflict = df.pit & key.where(df.pit).duplicated(keep=False)
    named = df.vintage_src.eq("file")
    group_has_named = named.where(conflict, False).groupby(key).transform("max").astype(bool)
    df.loc[conflict & ~named & group_has_named, "pit"] = False
    # What remains duplicated is unresolved and flagged for review.
    df["multi_row"] = df.pit & key.where(df.pit).duplicated(keep=False)
    return df
