"""Build the cleaned 10th-term tables used by all three research questions.

Run from the repository root:

    python -m src.preprocessing

Outputs (in data/processed/):
    votes_t10.parquet         one row per roll-call vote, with margin columns
    member_votes_t10.parquet  one row per (vote, MEP), group/party as on the day of the vote
    members_t10.parquet       one row per MEP, with modal group/party and participation
    vote_committees_t10.parquet  vote -> responsible committee (0..n per vote)
    count_check_t10.csv       votes whose official counts disagree with member_votes (should be empty)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# When this file is run directly (VS Code's Run button, or `python src/preprocessing.py`),
# Python doesn't know it lives inside the `src` package. Adding the repo root to the
# import path makes `from src...` work in both cases.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data_loader import (
    ABSTENTION,
    AGAINST,
    DID_NOT_VOTE,
    FOR,
    PROCESSED_DIR,
    RAW_DIR,
    load_member_votes,
    load_members,
    load_table,
    load_votes,
    parquet_available,
    save_processed,
)

# First constituent sitting of the 10th term. Votes before this date belong to term 9.
TERM10_START = pd.Timestamp("2024-07-16")


def filter_term10(votes: pd.DataFrame, member_votes: pd.DataFrame, start: pd.Timestamp = TERM10_START):
    """Keep only votes on/after ``start`` and the member votes that belong to them."""
    votes_t10 = votes[votes["timestamp"] >= start].copy()
    mv_t10 = member_votes[member_votes["vote_id"].isin(votes_t10["id"])].copy()
    # Drop category levels that no longer occur (e.g. term-9 groups like ID)
    for col in mv_t10.select_dtypes("category").columns:
        if col != "position":
            mv_t10[col] = mv_t10[col].cat.remove_unused_categories()
    return votes_t10, mv_t10


def add_margin_columns(votes: pd.DataFrame) -> pd.DataFrame:
    """Margin measures used for RQ3 and for the 'contested votes' robustness check in RQ2.

    abs_margin   |FOR - AGAINST|
    norm_margin  |FOR - AGAINST| / (FOR + AGAINST); 0 = dead heat, 1 = unanimous. NaN if nobody voted F/A.
    turnout      share of seated MEPs who participated (F + A + Ab) / all listed MEPs
    """
    out = votes.copy()
    f, a = out["count_for"], out["count_against"]
    ab, dnv = out["count_abstention"], out["count_did_not_vote"]
    out["abs_margin"] = (f - a).abs()
    out["norm_margin"] = (f - a).abs() / (f + a).replace(0, np.nan)
    out["turnout"] = (f + a + ab) / (f + a + ab + dnv)
    return out


def check_vote_counts(votes: pd.DataFrame, member_votes: pd.DataFrame) -> pd.DataFrame:
    """Compare official counts in votes.csv with counts recomputed from member_votes.

    Returns the mismatching votes (empty DataFrame = fully consistent)."""
    recomputed = (
        member_votes.groupby(["vote_id", "position"], observed=False)
        .size()
        .unstack("position", fill_value=0)
        .reindex(columns=[FOR, AGAINST, ABSTENTION, DID_NOT_VOTE], fill_value=0)
    )
    official = votes.set_index("id")[["count_for", "count_against", "count_abstention", "count_did_not_vote"]]
    official.columns = [FOR, AGAINST, ABSTENTION, DID_NOT_VOTE]
    joined = official.join(recomputed, rsuffix="_recomputed", how="left").fillna(0)
    mismatch = np.zeros(len(joined), dtype=bool)
    for col in [FOR, AGAINST, ABSTENTION, DID_NOT_VOTE]:
        mismatch |= joined[col].to_numpy() != joined[f"{col}_recomputed"].to_numpy()
    result = joined[mismatch]
    result.index.name = "vote_id"
    return result.reset_index()


def _mode(series: pd.Series):
    counts = series.dropna().value_counts()
    return counts.index[0] if len(counts) else pd.NA


def build_member_table(member_votes: pd.DataFrame, members: pd.DataFrame) -> pd.DataFrame:
    """One row per MEP active in the period.

    main_group / main_national_party: the value the MEP held on most of their
    participating votes. Used only for labelling and for RQ2 (which needs one label
    per MEP). RQ1 uses the group on the day of each vote instead.
    n_groups > 1 flags MEPs who switched group (excluded in an RQ2 sensitivity check).
    """
    present = member_votes[member_votes["position"] != DID_NOT_VOTE]
    per_mep = present.groupby("member_id").agg(
        main_group=("group_code", _mode),
        n_groups=("group_code", "nunique"),
        main_national_party=("national_party_id", _mode),
        main_national_party_label=("national_party_short_label", _mode),
        n_votes_present=("vote_id", "size"),
    )
    listed = member_votes.groupby("member_id").agg(
        country_code=("country_code", _mode),
        n_votes_listed=("vote_id", "size"),
    )
    table = listed.join(per_mep, how="left")
    table["n_votes_present"] = table["n_votes_present"].fillna(0).astype(int)
    table["n_groups"] = table["n_groups"].fillna(0).astype(int)
    table["participation_rate"] = table["n_votes_present"] / table["n_votes_listed"]
    names = members.set_index("id")[["first_name", "last_name"]]
    table = table.join(names, how="left")
    table.index.name = "member_id"
    return table.reset_index()


def run(raw_dir: Path = RAW_DIR, processed_dir: Path = PROCESSED_DIR) -> dict:
    processed_dir = Path(processed_dir)
    processed_dir.mkdir(parents=True, exist_ok=True)

    votes = load_votes(raw_dir)
    member_votes = load_member_votes(raw_dir)
    members = load_members(raw_dir)

    votes_t10, mv_t10 = filter_term10(votes, member_votes)
    votes_t10 = add_margin_columns(votes_t10)
    members_t10 = build_member_table(mv_t10, members)
    mismatches = check_vote_counts(votes_t10, mv_t10)

    committees = load_table("responsible_committee_votes", raw_dir)
    vote_committees = committees[committees["vote_id"].isin(votes_t10["id"])]

        
    # Parquet where possible, pickle where Windows blocks pyarrow (see data_loader.save_processed)
    save_processed(votes_t10, "votes_t10", processed_dir)
    save_processed(mv_t10, "member_votes_t10", processed_dir)
    save_processed(members_t10, "members_t10", processed_dir)
    save_processed(vote_committees, "vote_committees_t10", processed_dir)

    mismatches.to_csv(processed_dir / "count_check_t10.csv", index=False)

    summary = {
        "file_format": "parquet" if parquet_available() else "pickle (parquet blocked/missing)",
        "votes": len(votes_t10),
        "first_vote": str(votes_t10["timestamp"].min()),
        "last_vote": str(votes_t10["timestamp"].max()),
        "main_votes": int(votes_t10["is_main"].sum()),
        "member_vote_rows": len(mv_t10),
        "meps": mv_t10["member_id"].nunique(),
        "group_switchers": int((members_t10["n_groups"] > 1).sum()),
        "count_mismatches": len(mismatches),
        "votes_with_committee": float(votes_t10["id"].isin(vote_committees["vote_id"]).mean()),
        **structural_checks(votes_t10, mv_t10), # this unpacks the dictionary returned by structural_checks()
    }
    return summary

def structural_checks(votes: pd.DataFrame, member_votes: pd.DataFrame) -> dict:
    """
    Basic integrity checks, e.g. every value should be 0; anything else means raw data changed or smth wrong in loading
    in this case, analysis should not run
    """
    return {
        "duplicate_vote_ids": int(votes["id"].duplicated().sum()),
        # the same MEP listed twice on the same vote would double-count their position
        "duplicate_member_votes": int(member_votes.duplicated(["vote_id", "member_id"]).sum()),
        "missing_group": int(member_votes["group_code"].isna().sum()),
        "missing_country": int(member_votes["country_code"].isna().sum()),
        "missing_position": int(member_votes["position"].isna().sum()),
        # member votes pointing to a vote that isn't in votes.csv
        "orphan_member_votes": int((~member_votes["vote_id"].isin(votes["id"])).sum()),
    }

if __name__ == "__main__":
    for key, value in run().items():
        print(f"{key:>22}: {value}")