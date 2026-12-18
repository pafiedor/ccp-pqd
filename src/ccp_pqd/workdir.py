"""Where a working copy keeps its files.

A workdir has four folders: raw (files as downloaded, one folder per CCP), staging (archives unpacked),
inventory (file lists and the download log) and data (outputs). raw and staging may live elsewhere, for
example on a shared drive; paths recorded in the outputs stay the same wherever they physically are.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Workdir:
    root: Path
    raw: Path
    staging: Path
    inventory: Path
    data: Path

    @classmethod
    def at(cls, root: Path | str, raw: Path | str | None = None, staging: Path | str | None = None) -> Workdir:
        root = Path(root)
        return cls(
            root=root,
            raw=Path(raw) if raw else root / "raw",
            staging=Path(staging) if staging else root / "staging",
            inventory=root / "inventory",
            data=root / "data",
        )

    def logical(self, path: Path | str) -> str:
        """Path as recorded in outputs: 'raw/<ccp>/<file>' or 'staging/<ccp>/<dir>/<file>', forward slashes."""
        path = Path(path)
        for name, base in (("raw", self.raw), ("staging", self.staging)):
            try:
                return f"{name}/{path.relative_to(base).as_posix()}"
            except ValueError:
                continue
        raise ValueError(f"{path} is not under raw or staging")

    def physical(self, logical: str) -> Path:
        """Inverse of logical()."""
        name, _, rest = logical.partition("/")
        return {"raw": self.raw, "staging": self.staging}[name] / rest
