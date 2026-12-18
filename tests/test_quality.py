from ccp_pqd.quality import quality_flags
from ccp_pqd.vintage import assign_vintage, select_point_in_time
from frames import frame


def _panel(*rows):
    return select_point_in_time(assign_vintage(frame(*rows)))


def _two(field, first, second):
    return _panel(
        {"src_path": "raw/x/f_2025Q4.xlsx", "file_period": "2025Q4", "report_date": "2025-12-31", "field": field,
         "value_raw": str(first), "value_num": float(first)},
        {"src_path": "raw/x/f_2026Q1.xlsx", "file_period": "2026Q1", "report_date": "2026-03-31", "field": field,
         "value_raw": str(second), "value_num": float(second)})


def test_repeat_value_flag():
    flags = quality_flags(_two("6.1.1", 50000, 50000))
    assert len(flags) == 1
    assert (flags.loc[0, "flag"], flags.loc[0, "quarter"], flags.loc[0, "detail"]) == (
        "repeat_value", "2026Q1", "= 2025Q4 (50,000)")


def test_repeat_ignored_below_threshold_and_in_window_fields():
    assert quality_flags(_two("6.1.1", 9999, 9999)).empty
    assert quality_flags(_two("4.4.1", 50000, 50000)).empty


def test_jump_x50_flag():
    flags = quality_flags(_two("6.1.1", 20000, 1500000))
    assert list(flags.flag) == ["jump_x50"] and flags.loc[0, "detail"] == "2025Q4 20,000 -> 1,500,000"


def test_multi_value_flag_skips_multi_record_sections():
    def pair(field):
        base = {"field": field, "report_date": "2026-03-31"}
        return _panel({**base, "rec": 2, "value_raw": "1"}, {**base, "rec": 3, "value_raw": "2", "value_num": 2.0})
    flags = quality_flags(pair("6.1.1"))
    assert list(flags.flag) == ["multi_value"] and flags.loc[0, "detail"] == "2 values"
    assert quality_flags(pair("23.1.1")).empty


def test_no_flags_gives_an_empty_table_with_the_columns():
    flags = quality_flags(_two("6.1.1", 20000, 30000))
    assert flags.empty
    assert list(flags.columns)[:2] == ["flag", "ccp_id"] and list(flags.columns)[-2:] == ["quarter", "detail"]
