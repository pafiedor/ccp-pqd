"""Command line: ccp-pqd discover | fetch | build | coverage | flags | verify | panel | manifest."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import pandas as pd
import requests

from .build import build
from .coverage import coverage
from .fetch import download, http_get
from .manifest import build_manifest, verify
from .panels import total_im
from .quality import quality_flags
from .sources import SOURCES, discover
from .universe import ccp_ids
from .workdir import Workdir


class UsageError(Exception):
    """A mistake in how the command was called; reported in one line, exit code 2."""


class SourceError(Exception):
    """A source page that answered, but not with the page."""


def _ccps(names: list[str], with_files_only: bool = True) -> list[str]:
    known = ccp_ids(with_files_only=False)
    unknown = [n for n in names if n not in known]
    if unknown:
        raise UsageError(f"unknown CCP id: {', '.join(unknown)} (known: {', '.join(known)})")
    return names or ccp_ids(with_files_only=with_files_only)


def _need_raw(wd: Workdir) -> None:
    if not wd.raw.is_dir():
        raise UsageError(f"no raw/ folder in {wd.root}; run 'ccp-pqd fetch' or pass --workdir")


def _panel(wd: Workdir) -> pd.DataFrame:
    path = wd.data / "pqd_long.parquet"
    if not path.exists():
        raise UsageError(f"no panel in {wd.data}; run 'ccp-pqd build' first")
    return pd.read_parquet(path)


def _page_text(url: str) -> str:
    response = http_get(url)
    if response.status_code != 200:
        raise SourceError(f"HTTP {response.status_code}")
    return response.text


def _listed(ccp: str) -> list[dict] | None:
    """Files a CCP lists, or None (with one line on stderr) when it lists none by itself or cannot be reached."""
    source = SOURCES[ccp]
    if source.kind == "manual":
        print(f"{ccp}: {source.note} ({source.page})", file=sys.stderr)
        return []
    try:
        return discover(ccp, _page_text)
    except SourceError as exc:
        print(f"{ccp}: {exc} from {source.page}", file=sys.stderr)
    except requests.RequestException as exc:
        print(f"{ccp}: {exc.__class__.__name__} reaching {source.page}", file=sys.stderr)
    return None


def _discover(wd, args):
    rows, failed = [], False
    for ccp in _ccps(args.ccp, with_files_only=False):
        found = _listed(ccp)
        failed |= found is None
        rows += found or []
    writer = csv.DictWriter(sys.stdout, fieldnames=["ccp_id", "period", "url", "label", "source_page"])
    writer.writeheader()
    writer.writerows(rows)
    return 1 if failed else 0


def _fetch(wd, args):
    total = {"saved": 0, "changed": 0, "unchanged": 0, "failed": 0}
    failed = False
    for ccp in _ccps(args.ccp, with_files_only=False):
        found = _listed(ccp)
        failed |= found is None
        for entry in download(found or [], wd, recheck=args.recheck):
            if entry["status"] == "changed":
                print(f"{ccp}: changed at the source, saved as {entry['path']}")
            if entry["status"] in ("changed", "unchanged"):
                kind = entry["status"]
            else:
                kind = "saved" if entry["path"] else "failed"
            total[kind] += 1
    print(", ".join(f"{n} {kind}" for kind, n in total.items()))
    return 1 if failed else 0


def _build(wd, args):
    ccps = _ccps(args.ccp)
    _need_raw(wd)
    result = build(wd, ccps)
    print(f"{result.long_rows:,} rows, {result.revision_rows:,} revision rows, {result.ccps} CCPs")
    for ccp, n in sorted(result.dropped_rows.items()):
        print(f"{ccp}: dropped {n} rows whose report date is not a date")
    for ccp, n in sorted(result.undated_rows.items()):
        print(f"{ccp}: skipped {n} rows that hold a value but no report date")
    if result.unreadable:
        print(f"{len(result.unreadable)} files could not be read and were left out:")
        for path, reason in result.unreadable:
            print(f"  {path}: {reason}")
    return 0


def _coverage(wd, args):
    print(coverage(_panel(wd)).to_string(index=False))
    return 0


def _flags(wd, args):
    flags = quality_flags(_panel(wd))
    out = wd.data / "quality_flags.csv"
    flags.to_csv(out, index=False)
    print(f"{len(flags):,} flags written to {out}")
    if len(flags):
        print(flags.groupby(["ccp_id", "flag"]).size().unstack(fill_value=0).to_string())
    return 0


def _verify(wd, args):
    _need_raw(wd)
    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        raise UsageError(f"no manifest at {manifest_path}; pass --manifest")
    report = verify(wd, pd.read_csv(manifest_path, dtype=str, keep_default_na=False))
    print(", ".join(f"{n} {status}" for status, n in report.status.value_counts().items()))
    problems = report[report.status != "match"]
    if len(problems):
        print(problems.to_string(index=False))
    return 1 if report.status.isin(["mismatch", "missing"]).any() else 0


def _panel_total_im(wd, args):
    fx_path = Path(args.fx)
    if not fx_path.exists():
        raise UsageError(f"no exchange-rate file at {fx_path}")
    panel = total_im(_panel(wd), pd.read_csv(fx_path, usecols=["CURRENCY", "TIME_PERIOD", "OBS_VALUE"]))
    out = wd.data / "panel_im_total.csv"
    panel.to_csv(out, index=False)
    print(f"{len(panel):,} CCP-quarters written to {out}")
    return 0


def _manifest(wd, args):
    _need_raw(wd)
    manifest = build_manifest(wd)
    manifest.to_csv(args.out, index=False)
    print(f"{len(manifest):,} files listed in {args.out}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ccp-pqd", description=__doc__)
    parser.add_argument("--workdir", default=".", help="folder holding raw/, staging/, inventory/, data/")
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name, handler, help_text, with_ccps=False):
        p = sub.add_parser(name, help=help_text)
        if with_ccps:
            p.add_argument("ccp", nargs="*", help="CCP ids; all when omitted")
        p.set_defaults(handler=handler)
        return p

    command("discover", _discover, "list the files each CCP publishes", with_ccps=True)
    command("fetch", _fetch, "download files not yet in raw/", with_ccps=True).add_argument(
        "--recheck", action="store_true", help="fetch files again and report any that changed at the source")
    command("build", _build, "build the long panel from raw/", with_ccps=True)
    command("coverage", _coverage, "quarters held per CCP")
    command("flags", _flags, "write data-quality flags")
    command("verify", _verify, "check local files against a manifest").add_argument(
        "--manifest", default="manifest/files.csv")
    panel = command("panel", None, "worked example panels")
    panel_sub = panel.add_subparsers(dest="panel", required=True)
    im = panel_sub.add_parser("total-im", help="total initial margin per CCP and quarter, EUR bn")
    im.add_argument("--fx", required=True, help="ECB reference rates CSV: CURRENCY, TIME_PERIOD, OBS_VALUE")
    im.set_defaults(handler=_panel_total_im)
    command("manifest", _manifest, "list local source files with hashes").add_argument(
        "--out", default="manifest.csv")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return args.handler(Workdir.at(args.workdir), args)
    except UsageError as exc:
        print(f"ccp-pqd: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
