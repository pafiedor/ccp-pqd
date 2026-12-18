"""One vocabulary for the level a row reports at.

CCPs write the report level as 'CCP', 'Clearing Service', 'ClearingService', 'Clearing_Service',
'DefaultFund' and so on; a few put their own name there, and a few put the level in the identifier column.
"""
from __future__ import annotations

import re

import pandas as pd

_LEVELS = {
    "ccp": "CCP",
    "clearingservice": "Clearing Service",
    "clearingsegment": "Clearing Segment",
    "defaultfund": "Default Fund",
    "membership": "Membership",
}
# CCPs that write an entity name where the level should be: these mean the CCP as a whole.
_ENTITY_NAMES = {"kdpw_ccp": ("kdpwccps.a.", "kdpwccp"), "omiclear": ("omiclear", "base")}


def _level(value) -> str | None:
    return _LEVELS.get(re.sub(r"[\s_]", "", str(value)).lower())


def normalise_level(df: pd.DataFrame) -> pd.Series:
    """CCP, Clearing Service, Clearing Segment, Default Fund, Membership, or Unresolved."""
    level = df.report_level.map(_level)
    compact = df.report_level.fillna("").str.replace(r"[\s_]", "", regex=True).str.lower()
    for ccp, names in _ENTITY_NAMES.items():
        level = level.mask(df.ccp_id.eq(ccp) & compact.isin(names), "CCP")
    level = level.fillna(df.report_level_id.map(_level))
    return level.fillna("Unresolved")
