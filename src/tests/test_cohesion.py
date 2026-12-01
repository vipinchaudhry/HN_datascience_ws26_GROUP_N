"""Hand-checked cases for the RQ1 functions. Run from the repo root:  pytest"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Repo root on the import path, in case this file is run directly.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.cohesion import (
    agreement_index,
    agreement_index_long,
    defection_rates,
    group_vote_counts,
    leave_one_out_defections,
)
from src.data_loader import ALL_POSITIONS


def make_member_votes(rows):
    """rows: list of (vote_id, member_id, group, position)."""
    df = pd.DataFrame(rows, columns=["vote_id", "member_id", "group_code", "position"])
    df["position"] = df["position"].astype(pd.CategoricalDtype(ALL_POSITIONS))
    return df


@pytest.fixture
def mv():
    rows = []
    # Vote 1, group G: 6 FOR, 0 AGAINST, 0 ABST + 1 absent  -> AI = 1
    rows += [(1, m, "G", "FOR") for m in range(6)] + [(1, 6, "G", "DID_NOT_VOTE")]
    # Vote 2, group G: 3 FOR, 3 AGAINST, 1 ABST
    rows += [(2, m, "G", "FOR") for m in range(3)]
    rows += [(2, m, "G", "AGAINST") for m in range(3, 6)] + [(2, 6, "G", "ABSTENTION")]
    # Vote 3, group G: 5 FOR, 1 ABSTENTION (member 5), 1 AGAINST (member 6)
    rows += [(3, m, "G", "FOR") for m in range(5)] + [(3, 5, "G", "ABSTENTION"), (3, 6, "G", "AGAINST")]
    return make_member_votes(rows)


def test_absent_members_are_not_counted(mv):
    counts = group_vote_counts(mv)
    assert counts.loc[(1, "G"), "n"] == 6


def test_agreement_index_values(mv):
    ai = agreement_index(group_vote_counts(mv))
    assert ai.loc[(1, "G")] == pytest.approx(1.0)
    # Vote 2: max = 3, n = 7 -> (3 - 0.5 * 4) / 7 = 1/7
    assert ai.loc[(2, "G")] == pytest.approx(1 / 7)
    # Vote 3: max = 5, n = 7 -> (5 - 0.5 * 2) / 7 = 4/7
    assert ai.loc[(3, "G")] == pytest.approx(4 / 7)


def test_agreement_index_three_way_even_split_is_zero():
    rows = [(1, m, "G", p) for m, p in enumerate(["FOR"] * 2 + ["AGAINST"] * 2 + ["ABSTENTION"] * 2)]
    ai = agreement_index(group_vote_counts(make_member_votes(rows)))
    assert ai.iloc[0] == pytest.approx(0.0)


def test_small_groups_get_nan():
    rows = [(1, 0, "G", "FOR"), (1, 1, "G", "FOR")]
    ai = agreement_index(group_vote_counts(make_member_votes(rows)), min_participants=5)
    assert np.isnan(ai.iloc[0])


def test_long_table_drops_nan_rows(mv):
    long = agreement_index_long(mv)
    assert set(long["vote_id"]) == {1, 2, 3}


def test_leave_one_out_line_and_defection(mv):
    flags = leave_one_out_defections(mv).set_index(["vote_id", "member_id"])
    # Vote 3: everyone else is mostly FOR -> abstainer and AGAINST-voter defect
    assert flags.loc[(3, 5), "loo_line"] == "FOR"
    assert bool(flags.loc[(3, 5), "defected"]) is True
    assert bool(flags.loc[(3, 5), "opposed"]) is False  # abstaining is not opposing
    assert bool(flags.loc[(3, 6), "opposed"]) is True
    assert bool(flags.loc[(3, 0), "defected"]) is False


def test_leave_one_out_changes_the_line_in_close_votes(mv):
    flags = leave_one_out_defections(mv).set_index(["vote_id", "member_id"])
    # Vote 2 (3 F / 3 A / 1 Ab): without a FOR voter, the others are 2 F / 3 A / 1 Ab
    # -> line = AGAINST, so the FOR voter is a defector.
    assert flags.loc[(2, 0), "loo_line"] == "AGAINST"
    assert bool(flags.loc[(2, 0), "defected"]) is True
    # The abstainer sees 3 F vs 3 A -> tie -> not scored.
    assert bool(flags.loc[(2, 6), "loo_tie"]) is True
    assert pd.isna(flags.loc[(2, 6), "defected"])


def test_absent_rows_are_not_in_flags(mv):
    flags = leave_one_out_defections(mv)
    assert not ((flags["vote_id"] == 1) & (flags["member_id"] == 6)).any()


def test_defection_rates(mv):
    rates = defection_rates(leave_one_out_defections(mv), min_votes=1).set_index("member_id")
    # Member 5: vote 1 loyal, vote 2 (AGAINST vs line FOR) defected, vote 3 defected
    assert rates.loc[5, "n_scored"] == 3
    assert rates.loc[5, "defection_rate"] == pytest.approx(2 / 3)