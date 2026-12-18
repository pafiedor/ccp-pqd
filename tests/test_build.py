import pandas as pd

from ccp_pqd.build import build
from ccp_pqd.codebook import build_codebook
from ccp_pqd.coverage import coverage
from fixtures import write_long_xlsx, write_wide_xlsx


def _two_quarters(wd):
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "s", 0, ["ReportDate", "ReportLevel", "6.1.1"],
                    [["2026-03-31", "CCP", 1]])
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q3.xlsx", "s", 0, ["ReportDate", "ReportLevel", "6.1.1"],
                    [["2026-03-31", "CCP", 1.5], ["2026-09-30", "CCP", 3]])


def test_build_reports_dropped_rows_per_ccp(wd):
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "s", 0, ["ReportDate", "6.1.1"],
                    [["2026-03-31", 1], ["Total", 2]])
    result = build(wd, ["ecc"])
    assert result.dropped_rows == {"ecc": 1} and result.long_rows == 1 and result.ccps == 1


def test_build_writes_the_panel_with_every_selection_column(wd):
    _two_quarters(wd)
    build(wd, ["ecc"])
    long_ = pd.read_parquet(wd.data / "pqd_long.parquet")
    assert {"quarter", "vintage", "pit", "latest", "as_published", "level_norm", "multi_row"} <= set(long_.columns)
    restated = long_[long_.quarter == "2026Q1"].sort_values("vintage")
    assert list(restated.pit) == [True, False] and list(restated.latest) == [False, True]
    assert list(restated.level_norm) == ["CCP", "CCP"]


def test_build_writes_revisions_as_text(wd):
    write_long_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "Revisions", [
        ["ReportDate", "Field"], ["2026-03-31", "6.1.1"]])
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "s", 0, ["ReportDate", "6.1.1"], [["2026-03-31", 1]])
    assert build(wd, ["ecc"]).revision_rows == 1
    assert pd.read_parquet(wd.data / "pqd_revisions.parquet").loc[0, "Field"] == "6.1.1"


def test_build_with_no_files_writes_an_empty_panel(wd):
    result = build(wd, ["ecc"])
    assert result.long_rows == 0 and pd.read_parquet(wd.data / "pqd_long.parquet").empty


def test_coverage_lists_gaps_and_quarters_known_only_from_later_files(wd):
    _two_quarters(wd)
    build(wd, ["ecc"])
    cov = coverage(pd.read_parquet(wd.data / "pqd_long.parquet"))
    assert cov.to_dict("records") == [{"ccp_id": "ecc", "first": "2026Q1", "last": "2026Q3", "n": 2,
                                       "missing": "2026Q2", "from_later_files": ""}]


def test_codebook_reads_guide_sheets_and_newest_file_wins(wd):
    for name, title in (("ECC_PQD_2026Q1.xlsx", "old title"), ("ECC_PQD_2026Q2.xlsx", "new title")):
        write_long_xlsx(wd.raw / "ecc" / name, "Guide", [
            ["Disclosure Reference", "Disclosure Title", "Disclosure Description", "Data Type"],
            ["4_1_1", title, "Own capital", "Numeric"]])
    cb = build_codebook(wd, ["ecc"])
    assert cb.to_dict("records") == [{"field": "4.1.1", "title": "new title", "description": "Own capital",
                                      "values": "", "datatype": "Numeric", "guide_src": "raw/ecc/ECC_PQD_2026Q2.xlsx"}]
