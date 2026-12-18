from ccp_pqd.workdir import Workdir


def test_defaults_are_subfolders_of_root(tmp_path):
    wd = Workdir.at(tmp_path)
    assert (wd.raw, wd.staging, wd.inventory, wd.data) == (
        tmp_path / "raw", tmp_path / "staging", tmp_path / "inventory", tmp_path / "data")


def test_logical_path_ignores_where_raw_physically_lives(tmp_path):
    wd = Workdir.at(tmp_path / "w", raw=tmp_path / "elsewhere" / "raw")
    assert wd.logical(tmp_path / "elsewhere" / "raw" / "ecc" / "a.xlsx") == "raw/ecc/a.xlsx"


def test_logical_path_for_staged_files(tmp_path):
    wd = Workdir.at(tmp_path)
    assert wd.logical(wd.staging / "omiclear" / "2024" / "f.xlsx") == "staging/omiclear/2024/f.xlsx"


def test_physical_is_the_inverse_of_logical(tmp_path):
    wd = Workdir.at(tmp_path / "w", raw=tmp_path / "elsewhere" / "raw")
    assert wd.physical("raw/ecc/a.xlsx") == tmp_path / "elsewhere" / "raw" / "ecc" / "a.xlsx"
    assert wd.physical("staging/omiclear/2024/f.csv") == tmp_path / "w" / "staging" / "omiclear" / "2024" / "f.csv"
