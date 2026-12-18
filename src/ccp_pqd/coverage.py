"""Which quarters the point-in-time panel holds for each CCP."""
from __future__ import annotations

import pandas as pd

COLUMNS = ["ccp_id", "first", "last", "n", "missing", "from_later_files"]
_FIRST_YEAR = 2015  # the disclosure framework took effect in 2015


def coverage(long_df: pd.DataFrame) -> pd.DataFrame:
    """Per CCP: first and last quarter, number of quarters, gaps in between, and the quarters known only
    because a later file carried them as history."""
    d = long_df[long_df.pit.astype(bool)]
    if d.empty:
        return pd.DataFrame(columns=COLUMNS)
    last_year = int(str(d.quarter.max())[:4])
    all_quarters = [f"{y}Q{q}" for y in range(_FIRST_YEAR, last_year + 1) for q in range(1, 5)]
    rows = []
    for ccp, g in d.groupby("ccp_id"):
        quarters = sorted(set(g.quarter))
        span = [q for q in all_quarters if quarters[0] <= q <= quarters[-1]]
        rows.append({
            "ccp_id": ccp, "first": quarters[0], "last": quarters[-1], "n": len(quarters),
            "missing": " ".join(q for q in span if q not in quarters),
            "from_later_files": " ".join(sorted(set(g[~g.as_published.astype(bool)].quarter))),
        })
    return pd.DataFrame(rows, columns=COLUMNS)
