"""Acceptance test: the package reproduces the stored baseline from the real files. Local only.

Set CCP_PQD_GOLDEN_RAW to a folder that holds raw/<ccp>/ and CCP_PQD_GOLDEN_BASELINE to the baseline folder.
"""
import os
from pathlib import Path

import pandas as pd
import pytest

from ccp_pqd.build import build
from ccp_pqd.codebook import build_codebook
from ccp_pqd.coverage import coverage
from ccp_pqd.quality import quality_flags
from ccp_pqd.workdir import Workdir
from golden import assert_same_csv, assert_same_table

RAW, BASE = os.environ.get("CCP_PQD_GOLDEN_RAW"), os.environ.get("CCP_PQD_GOLDEN_BASELINE")
pytestmark = pytest.mark.skipif(not (RAW and BASE), reason="local only: needs the real files and the baseline")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    wd = Workdir.at(tmp_path_factory.mktemp("golden"), raw=Path(RAW) / "raw")
    build(wd)
    return wd, pd.read_parquet(wd.data / "pqd_long.parquet")


def test_long_panel_reproduces_the_baseline(built):
    assert_same_table(built[1], pd.read_parquet(Path(BASE) / "pqd_long.parquet"))


def test_revisions_reproduce_the_baseline(built):
    assert_same_table(pd.read_parquet(built[0].data / "pqd_revisions.parquet"),
                      pd.read_parquet(Path(BASE) / "pqd_revisions.parquet"))


def test_coverage_reproduces_the_baseline(built):
    assert_same_csv(coverage(built[1]), Path(BASE) / "coverage.csv")


def test_quality_flags_reproduce_the_baseline(built):
    assert_same_csv(quality_flags(built[1]), Path(BASE) / "quality_flags.csv")


def test_codebook_reproduces_the_baseline(built):
    assert_same_csv(build_codebook(built[0]), Path(BASE) / "codebook.csv")


def test_total_im_panel_reproduces_the_baseline(built):
    from ccp_pqd.panels import total_im
    fx = pd.read_csv(Path(RAW) / "data" / "ecb_exr_daily.csv", usecols=["CURRENCY", "TIME_PERIOD", "OBS_VALUE"])
    assert_same_csv(total_im(built[1], fx), Path(BASE) / "panel_im_total.csv")
