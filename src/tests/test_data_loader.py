"""Tests for saving/loading processed tables, including the pickle fallback used when
Windows blocks pyarrow. Run from the repo root:  pytest"""

import sys
import time
from pathlib import Path

import pandas as pd
import pytest

# Repo root on the import path, in case this file is run directly.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import src.data_loader as dl


@pytest.fixture
def df():
    return pd.DataFrame({"a": [1, 2], "b": pd.Categorical(["x", "y"])})


def test_pickle_roundtrip_keeps_dtypes(tmp_path, df):
    path = dl.save_processed(df, "t", tmp_path, fmt="pickle")
    assert path.suffix == ".pkl"
    back = dl.load_processed("t", tmp_path)
    pd.testing.assert_frame_equal(back, df)


def test_load_ignores_parquet_when_blocked(tmp_path, df, monkeypatch):
    if dl.parquet_available():
        dl.save_processed(df.assign(a=[9, 9]), "t", tmp_path, fmt="parquet")  # stale parquet
    time.sleep(0.01)
    dl.save_processed(df, "t", tmp_path, fmt="pickle")
    monkeypatch.setattr(dl, "parquet_available", lambda: False)  # pretend Windows blocks pyarrow
    assert dl.load_processed("t", tmp_path)["a"].tolist() == [1, 2]


def test_helpful_error_when_only_blocked_parquet_exists(tmp_path, df, monkeypatch):
    if not dl.parquet_available():
        pytest.skip("needs parquet to create the file")
    dl.save_processed(df, "t", tmp_path, fmt="parquet")
    monkeypatch.setattr(dl, "parquet_available", lambda: False)
    with pytest.raises(ImportError, match="Re-run"):
        dl.load_processed("t", tmp_path)


def test_missing_file_message(tmp_path):
    with pytest.raises(FileNotFoundError, match="preprocessing"):
        dl.load_processed("nothing_here", tmp_path)
