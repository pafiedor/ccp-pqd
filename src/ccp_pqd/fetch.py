"""Download disclosure files politely, and keep a log of what was fetched.

The client says who it is: the User-Agent names this project. Requests to one host are spaced out, a
rate-limit reply is waited out, and a file already on disk is never fetched again or overwritten. Every
download is logged with its size, SHA-256 and time, so a later change at the source can be detected.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import os
import re
import time
from collections.abc import Callable
from urllib.parse import unquote, urlparse

import requests

from . import __version__
from .workdir import Workdir

LOG_COLUMNS = ["ccp_id", "period", "url", "status", "bytes", "sha256", "path", "ts"]
_HOST_DELAY_SECONDS = {"www.ice.com": 12.0}
_DEFAULT_DELAY_SECONDS = 0.7
_ATTEMPTS = 4
_RATE_LIMIT_WAIT_SECONDS = 60
_MIN_FILE_BYTES = 200
_FILE_NAME = re.compile(r"\.(xlsx?|zip|csv|pdf)$", re.I)


def user_agent() -> str:
    """How this client identifies itself. Set CCP_PQD_USER_AGENT to add your own contact."""
    return os.environ.get("CCP_PQD_USER_AGENT") or f"ccp-pqd/{__version__} (+https://github.com/pafiedor/ccp-pqd)"


def http_get(url: str, timeout: float = 90):
    return requests.get(url, headers={"User-Agent": user_agent()}, timeout=timeout)


def _file_name(url: str, label: str) -> str:
    parsed = urlparse(url)
    # decode first, then keep only the last path component: an encoded separator must not survive
    name = re.split(r"[\\/]", unquote(parsed.path))[-1].replace(" ", "_")
    if _FILE_NAME.search(name):
        return name
    # an address that does not end in a file name: use the label, prefixed by the query's identifier
    prefix = re.sub(r"\W", "", parsed.query)[-10:] + "_" if parsed.query else ""
    return prefix + re.sub(r"[\\/\s]", "_", label)


def _is_file(response) -> bool:
    content = response.content
    return response.status_code == 200 and len(content) > _MIN_FILE_BYTES and b"<html" not in content[:500].lower()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download(
    rows: list[dict],
    wd: Workdir,
    get: Callable | None = None,
    recheck: bool = False,
    sleep: Callable[[float], None] = time.sleep,
    now: Callable[[], dt.datetime] = dt.datetime.now,
) -> list[dict]:
    """Fetch each row's file into raw/<ccp_id>/ and append to inventory/download_log.csv.

    A file already present is skipped. With `recheck`, it is fetched again and compared: identical content
    is logged as 'unchanged'; different content is saved beside the old file as <name>.rev<date><ext> and
    logged as 'changed'. The old file is never touched.
    """
    get = get or http_get
    log, last_request = [], {}
    for row in rows:
        folder = wd.raw / row["ccp_id"]
        path = folder / _file_name(row["url"], row["label"])
        present = path.exists() and path.stat().st_size > 0
        if present and not recheck:
            continue

        host = urlparse(row["url"]).netloc
        delay = _HOST_DELAY_SECONDS.get(host, _DEFAULT_DELAY_SECONDS)
        wait = delay - (time.monotonic() - last_request.get(host, 0.0))
        if host in last_request and wait > 0:
            sleep(wait)
        response, status = None, ""
        for attempt in range(_ATTEMPTS):
            try:
                response = get(row["url"])
            except requests.RequestException as exc:
                response, status = None, f"ERR {exc.__class__.__name__}"
                break
            last_request[host] = time.monotonic()
            status = response.status_code
            if status == 429 and attempt < _ATTEMPTS - 1:
                sleep(_RATE_LIMIT_WAIT_SECONDS * (attempt + 1))
                continue
            break

        entry = {"ccp_id": row["ccp_id"], "period": row.get("period", ""), "url": row["url"], "status": status,
                 "bytes": len(response.content) if response is not None else 0, "sha256": "", "path": "",
                 "ts": now().strftime("%Y-%m-%d %H:%M:%S")}
        if response is not None and _is_file(response):
            entry["sha256"] = _sha256(response.content)
            if present:
                versions = [path, *folder.glob(f"{path.stem}.rev*{path.suffix}")]
                if any(_sha256(v.read_bytes()) == entry["sha256"] for v in versions):
                    entry["status"] = "unchanged"
                else:
                    path = path.with_name(f"{path.stem}.rev{now():%Y%m%d}{path.suffix}")
                    entry["status"] = "changed"
            if entry["status"] != "unchanged":
                folder.mkdir(parents=True, exist_ok=True)
                path.write_bytes(response.content)
                entry["path"] = wd.logical(path)
        log.append(entry)

    if log:
        wd.inventory.mkdir(parents=True, exist_ok=True)
        log_path = wd.inventory / "download_log.csv"
        is_new = not log_path.exists()
        with open(log_path, "a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=LOG_COLUMNS)
            if is_new:
                writer.writeheader()
            writer.writerows(log)
    return log
