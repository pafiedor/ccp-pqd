import pandas as pd

from ccp_pqd.panels import total_im
from ccp_pqd.vintage import assign_vintage, select_point_in_time
from frames import frame

NO_FX = pd.DataFrame(columns=["CURRENCY", "TIME_PERIOD", "OBS_VALUE"])


def _im(*rows):
    base = {"field": "6.1.1", "description": "Total"}
    return select_point_in_time(assign_vintage(frame(*[{**base, **r} for r in rows])))


def test_ccp_level_row_preferred_over_services():
    panel = total_im(_im(
        {"report_level": "CCP", "report_level_id": "X", "value_num": 10e9, "rec": 2},
        {"report_level": "ClearingService", "report_level_id": "A", "value_num": 6e9, "rec": 3},
        {"report_level": "ClearingService", "report_level_id": "B", "value_num": 4e9, "rec": 4}), NO_FX)
    assert panel.to_dict("records") == [{"ccp_id": "x", "quarter": "2026Q1", "im_eur_bn": 10.0, "n_units": 1,
                                         "missing_fx": 0, "levels": "ccp"}]


def test_services_summed_when_no_ccp_row():
    panel = total_im(_im(
        {"report_level": "Clearing Service", "report_level_id": "A", "value_num": 6e9, "rec": 3},
        {"report_level": "Clearing_Service", "report_level_id": "B", "value_num": 4e9, "rec": 4}), NO_FX)
    assert (panel.loc[0, "im_eur_bn"], panel.loc[0, "n_units"], panel.loc[0, "levels"]) == (10.0, 2, "clearingservice")


def test_entity_row_kept_when_services_are_tagged_ccp():
    panel = total_im(_im(
        {"report_level_id": "Eurex Clearing", "value_num": 9e9, "rec": 2},
        {"report_level_id": "Eurex Clearing- Equity", "value_num": 4e9, "rec": 3}), NO_FX)
    assert (panel.loc[0, "im_eur_bn"], panel.loc[0, "n_units"]) == (9.0, 1)


def test_only_total_rows_of_field_6_1_1_count():
    panel = total_im(_im({"value_num": 5e9}, {"description": "House", "value_num": 3e9, "rec": 3},
                         {"field": "6.1.2", "value_num": 7e9, "rec": 4}), NO_FX)
    assert panel.loc[0, "im_eur_bn"] == 5.0


def test_foreign_currency_uses_last_rate_in_quarter():
    fx = pd.DataFrame({"CURRENCY": ["SEK", "SEK"], "TIME_PERIOD": ["2026-01-15", "2026-03-30"],
                       "OBS_VALUE": [10.0, 11.0]})
    panel = total_im(_im({"currency": "sek ", "value_num": 110e9}), fx)
    assert (panel.loc[0, "im_eur_bn"], panel.loc[0, "missing_fx"]) == (10.0, 0)


def test_missing_rate_is_counted_not_fatal():
    panel = total_im(_im({"currency": "SEK", "value_num": 110e9}), NO_FX)
    assert panel.loc[0, "missing_fx"] == 1 and panel.loc[0, "im_eur_bn"] == 0.0


def test_no_matching_rows_gives_an_empty_panel():
    assert total_im(_im({"field": "4.1.1"}), NO_FX).empty
