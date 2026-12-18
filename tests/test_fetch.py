import datetime as dt
from types import SimpleNamespace

import pytest

import ccp_pqd
from ccp_pqd.fetch import download, user_agent

BODY = b"PK" + b"x" * 400
ROW = {"ccp_id": "ecc", "period": "2026Q1", "url": "https://ccp.example/files/f_2026Q1.xlsx", "label": "f",
       "source_page": "https://ccp.example/"}
NOW = dt.datetime(2026, 12, 18, 10, 0, 0)


class Server:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def __call__(self, url):
        self.calls.append(url)
        status, content = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        return SimpleNamespace(status_code=status, content=content)


def _download(wd, server, **kw):
    return download([ROW], wd, get=server, sleep=lambda s: None, now=lambda: NOW, **kw)


def test_user_agent_default_and_override(monkeypatch):
    monkeypatch.delenv("CCP_PQD_USER_AGENT", raising=False)
    assert user_agent() == f"ccp-pqd/{ccp_pqd.__version__} (+https://github.com/pafiedor/ccp-pqd)"
    assert "Mozilla" not in user_agent()
    monkeypatch.setenv("CCP_PQD_USER_AGENT", "x")
    assert user_agent() == "x"


def test_download_saves_the_file_and_logs_its_hash(wd):
    log = _download(wd, Server((200, BODY)))
    assert (wd.raw / "ecc" / "f_2026Q1.xlsx").read_bytes() == BODY
    assert (log[0]["status"], log[0]["bytes"], log[0]["path"], len(log[0]["sha256"])) == (
        200, len(BODY), "raw/ecc/f_2026Q1.xlsx", 64)
    header = (wd.inventory / "download_log.csv").read_text().splitlines()[0]
    assert header == "ccp_id,period,url,status,bytes,sha256,path,ts"


def test_existing_file_is_never_overwritten(wd):
    _download(wd, Server((200, BODY)))
    server = Server((200, b"PK" + b"y" * 400))
    assert _download(wd, server) == [] and server.calls == []
    assert (wd.raw / "ecc" / "f_2026Q1.xlsx").read_bytes() == BODY


def test_html_served_with_status_200_is_not_saved(wd):
    log = _download(wd, Server((200, b"<html><body>" + b"blocked " * 60 + b"</body></html>")))
    assert not (wd.raw / "ecc" / "f_2026Q1.xlsx").exists() and log[0]["sha256"] == "" and log[0]["path"] == ""


def test_not_found_is_logged_and_nothing_is_saved(wd):
    log = _download(wd, Server((404, b"")))
    assert log[0]["status"] == 404 and not (wd.raw / "ecc" / "f_2026Q1.xlsx").exists()


def test_rate_limited_request_is_retried(wd):
    server = Server((429, b""), (429, b""), (200, BODY))
    log = _download(wd, server)
    assert log[0]["status"] == 200 and len(server.calls) == 3


def test_recheck_keeps_old_file_and_saves_changed_content(wd):
    _download(wd, Server((200, BODY)))
    new = b"PK" + b"y" * 400
    log = _download(wd, Server((200, new)), recheck=True)
    assert log[0]["status"] == "changed" and log[0]["path"] == "raw/ecc/f_2026Q1.rev20261218.xlsx"
    assert (wd.raw / "ecc" / "f_2026Q1.xlsx").read_bytes() == BODY
    assert (wd.raw / "ecc" / "f_2026Q1.rev20261218.xlsx").read_bytes() == new


def test_recheck_reports_unchanged_and_writes_nothing(wd):
    _download(wd, Server((200, BODY)))
    log = _download(wd, Server((200, BODY)), recheck=True)
    assert log[0]["status"] == "unchanged" and sorted(p.name for p in (wd.raw / "ecc").iterdir()) == ["f_2026Q1.xlsx"]


@pytest.mark.parametrize("url,label,want", [
    ("https://c.example/a/My%20File_2026Q1.xlsx", "x", "My_File_2026Q1.xlsx"),
    ("https://c.example/download?p_id=12345", "SKDD PQD 2026Q1.xlsx", "p_id12345_SKDD_PQD_2026Q1.xlsx")])
def test_saved_name_comes_from_the_url_or_the_label(wd, url, label, want):
    row = {**ROW, "url": url, "label": label}
    log = download([row], wd, get=Server((200, BODY)), sleep=lambda s: None, now=lambda: NOW)
    assert log[0]["path"] == f"raw/ecc/{want}"


@pytest.mark.parametrize("url,label,want", [
    ("https://c.example/a/..%2F..%2Fescaped_2026Q1.xlsx", "x", "escaped_2026Q1.xlsx"),
    ("https://c.example/download?id=7", "../a/b 2026Q1.xlsx", "id7_.._a_b_2026Q1.xlsx")])
def test_saved_name_cannot_leave_the_ccp_folder(wd, url, label, want):
    row = {**ROW, "url": url, "label": label}
    log = download([row], wd, get=Server((200, BODY)), sleep=lambda s: None, now=lambda: NOW)
    assert log[0]["path"] == f"raw/ecc/{want}" and (wd.raw / "ecc" / want).exists()
