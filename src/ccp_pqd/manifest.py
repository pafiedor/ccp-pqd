"""A list of the source files with their hashes, and a check of a local copy against it.

The manifest holds no disclosure values: only each file's name, size, SHA-256, and where and when it was
fetched. It lets anyone confirm that their download is the file this project read. A hash that differs
means the CCP has changed the file since.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from .universe import ccp_ids
from .workdir import Workdir

COLUMNS = ["ccp_id", "file", "bytes", "sha256", "url", "retrieved_at", "origin"]


def _raw_files(wd: Workdir) -> list[tuple[str, str, Path]]:
    found = []
    for ccp in ccp_ids(with_files_only=False):
        folder = wd.raw / ccp
        if folder.is_dir():
            found += [(ccp, p.relative_to(folder).as_posix(), p) for p in folder.rglob("*")
                      if p.is_file() and not p.name.startswith(".")]
    return sorted(found)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(wd: Workdir) -> pd.DataFrame:
    """One row per file under raw/<ccp>. `origin` is 'download' when the download log has the same hash,
    with its address and time; otherwise 'manual'."""
    fetched: dict[str, tuple[str, str]] = {}
    log_path = wd.inventory / "download_log.csv"
    if log_path.exists():
        log = pd.read_csv(log_path, dtype=str, keep_default_na=False)
        for row in log[log.sha256 != ""].itertuples():
            fetched.setdefault(row.sha256, (row.url, row.ts))
    rows = []
    for ccp, name, path in _raw_files(wd):
        sha = _sha256(path)
        url, ts = fetched.get(sha, ("", ""))
        rows.append({"ccp_id": ccp, "file": name, "bytes": path.stat().st_size, "sha256": sha, "url": url,
                     "retrieved_at": ts, "origin": "download" if sha in fetched else "manual"})
    return pd.DataFrame(rows, columns=COLUMNS)


def verify(wd: Workdir, manifest: pd.DataFrame) -> pd.DataFrame:
    """Compare local files with a manifest: match, mismatch (content differs), missing, or extra."""
    local = {(ccp, name): path for ccp, name, path in _raw_files(wd)}
    rows = []
    for entry in manifest.itertuples():
        path = local.pop((entry.ccp_id, entry.file), None)
        status = "missing" if path is None else "match" if _sha256(path) == entry.sha256 else "mismatch"
        rows.append({"ccp_id": entry.ccp_id, "file": entry.file, "status": status})
    rows += [{"ccp_id": ccp, "file": name, "status": "extra"} for ccp, name in sorted(local)]
    return pd.DataFrame(rows, columns=["ccp_id", "file", "status"])
