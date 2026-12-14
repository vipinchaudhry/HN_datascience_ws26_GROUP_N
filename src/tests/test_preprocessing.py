"""Run from the repository root:  python -m pytest src/tests"""

import sys
from pathlib import Path

import pandas as pd
import pytest

from src.preprocessing import structural_checks


# Repo root on the import path, in case this file is run directly.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.data_loader import ALL_POSITIONS
from src.preprocessing import (
    add_margin_columns,
    build_member_table,
    check_vote_counts,
    filter_term10,
)


@pytest.fixture
def votes():
    return pd.DataFrame(
        {
            "id": [1, 2, 3],
            "timestamp": pd.to_datetime(["2024-07-10", "2024-07-17", "2025-01-01"]),
            "count_for": [2, 2, 1],
            "count_against": [1, 0, 1],
            "count_abstention": [0, 1, 0],
            "count_did_not_vote": [0, 0, 1],
        }
    )


@pytest.fixture
def member_votes():
    pos = pd.CategoricalDtype(ALL_POSITIONS)
    return pd.DataFrame(
        {
            "vote_id": [1, 1, 1, 2, 2, 2, 3, 3, 3],
            "member_id": [10, 11, 12] * 3,
            "position": pd.Series(
                ["FOR", "FOR", "AGAINST", "FOR", "FOR", "ABSTENTION", "FOR", "AGAINST", "DID_NOT_VOTE"],
                dtype=pos,
            ),
            "country_code": ["DEU", "FRA", "DEU"] * 3,
            "group_code": pd.Series(["EPP", "SD", "EPP", "EPP", "SD", "ECR", "EPP", "SD", "ECR"], dtype="category"),
            "national_party_id": pd.Series(["a", "b", "c"] * 3, dtype="string"),
            "national_party_short_label": pd.Series(["A", "B", "C"] * 3, dtype="string"),
        }
    )


def test_filter_term10_drops_term9_votes(votes, member_votes):
    v, mv = filter_term10(votes, member_votes)
    assert set(v["id"]) == {2, 3}
    assert set(mv["vote_id"]) == {2, 3}


def test_margins(votes):
    out = add_margin_columns(votes).set_index("id")
    assert out.loc[1, "norm_margin"] == pytest.approx(1 / 3)
    assert out.loc[2, "norm_margin"] == pytest.approx(1.0)
    assert out.loc[3, "norm_margin"] == pytest.approx(0.0)
    assert out.loc[3, "turnout"] == pytest.approx(2 / 3)


def test_count_check_consistent(votes, member_votes):
    assert check_vote_counts(votes, member_votes).empty


def test_count_check_detects_mismatch(votes, member_votes):
    bad = votes.copy()
    bad.loc[bad["id"] == 2, "count_for"] = 99
    result = check_vote_counts(bad, member_votes)
    assert list(result["vote_id"]) == [2]


def test_member_table_switcher_and_participation(member_votes):
    _, mv = filter_term10(
        pd.DataFrame({"id": [1, 2, 3], "timestamp": pd.to_datetime(["2024-07-17"] * 3)}), member_votes
    )
    members = pd.DataFrame({"id": [10, 11, 12], "first_name": ["x", "y", "z"], "last_name": ["X", "Y", "Z"]})
    table = build_member_table(mv, members).set_index("member_id")
    # MEP 12 was EPP on vote 1, ECR on vote 2, absent on vote 3
    assert table.loc[12, "n_groups"] == 2
    assert table.loc[12, "participation_rate"] == pytest.approx(2 / 3)
    assert table.loc[10, "main_group"] == "EPP"

    def test_structual_checks_clean_and_dirty(votes, member_votes):
        clean = structural_checks(votes, votes)
        assert  all(v == 0 for v in clean.values())
        dirty = pd.concat([member_votes, member_votes.iloc[[0]]]) # one duplicated row
        assert structural_checks(votes, dirty)["duplicate_member_votes"] == 1