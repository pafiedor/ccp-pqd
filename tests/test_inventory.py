from ccp_pqd.inventory import build_inventory
from fixtures import write_wide_xlsx, write_zip


def test_standard_sheet_found_when_header_is_not_the_first_row(wd):
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "ECC_DataFile_6_1", 3,
                    ["ReportDate", "Currency", "6.1.1"], [["2026-03-31", "EUR", 10.0]])
    inv = build_inventory(wd, ["ecc"])
    assert inv.loc[0, "std_sheets"] == "ECC_DataFile_6_1" and inv.loc[0, "note"] == ""


def test_zip_members_are_staged_and_classified(wd):
    write_zip(wd.raw / "ice_clear_europe" / "ICEU_QuantitativeDisclosures_2026Q1.zip",
              {"ICEU_DataFile_6.csv": b"ReportDate,Currency,6.1.1\n2026-03-31,USD,5\n", "readme.pdf": b"x"})
    inv = build_inventory(wd, ["ice_clear_europe"])
    assert list(inv.path) == ["staging/ice_clear_europe/ICEU_QuantitativeDisclosures_2026Q1/ICEU_DataFile_6.csv"]
    assert inv.loc[0, "std_sheets"] == "ICEU_DataFile_6.csv"


def test_corrupt_file_is_listed_with_a_note_and_does_not_stop_the_build(wd):
    (wd.raw / "ecc").mkdir(parents=True)
    (wd.raw / "ecc" / "broken_2026Q1.xlsx").write_bytes(b"<html>error</html>")
    inv = build_inventory(wd, ["ecc"])
    assert inv.loc[0, "note"].startswith("ERR") and inv.loc[0, "std_sheets"] == ""


def test_empty_file_is_listed_with_a_note(wd):
    (wd.raw / "ecc").mkdir(parents=True)
    (wd.raw / "ecc" / "empty_2026Q1.xlsx").write_bytes(b"")
    inv = build_inventory(wd, ["ecc"])
    assert inv.loc[0, "note"].startswith("ERR")


def test_folders_outside_the_universe_are_ignored(wd):
    (wd.raw / "board_papers").mkdir(parents=True)
    (wd.raw / "board_papers" / "x.csv").write_text("a,b\n1,2\n")
    assert build_inventory(wd).empty


def test_paths_use_forward_slashes(wd):
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "s", 0, ["ReportDate", "6.1.1"], [["2026-03-31", 1]])
    assert "\\" not in build_inventory(wd, ["ecc"]).loc[0, "path"]


def test_inventory_is_written_to_the_workdir(wd):
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "s", 0, ["ReportDate", "6.1.1"], [["2026-03-31", 1]])
    build_inventory(wd, ["ecc"])
    assert (wd.inventory / "files.csv").exists()


def test_archive_is_not_extracted_twice(wd):
    z = wd.raw / "omiclear" / "2024.zip"
    write_zip(z, {"a.csv": b"ReportDate,6.1.1\n2024-03-31,1\n"})
    build_inventory(wd, ["omiclear"])
    staged = wd.staging / "omiclear" / "2024" / "a.csv"
    staged.write_text("ReportDate,6.1.1\n2024-03-31,2\n")
    build_inventory(wd, ["omiclear"])
    assert "2024-03-31,2" in staged.read_text()


def test_hidden_system_files_are_ignored(wd):
    (wd.raw / "ecc").mkdir(parents=True)
    (wd.raw / "ecc" / ".DS_Store").write_bytes(b"\x00\x01")
    assert build_inventory(wd, ["ecc"]).empty


def test_corrupt_archive_is_listed_with_a_note(wd):
    (wd.raw / "omiclear").mkdir(parents=True)
    (wd.raw / "omiclear" / "2024.zip").write_bytes(b"not a zip")
    inv = build_inventory(wd, ["omiclear"])
    assert list(inv.path) == ["raw/omiclear/2024.zip"] and inv.loc[0, "note"].startswith("ERR")


def test_archive_in_a_subfolder_is_staged_under_its_ccp(wd):
    write_zip(wd.raw / "omiclear" / "2024" / "h1.zip", {"a.csv": b"ReportDate,6.1.1\n2024-03-31,1\n"})
    assert list(build_inventory(wd, ["omiclear"]).path) == ["staging/omiclear/h1/a.csv"]
