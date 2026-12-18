from ccp_pqd.vintage import assign_vintage, select_point_in_time
from frames import frame


def test_quarter_comes_from_report_date_when_quarter_end():
    f = {"src_path": "raw/x/f_2026Q2.xlsx", "file_period": "2026Q2"}
    d = assign_vintage(frame({**f, "report_date": "2026-03-31"}, {**f, "report_date": "2026-06-30"}))
    assert list(d.quarter) == ["2026Q1", "2026Q2"] and list(d.quarter_src) == ["date", "date"]
    assert list(d.as_published) == [False, True] and list(d.vintage) == ["2026Q2", "2026Q2"]


def test_quarter_falls_back_to_filename():
    d = assign_vintage(frame({"src_path": "raw/x/f_2026Q2.xlsx", "file_period": "2026Q2", "report_date": "2026-05-15"}))
    assert (d.loc[0, "quarter"], d.loc[0, "vintage"], d.loc[0, "quarter_src"]) == ("2026Q2", "2026Q2", "file")


def test_wrong_year_typo_is_redated():
    f = {"src_path": "raw/x/f_2022Q2.xlsx", "file_period": "2022Q2", "report_date": "2020-06-30"}
    d = assign_vintage(frame(f, {**f, "field": "6.1.2"}))
    assert set(d.quarter) == {"2022Q2"} and set(d.quarter_src) == {"file_reportdate_typo"}
    assert d.as_published.all()


def test_year_only_filename_takes_latest_quarter():
    f = {"src_path": "raw/x/stats_2025.xlsx", "file_period": ""}
    d = assign_vintage(frame(*[{**f, "report_date": day} for day in
                               ("2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31")]))
    assert set(d.vintage) == {"2025Q4"} and set(d.vintage_src) == {"max_quarter_in_file"}
    assert list(d.quarter) == ["2025Q1", "2025Q2", "2025Q3", "2025Q4"]


def test_filename_earlier_than_contents_uses_modal_quarter():
    f = {"src_path": "raw/x/f_2024Q1.xlsx", "file_period": "2024Q1"}
    d = assign_vintage(frame({**f, "report_date": "2024-03-31"},
                             *[{**f, "report_date": "2024-06-30", "field": c} for c in ("6.1.1", "6.1.2", "6.1.3")]))
    assert set(d.vintage) == {"2024Q2"} and set(d.vintage_src) == {"modal_quarter_in_file"}


def test_row_dated_after_its_file_is_redated():
    f = {"src_path": "raw/x/f_2020Q4.xlsx", "file_period": "2020Q4"}
    d = assign_vintage(frame({**f, "report_date": "2020-12-31"}, {**f, "report_date": "2020-12-31", "field": "6.1.2"},
                             {**f, "report_date": "2021-12-31", "field": "6.1.3"}))
    assert d.loc[2, "quarter"] == "2020Q4" and d.loc[2, "quarter_src"] == "future_date_typo"
    assert list(d.quarter_src[:2]) == ["date", "date"]


def test_rows_without_a_date_are_dropped_and_counted():
    d = assign_vintage(frame({}, {"report_date": "Total"}))
    assert len(d) == 1 and d.attrs["dropped_rows"] == {"x": 1}


def test_ccp_austria_file_segment():
    d = assign_vintage(frame(
        {"ccp_id": "ccp_austria", "src_path": "raw/ccp_austria/Electricity_2025Q1.xlsx", "file_period": "2025Q1",
         "report_date": "2025-03-31"},
        {"ccp_id": "ccp_austria", "src_path": "raw/ccp_austria/Securities_2025Q1.xlsx", "file_period": "2025Q1",
         "report_date": "2025-03-31"},
        {"ccp_id": "x", "src_path": "raw/x/Electricity_2025Q1.xlsx", "file_period": "2025Q1",
         "report_date": "2025-03-31"}))
    assert list(d.file_segment) == ["Electricity Spot Market", "Securities Market", None]


def test_pit_is_earliest_vintage_and_latest_is_newest():
    a = {"src_path": "raw/x/f_2025Q1.xlsx", "file_period": "2025Q1", "report_date": "2025-03-31"}
    b = {"src_path": "raw/x/f_2025Q3.xlsx", "file_period": "2025Q3"}
    d = select_point_in_time(assign_vintage(frame(
        a, {**b, "report_date": "2025-03-31", "value_raw": "9"}, {**b, "report_date": "2025-09-30"})))
    assert list(d.pit) == [True, False, True] and list(d.latest) == [False, True, True]


def test_identical_reupload_kept_once_in_pit():
    a = {"src_path": "raw/x/f_2025Q1.xlsx", "file_period": "2025Q1", "report_date": "2025-03-31"}
    d = select_point_in_time(assign_vintage(frame(a, {**a, "src_path": "raw/x/f_2025Q1_copy.xlsx"})))
    assert list(d.pit) == [True, False] and not d.multi_row.any()


def test_conflicting_copies_prefer_the_period_named_file():
    named = {"src_path": "raw/x/f_2025Q1.xlsx", "file_period": "2025Q1", "report_date": "2025-03-31", "value_raw": "1"}
    unnamed = {"src_path": "raw/x/f_undated.xlsx", "file_period": "", "report_date": "2025-03-31", "value_raw": "2"}
    d = select_point_in_time(assign_vintage(frame(unnamed, named)))
    assert list(d.pit) == [False, True] and not d.multi_row.any()


def test_conflicting_copies_with_no_named_file_are_flagged_multi_row():
    a = {"src_path": "raw/x/a_2025Q1.xlsx", "file_period": "2025Q1", "report_date": "2025-03-31", "value_raw": "1"}
    d = select_point_in_time(assign_vintage(frame(a, {**a, "src_path": "raw/x/b_2025Q1.xlsx", "value_raw": "2"})))
    assert list(d.pit) == [True, True] and list(d.multi_row) == [True, True]


def test_rows_without_any_quarter_are_in_neither_selection():
    d = select_point_in_time(assign_vintage(frame({"src_path": "raw/x/undated.xlsx", "file_period": "",
                                                   "report_date": "2018-02-15"})))
    assert not d.pit.any() and not d.latest.any()


def test_revised_copy_of_a_file_is_latest_and_the_original_stays_point_in_time():
    a = {"src_path": "raw/x/f_2026Q1.xlsx", "file_period": "2026Q1", "report_date": "2026-03-31", "value_raw": "5"}
    b = {**a, "src_path": "raw/x/f_2026Q1.rev20261218.xlsx", "value_raw": "6"}
    c = {**a, "src_path": "raw/x/f_2026Q1.rev20270105.xlsx", "value_raw": "7"}
    d = select_point_in_time(assign_vintage(frame(b, a, c)))
    assert list(d.pit) == [False, True, False] and list(d.latest) == [False, False, True]
    assert not d.multi_row.any()
