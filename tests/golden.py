"""Comparison helpers for the local acceptance test against the stored baseline."""
import io

import pandas as pd


def _normalised(df: pd.DataFrame) -> pd.DataFrame:
    df = df.astype(str)
    return df[sorted(df.columns)].sort_values(sorted(df.columns)).reset_index(drop=True)


def assert_same_table(a: pd.DataFrame, b: pd.DataFrame) -> None:
    """Same columns and the same rows, whatever their order."""
    assert set(a.columns) == set(b.columns), sorted(set(a.columns) ^ set(b.columns))
    assert len(a) == len(b), (len(a), len(b))
    pd.testing.assert_frame_equal(_normalised(a), _normalised(b))


def assert_same_csv(df: pd.DataFrame, baseline_path) -> None:
    """The frame, once written to CSV, has the same rows as the baseline CSV."""
    written = pd.read_csv(io.StringIO(df.to_csv(index=False)), dtype=str, keep_default_na=False)
    assert_same_table(written, pd.read_csv(baseline_path, dtype=str, keep_default_na=False))
