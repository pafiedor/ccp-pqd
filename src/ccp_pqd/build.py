"""Build the long panel and the revisions table from the files in a workdir."""
from __future__ import annotations

import io
from dataclasses import dataclass

import pandas as pd

from .inventory import build_inventory
from .levels import normalise_level
from .parse import LONG_COLUMNS, parse_ccp
from .universe import ccp_ids
from .vintage import assign_vintage, select_point_in_time
from .workdir import Workdir

ADDED_COLUMNS = ["quarter_date", "vintage", "quarter", "quarter_src", "vintage_src", "as_published",
                 "file_segment", "pit", "latest", "multi_row", "level_norm"]


@dataclass(frozen=True)
class BuildResult:
    long_rows: int
    revision_rows: int
    ccps: int
    dropped_rows: dict[str, int]  # rows removed because their report date held no digit, per CCP
    undated_rows: dict[str, int]  # rows skipped because they held a value but no report date, per CCP
    unreadable: list[tuple[str, str]]  # (path, reason) for each file that could not be read


def _through_parquet(df: pd.DataFrame) -> pd.DataFrame:
    """Column types as they are after storage, so a build does not depend on how its parts were held."""
    buffer = io.BytesIO()
    df.to_parquet(buffer, index=False)
    buffer.seek(0)
    return pd.read_parquet(buffer)


def build(wd: Workdir, ccps: list[str] | None = None) -> BuildResult:
    """Inventory, parse and date every file; write data/pqd_long.parquet and data/pqd_revisions.parquet."""
    ccps = sorted(ccps if ccps is not None else ccp_ids())
    inventory = build_inventory(wd, ccps)
    unreadable = [(r.path, r.note) for r in inventory.itertuples() if str(r.note).startswith("ERR")]
    undated: dict[str, int] = {}
    parts, revision_parts = [], []
    for ccp in ccps:
        issues: dict = {}
        long_, revisions = parse_ccp(wd, ccp, inventory, issues)
        unreadable += issues["unreadable"]
        if issues.get("undated_rows"):
            undated[ccp] = issues["undated_rows"]
        if len(long_):
            parts.append(_through_parquet(long_))
        if len(revisions):
            revision_parts.append(_through_parquet(revisions.astype(str)))

    dropped: dict[str, int] = {}
    if parts:
        panel = assign_vintage(_through_parquet(pd.concat(parts, ignore_index=True)))
        dropped = panel.attrs.pop("dropped_rows", {})
        panel = select_point_in_time(panel)
        panel["level_norm"] = normalise_level(panel)
        panel.attrs = {}
    else:
        panel = pd.DataFrame(columns=LONG_COLUMNS + ADDED_COLUMNS)
    revisions = pd.concat(revision_parts, ignore_index=True) if revision_parts else pd.DataFrame()

    wd.data.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(wd.data / "pqd_long.parquet", index=False)
    revisions.astype(str).to_parquet(wd.data / "pqd_revisions.parquet", index=False)
    return BuildResult(long_rows=len(panel), revision_rows=len(revisions), ccps=panel.ccp_id.nunique(),
                       dropped_rows=dropped, undated_rows=undated, unreadable=unreadable)
