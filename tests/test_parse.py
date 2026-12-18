from ccp_pqd.parse import LONG_COLUMNS, parse_ccp, parse_rows

from ccp_pqd.inventory import build_inventory
from fixtures import write_long_xlsx, write_wide_xlsx, write_zip

META = {"ccp_id": "x", "src_path": "raw/x/f_2026Q1.xlsx", "src_sheet": "s", "file_period": "2026Q1"}


def test_wide_sheet_is_melted_one_row_per_record_and_field():
    rows = [["ReportDate", "ReportLevel", "Currency", "4_1_1", "4,1,2"], ["2026-03-31", "CCP", "EUR", "100", "1.234,5"]]
    wide, long_ = parse_rows(rows, META)
    assert [(r["field"], r["value_num"], r["rec"], r["family"]) for r in wide] == [
        ("4.1.1", 100.0, 2, "A"), ("4.1.2", 1234.5, 2, "A")]
    assert long_ == []
    assert wide[0]["report_level"] == "CCP" and wide[0]["currency"] == "EUR" and wide[0]["report_date"] == "2026-03-31"


def test_long_sheet_is_read_by_reference_and_value():
    rows = [["ReportDate", "ReportLevel", "Reference", "Value"], ["2026-03-31", "CCP", "6_1_1", "7"]]
    wide, long_ = parse_rows(rows, dict(META, file_period=""))
    assert wide == []
    assert (long_[0]["field"], long_[0]["value_num"], long_[0]["family"]) == ("6.1.1", 7.0, "B")


def test_blank_cells_and_blank_records_are_skipped():
    rows = [["ReportDate", "6.1.1", "6.1.2"], ["2026-03-31", "", 5], [None, 1, 2]]
    wide, _ = parse_rows(rows, META)
    assert [(r["field"], r["value_num"]) for r in wide] == [("6.1.2", 5.0)]


def test_sheet_without_a_header_yields_nothing():
    assert parse_rows([["a", "b"], [1, 2]], META) == ([], [])


def test_long_value_text_is_cut_at_500_characters():
    rows = [["ReportDate", "20.1.1"], ["2026-03-31", "x" * 600]]
    wide, _ = parse_rows(rows, META)
    assert len(wide[0]["value_raw"]) == 500 and wide[0]["value_num"] is None


def test_long_sheet_dropped_when_file_has_wide_sheets(wd):
    f = wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx"
    write_wide_xlsx(f, "ECC_DataFile_6_1", 0, ["ReportDate", "Currency", "6.1.1"], [["2026-03-31", "EUR", 10.0]])
    write_long_xlsx(f, "ECC_ConsolidatedDataFile", [
        ["ReportDate", "ReportLevel", "Reference", "Value"], ["2026-03-31", "CCP", "6.1.1", 10.0]])
    df, _ = parse_ccp(wd, "ecc", build_inventory(wd, ["ecc"]))
    assert set(df.family) == {"A"} and len(df) == 1


def test_long_sheet_used_when_file_has_no_wide_sheet(wd):
    write_long_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "ECC_ConsolidatedDataFile", [
        ["ReportDate", "ReportLevel", "Reference", "Value"], ["2026-03-31", "CCP", "6.1.1", 10.0]])
    df, _ = parse_ccp(wd, "ecc", build_inventory(wd, ["ecc"]))
    assert set(df.family) == {"B"} and df.loc[0, "src_path"] == "raw/ecc/ECC_PQD_2026Q1.xlsx"


def test_ice_uses_csv_only(wd):
    write_zip(wd.raw / "ice_clear_europe" / "ICEU_QuantitativeDisclosures_2026Q1.zip",
              {"ICEU_DataFile_6.csv": b"ReportDate,Currency,6.1.1\n2026-03-31,USD,5\n"})
    write_wide_xlsx(wd.raw / "ice_clear_europe" / "ICEU_Consolidated_2026Q1.xlsx", "DataFile_6", 0,
                    ["ReportDate", "Currency", "6.1.1"], [["2026-03-31", "USD", 5]])
    df, _ = parse_ccp(wd, "ice_clear_europe", build_inventory(wd, ["ice_clear_europe"]))
    assert df.src_path.str.endswith(".csv").all() and len(df) == 1
    assert df.loc[0, "file_period"] == "" and df.loc[0, "src_sheet"] == "ICEU_DataFile_6.csv"


def test_revisions_sheet_goes_to_the_revisions_table(wd):
    write_long_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "Revisions", [
        ["ReportDate", "Field", "Comment"], ["2026-03-31", "6.1.1", "restated"]])
    df, rev = parse_ccp(wd, "ecc", build_inventory(wd, ["ecc"]))
    assert len(rev) == 1 and len(df) == 0
    assert rev.loc[0, "Comment"] == "restated" and rev.loc[0, "src_sheet"] == "Revisions"


def test_ccp_with_no_files_gives_an_empty_table_with_all_columns(wd):
    df, rev = parse_ccp(wd, "ecc", build_inventory(wd, ["ecc"]))
    assert df.empty and list(df.columns) == LONG_COLUMNS and rev.empty
