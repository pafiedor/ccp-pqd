"""A worked example: total initial margin required per CCP and quarter, in euro.

It shows the three things any panel built from these disclosures has to settle: which rows to take (the
point-in-time selection), which level to add up (the CCP as a whole where it reports one, otherwise its
clearing services), and how to convert currencies (here the last ECB reference rate in the quarter).
"""
from __future__ import annotations

import pandas as pd

COLUMNS = ["ccp_id", "quarter", "im_eur_bn", "n_units", "missing_fx", "levels"]
FIELD_TOTAL_IM = "6.1.1"


def _quarter_end_rates(fx_daily: pd.DataFrame) -> pd.DataFrame:
    """Units of each currency per euro, last observation in each quarter."""
    fx = fx_daily[["CURRENCY", "TIME_PERIOD", "OBS_VALUE"]].copy()
    fx["quarter"] = pd.PeriodIndex(pd.to_datetime(fx.TIME_PERIOD), freq="Q").astype(str)
    rates = fx.sort_values("TIME_PERIOD").groupby(["CURRENCY", "quarter"]).OBS_VALUE.last().rename("per_eur")
    return rates.reset_index().rename(columns={"CURRENCY": "currency"})


def _one_ccp_quarter(g: pd.DataFrame) -> dict:
    if (g.level == "ccp").any():
        whole = g[g.level == "ccp"]
        # Early Eurex files tag each service as CCP level ('Eurex Clearing- Equity'): keep the entity row.
        entity = whole[~whole.report_level_id.fillna("").str.contains(r"-|–")]
        g = entity if len(entity) and len(entity) < len(whole) else whole
    g = g.drop_duplicates(["report_level_id", "currency", "value_num"])  # the same sheet repeated in a file
    return {"im_eur_bn": g.eur.sum() / 1e9, "n_units": len(g), "missing_fx": int(g.per_eur.isna().sum()),
            "levels": ",".join(sorted(g.level.unique()))}


def total_im(long_df: pd.DataFrame, fx_daily: pd.DataFrame) -> pd.DataFrame:
    """Total initial margin required (field 6.1.1, 'Total' rows) per CCP and quarter, EUR bn.

    `fx_daily` is the ECB reference-rate layout: CURRENCY, TIME_PERIOD, OBS_VALUE (units per euro).
    Rows in a currency with no rate for the quarter are counted in `missing_fx` and left out of the sum.
    """
    is_total = long_df.description.fillna("").str.strip().str.lower().eq("total")
    x = long_df[(long_df.field == FIELD_TOTAL_IM) & long_df.pit.astype(bool) & is_total].copy()
    if x.empty:
        return pd.DataFrame(columns=COLUMNS)
    x["level"] = x.report_level.fillna("").str.lower().str.replace(r"[\s_]", "", regex=True)
    x["currency"] = x.currency.fillna("").str.strip().str.upper().str[:3]
    x = x.merge(_quarter_end_rates(fx_daily), on=["currency", "quarter"], how="left")
    x.loc[x.currency == "EUR", "per_eur"] = 1.0
    x["eur"] = x.value_num / x.per_eur
    rows = [{"ccp_id": ccp, "quarter": quarter, **_one_ccp_quarter(g)}
            for (ccp, quarter), g in x.groupby(["ccp_id", "quarter"])]
    return pd.DataFrame(rows, columns=COLUMNS)
