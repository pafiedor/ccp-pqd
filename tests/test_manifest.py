import hashlib

import pandas as pd

from ccp_pqd.manifest import build_manifest, verify


def _put(wd, ccp, name, data):
    (wd.raw / ccp).mkdir(parents=True, exist_ok=True)
    (wd.raw / ccp / name).write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _log(wd, *rows):
    wd.inventory.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=["ccp_id", "period", "url", "status", "bytes", "sha256", "path", "ts"]).to_csv(
        wd.inventory / "download_log.csv", index=False)


def test_manifest_marks_files_without_a_log_row_as_manual(wd):
    sha = _put(wd, "ecc", "a_2026Q1.xlsx", b"aaa")
    _put(wd, "nasdaq_clearing", "n_2026Q1.xlsx", b"nnn")
    _log(wd, ["ecc", "2026Q1", "https://c.example/a_2026Q1.xlsx", 200, 3, sha, "raw/ecc/a_2026Q1.xlsx",
              "2026-10-22 10:30:50"],
         ["ecc", "2015Q1", "https://c.example/gone.xlsx", 404, 0, "", "", "2026-10-22 10:30:51"])
    m = build_manifest(wd)
    assert m.to_dict("records") == [
        {"ccp_id": "ecc", "file": "a_2026Q1.xlsx", "bytes": 3, "sha256": sha, "url": "https://c.example/a_2026Q1.xlsx",
         "retrieved_at": "2026-10-22 10:30:50", "origin": "download"},
        {"ccp_id": "nasdaq_clearing", "file": "n_2026Q1.xlsx", "bytes": 3,
         "sha256": hashlib.sha256(b"nnn").hexdigest(), "url": "", "retrieved_at": "", "origin": "manual"}]


def test_manifest_without_a_download_log_is_all_manual(wd):
    _put(wd, "ecc", "a.xlsx", b"aaa")
    assert list(build_manifest(wd).origin) == ["manual"]


def test_two_files_from_one_url_are_two_rows(wd):
    url = "https://c.example/CCG_Quantitative_Disclosure.xlsx"
    one, two = _put(wd, "euronext_clearing", "q1.xlsx", b"one"), _put(wd, "euronext_clearing", "q2.xlsx", b"two")
    _log(wd, ["euronext_clearing", "", url, 200, 3, one, "raw/euronext_clearing/q1.xlsx", "2026-07-01 09:00:00"],
         ["euronext_clearing", "", url, 200, 3, two, "raw/euronext_clearing/q2.xlsx", "2026-10-01 09:00:00"])
    m = build_manifest(wd)
    assert list(m.url) == [url, url] and m.sha256.nunique() == 2


def test_manifest_ignores_hidden_files_and_folders_outside_the_universe(wd):
    _put(wd, "ecc", ".DS_Store", b"x")
    _put(wd, "board_papers", "x.zip", b"x")
    assert build_manifest(wd).empty


def test_verify_statuses(wd):
    _put(wd, "ecc", "same.xlsx", b"same")
    _put(wd, "ecc", "changed.xlsx", b"old")
    _put(wd, "ecc", "gone.xlsx", b"gone")
    manifest = build_manifest(wd)
    (wd.raw / "ecc" / "changed.xlsx").write_bytes(b"new")
    (wd.raw / "ecc" / "gone.xlsx").unlink()
    _put(wd, "ecc", "added.xlsx", b"added")
    report = verify(wd, manifest)
    assert dict(zip(report.file, report.status, strict=True)) == {
        "same.xlsx": "match", "changed.xlsx": "mismatch", "gone.xlsx": "missing", "added.xlsx": "extra"}
