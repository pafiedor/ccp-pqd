"""The CCPs covered: the EU-authorised CCPs plus the two UK CCPs recognised as Tier 2."""
from __future__ import annotations

from importlib import resources

import pandas as pd

# In the universe but with no disclosure files published yet.
NO_FILES = frozenset({"ccp_ro"})


def load_universe() -> pd.DataFrame:
    """One row per CCP: ccp_id, name, lei, country, authority, status, source."""
    with resources.files("ccp_pqd").joinpath("data/universe.csv").open(encoding="utf-8") as fh:
        return pd.read_csv(fh, dtype=str)


def ccp_ids(with_files_only: bool = True) -> list[str]:
    ids = load_universe().ccp_id.tolist()
    return [c for c in ids if c not in NO_FILES] if with_files_only else ids
