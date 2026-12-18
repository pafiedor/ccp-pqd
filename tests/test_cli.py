import pandas as pd

from ccp_pqd.cli import main
from ccp_pqd.manifest import build_manifest
from ccp_pqd.workdir import Workdir
from fixtures import write_wide_xlsx


def _workdir(tmp_path):
    wd = Workdir.at(tmp_path)
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "s", 0,
                    ["ReportDate", "ReportLevel", "Currency", "Description", "6.1.1"],
                    [["2026-03-31", "CCP", "EUR", "Total", 5e9]])
    write_wide_xlsx(wd.raw / "lch_sa" / "LCH_SA_2026Q1.xlsx", "s", 0, ["ReportDate", "6.1.1"], [["2026-03-31", 2]])
    return wd


def _one_line_error(capsys, word):
    err = capsys.readouterr().err
    assert len(err.strip().splitlines()) == 1 and word in err and "Traceback" not in err


def test_unknown_ccp_exits_2_with_one_line(tmp_path, capsys):
    _workdir(tmp_path)
    assert main(["--workdir", str(tmp_path), "build", "nope"]) == 2
    _one_line_error(capsys, "nope")


def test_workdir_without_raw_exits_2_with_one_line(tmp_path, capsys):
    assert main(["--workdir", str(tmp_path), "build"]) == 2
    _one_line_error(capsys, "raw")


def test_coverage_before_build_exits_2_with_one_line(tmp_path, capsys):
    _workdir(tmp_path)
    assert main(["--workdir", str(tmp_path), "coverage"]) == 2
    _one_line_error(capsys, "build")


def test_build_then_coverage_end_to_end(tmp_path, capsys):
    _workdir(tmp_path)
    assert main(["--workdir", str(tmp_path), "build"]) == 0
    assert "2 rows" in capsys.readouterr().out
    assert main(["--workdir", str(tmp_path), "coverage"]) == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip().startswith(("ecc", "lch_sa"))]
    assert len(lines) == 2 and "2026Q1" in lines[0]


def test_build_reports_dropped_rows(tmp_path, capsys):
    wd = Workdir.at(tmp_path)
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "s", 0, ["ReportDate", "6.1.1"],
                    [["2026-03-31", 1], ["Total", 2]])
    assert main(["--workdir", str(tmp_path), "build", "ecc"]) == 0
    assert "dropped" in capsys.readouterr().out


def test_flags_writes_the_flag_table(tmp_path, capsys):
    wd = _workdir(tmp_path)
    main(["--workdir", str(tmp_path), "build"])
    assert main(["--workdir", str(tmp_path), "flags"]) == 0
    assert (wd.data / "quality_flags.csv").exists()


def test_panel_total_im_writes_the_panel(tmp_path, capsys):
    wd = _workdir(tmp_path)
    main(["--workdir", str(tmp_path), "build"])
    fx = tmp_path / "fx.csv"
    fx.write_text("CURRENCY,TIME_PERIOD,OBS_VALUE\nUSD,2026-03-31,1.1\n")
    assert main(["--workdir", str(tmp_path), "panel", "total-im", "--fx", str(fx)]) == 0
    panel = pd.read_csv(wd.data / "panel_im_total.csv")
    assert panel.loc[panel.ccp_id == "ecc", "im_eur_bn"].iloc[0] == 5.0


def test_verify_exit_codes(tmp_path, capsys):
    wd = _workdir(tmp_path)
    manifest = tmp_path / "files.csv"
    build_manifest(wd).to_csv(manifest, index=False)
    assert main(["--workdir", str(tmp_path), "verify", "--manifest", str(manifest)]) == 0
    (wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx").write_bytes(b"changed")
    assert main(["--workdir", str(tmp_path), "verify", "--manifest", str(manifest)]) == 1
    assert "mismatch" in capsys.readouterr().out


def test_discover_prints_the_note_for_a_manual_source(tmp_path, capsys):
    assert main(["--workdir", str(tmp_path), "discover", "nasdaq_clearing"]) == 0
    assert "by hand" in capsys.readouterr().err


def _failing_sites(monkeypatch):
    from types import SimpleNamespace

    import requests

    def get(url):
        if "cboe" in url:
            raise requests.ConnectionError("down")
        return SimpleNamespace(status_code=403, text="", content=b"")
    monkeypatch.setattr("ccp_pqd.cli.http_get", get)


def test_fetch_reports_each_source_that_fails_and_carries_on(tmp_path, capsys, monkeypatch):
    _failing_sites(monkeypatch)
    assert main(["--workdir", str(tmp_path), "fetch", "cboe_clear_europe", "ccp_austria"]) == 1
    err = capsys.readouterr().err
    assert "cboe_clear_europe" in err and "ccp_austria" in err and "403" in err and "Traceback" not in err


def test_discover_reports_each_source_that_fails_and_carries_on(tmp_path, capsys, monkeypatch):
    _failing_sites(monkeypatch)
    assert main(["--workdir", str(tmp_path), "discover", "cboe_clear_europe", "ccp_austria"]) == 1
    err = capsys.readouterr().err
    assert "cboe_clear_europe" in err and "ccp_austria: HTTP 403" in err


def test_build_summary_names_unreadable_files_and_undated_rows(tmp_path, capsys):
    wd = Workdir.at(tmp_path)
    write_wide_xlsx(wd.raw / "ecc" / "ECC_PQD_2026Q1.xlsx", "s", 0, ["ReportDate", "6.1.1"],
                    [["2026-03-31", 1], [None, 5]])
    (wd.raw / "ecc" / "broken_2026Q2.xlsx").write_bytes(b"<html>error</html>")
    assert main(["--workdir", str(tmp_path), "build", "ecc"]) == 0
    out = capsys.readouterr().out
    assert "could not be read" in out and "raw/ecc/broken_2026Q2.xlsx" in out and "no report date" in out
