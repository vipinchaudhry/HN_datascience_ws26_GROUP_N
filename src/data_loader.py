"""Load the raw HowTheyVote.eu CSV export (pinned release 2026-11-01).

Every function returns a pandas DataFrame with sensible dtypes. Nothing here
filters or transforms the data; that happens in ``preprocessing.py``.
"""

from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# Vote positions as used in member_votes.csv
FOR, AGAINST, ABSTENTION, DID_NOT_VOTE = "FOR", "AGAINST", "ABSTENTION", "DID_NOT_VOTE"
PARTICIPATING_POSITIONS = [FOR, AGAINST, ABSTENTION]
ALL_POSITIONS = PARTICIPATING_POSITIONS + [DID_NOT_VOTE]


def _csv_path(name: str, raw_dir: Path) -> Path:
    path = Path(raw_dir) / f"{name}.csv"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Extract the pinned 2026-11-01 HowTheyVote export into {raw_dir}."
        )
    return path


def _to_naive_datetime(series: pd.Series) -> pd.Series:
    """Parse timestamps; if they carry a timezone, convert to UTC and drop it."""
    # Some timestamps have fractional seconds ("...:37.025000"), so parse as ISO 8601.
    ts = pd.to_datetime(series, format="ISO8601")
    if ts.dt.tz is not None:
        ts = ts.dt.tz_convert("UTC").dt.tz_localize(None)
    return ts


def _to_bool(series: pd.Series) -> pd.Series:
    """Map 'True'/'False' strings (any case) or booleans to a nullable boolean."""
    if series.dtype == bool:
        return series
    return series.astype("string").str.lower().map({"true": True, "false": False}).astype("boolean")


def load_votes(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    votes = pd.read_csv(_csv_path("votes", raw_dir))
    votes["timestamp"] = _to_naive_datetime(votes["timestamp"])
    votes["is_main"] = _to_bool(votes["is_main"])
    return votes


def load_member_votes(raw_dir: Path = RAW_DIR, usecols=None) -> pd.DataFrame:
    """~18M rows across both terms. Categories keep memory to roughly 1 GB."""
    dtypes = {
        "vote_id": "int64",
        "member_id": "int64",
        "position": pd.CategoricalDtype(ALL_POSITIONS),
        "country_code": "category",
        "group_code": "category",
        "group_short_label": "category",
        "national_party_id": "string",
        "national_party_short_label": "string",
    }
    if usecols is not None:
        dtypes = {k: v for k, v in dtypes.items() if k in usecols}
    return pd.read_csv(_csv_path("member_votes", raw_dir), usecols=usecols, dtype=dtypes)


def load_members(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    return pd.read_csv(_csv_path("members", raw_dir), parse_dates=["date_of_birth"])


def load_group_memberships(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    return pd.read_csv(_csv_path("group_memberships", raw_dir), parse_dates=["start_date", "end_date"])


def load_table(name: str, raw_dir: Path = RAW_DIR, **read_csv_kwargs) -> pd.DataFrame:
    """Generic loader for the small lookup/link tables, e.g. 'groups', 'countries',
    'committees', 'responsible_committee_votes', 'oeil_subject_votes',
    'groups_required_for_majority'."""
    return pd.read_csv(_csv_path(name, raw_dir), **read_csv_kwargs)
