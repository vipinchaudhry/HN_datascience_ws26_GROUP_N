"""RQ1 — How united is each political group? (cohesion and dissent)

Two levels of analysis:

1. GROUP level, per vote: the Agreement Index (AI) of Hix, Noury & Roland (2005).
       AI = (max(F, A, Ab) - 0.5 * (n - max(F, A, Ab))) / n
   with F/A/Ab the group's FOR/AGAINST/ABSTENTION counts and n = F + A + Ab.
   AI = 1 -> everyone in the group chose the same position.
   AI = 0 -> the group split exactly evenly over the three positions.

2. MEMBER level: how often does an MEP vote differently from their group's majority?
   The majority is computed WITHOUT that MEP ("leave-one-out"), so a member never
   helps define the line they are measured against. That matters most in small groups.

Conventions used throughout (see methodology_RQ1.md for the reasoning):
- DID_NOT_VOTE = absence -> removed before any calculation.
- ABSTENTION is a real position (an MEP who abstains while the group votes FOR is not
  following the group line).
- Group membership = the group on the day of the vote (member_votes.group_code).
- If the group majority is tied (e.g. 10 FOR vs 10 AGAINST), there is no line to defect
  from, so the vote is flagged and NOT scored, instead of picking a side arbitrarily.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Repo root on the import path, so this file also works when run directly.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data_loader import DID_NOT_VOTE, PARTICIPATING_POSITIONS

POSITIONS = np.array(PARTICIPATING_POSITIONS)  # ["FOR", "AGAINST", "ABSTENTION"]


def participating(member_votes: pd.DataFrame) -> pd.DataFrame:
    """Drop DID_NOT_VOTE rows: absence is not a voting position."""
    out = member_votes[member_votes["position"] != DID_NOT_VOTE].copy()
    out["position"] = out["position"].astype(pd.CategoricalDtype(PARTICIPATING_POSITIONS))
    return out


def group_vote_counts(member_votes: pd.DataFrame, group_col: str = "group_code") -> pd.DataFrame:
    """Count FOR / AGAINST / ABSTENTION per (vote, group).

    Returns a DataFrame indexed by (vote_id, group) with columns FOR, AGAINST,
    ABSTENTION and n (number of participating group members).
    """
    p = participating(member_votes)
    counts = (
        p.groupby(["vote_id", group_col, "position"], observed=True)
        .size()
        .unstack("position", fill_value=0)
        .reindex(columns=PARTICIPATING_POSITIONS, fill_value=0)
    )
    counts.columns = list(counts.columns)  # plain column names instead of a categorical index
    counts["n"] = counts[PARTICIPATING_POSITIONS].sum(axis=1)
    return counts


def agreement_index(counts: pd.DataFrame, min_participants: int = 5) -> pd.Series:
    """Agreement Index per (vote, group). NaN when fewer than ``min_participants`` voted,
    because the AI of 1-4 people says little (one person always "agrees with themselves")."""
    values = counts[PARTICIPATING_POSITIONS]
    n = counts["n"]
    top = values.max(axis=1)  # size of the largest position bloc
    ai = (top - 0.5 * (n - top)) / n
    return ai.where(n >= min_participants).rename("ai")


def agreement_index_long(member_votes: pd.DataFrame, group_col: str = "group_code", min_participants: int = 5) -> pd.DataFrame:
    """Tidy table: one row per (vote, group) with counts and the AI. Rows with AI NaN are dropped."""
    counts = group_vote_counts(member_votes, group_col)
    counts["ai"] = agreement_index(counts, min_participants)
    return counts.dropna(subset=["ai"]).reset_index()


def leave_one_out_defections(member_votes: pd.DataFrame, group_col: str = "group_code", min_others: int = 4) -> pd.DataFrame:
    """For every participating member vote: what did the REST of the group do?

    Steps:
      1. Count the group's positions on the vote (including the member).
      2. Subtract the member's own vote -> counts of everyone else in the group.
      3. The plurality position among the others is the 'line'.
         - If two positions tie for the most votes -> no line (loo_tie = True, not scored).
         - If fewer than ``min_others`` others voted -> not scored (no meaningful line).
      4. defected = member's position != line (abstaining against a FOR line counts).
         opposed   = member voted FOR while the line was AGAINST, or the reverse
                     (a stricter definition that ignores abstentions).

    Returns one row per member vote with columns:
      vote_id, member_id, group, position, loo_line, loo_tie, scored, defected, opposed
    """
    p = participating(member_votes)[["vote_id", "member_id", group_col, "position"]]
    counts = group_vote_counts(member_votes, group_col)[PARTICIPATING_POSITIONS]
    rows = p.join(counts, on=["vote_id", group_col])

    others = rows[PARTICIPATING_POSITIONS].to_numpy(copy=True)
    own = rows["position"].cat.codes.to_numpy()  # 0 = FOR, 1 = AGAINST, 2 = ABSTENTION
    others[np.arange(len(rows)), own] -= 1  # remove the member's own vote

    n_others = others.sum(axis=1)
    top = others.max(axis=1)
    n_positions_at_top = (others == top[:, None]).sum(axis=1)
    line = others.argmax(axis=1)

    enough = n_others >= min_others
    tie = enough & (n_positions_at_top > 1)
    scored = enough & ~tie

    out = rows[["vote_id", "member_id", group_col, "position"]].copy()
    out["loo_line"] = pd.Series(np.where(scored, POSITIONS[line], None), index=rows.index)
    out["loo_tie"] = tie
    out["scored"] = scored
    # Only meaningful where scored; elsewhere set to NA so they don't count as "loyal".
    defected = line != own
    opposed = ((line == 0) & (own == 1)) | ((line == 1) & (own == 0))
    out["defected"] = pd.array(np.where(scored, defected, False), dtype="boolean")
    out["opposed"] = pd.array(np.where(scored, opposed, False), dtype="boolean")
    out.loc[~scored, ["defected", "opposed"]] = pd.NA
    return out


def defection_rates(flags: pd.DataFrame, group_col: str = "group_code", min_votes: int = 1000) -> pd.DataFrame:
    """Defection rate per (MEP, group).

    Per (MEP, group) rather than per MEP because 21 MEPs switched group: their votes in
    the old group are judged against the old group's line, and so on.
    Only rows with at least ``min_votes`` scored votes are kept; rates based on a
    handful of votes are noise (e.g. 1 defection out of 20 votes = 5%).
    """
    scored = flags[flags["scored"]]
    rates = scored.groupby(["member_id", group_col], observed=True).agg(
        n_scored=("defected", "size"),
        n_defected=("defected", "sum"),
        n_opposed=("opposed", "sum"),
    )
    rates["defection_rate"] = rates["n_defected"] / rates["n_scored"]
    rates["opposition_rate"] = rates["n_opposed"] / rates["n_scored"]
    return rates[rates["n_scored"] >= min_votes].reset_index()


def bootstrap_mean_ci(values: np.ndarray, n_boot: int = 2000, ci: float = 0.95, seed: int = 0):
    """Mean and percentile bootstrap confidence interval of the mean.

    Bootstrapping = resample the votes with replacement many times and look at how much
    the mean moves. It tells us whether a difference between two groups is bigger than
    what we'd get from which votes happened to be held.
    """
    rng = np.random.default_rng(seed)
    values = np.asarray(values, dtype=float)
    idx = rng.integers(0, len(values), size=(n_boot, len(values)))
    boot_means = values[idx].mean(axis=1)
    lo, hi = np.quantile(boot_means, [(1 - ci) / 2, 1 - (1 - ci) / 2])
    return values.mean(), lo, hi


def cohesion_summary(ai_long: pd.DataFrame, group_col: str = "group_code", n_boot: int = 2000) -> pd.DataFrame:
    """Per group: mean AI with 95% bootstrap CI, median, and share of votes with AI < 0.5."""
    rows = []
    for group, sub in ai_long.groupby(group_col, observed=True):
        mean, lo, hi = bootstrap_mean_ci(sub["ai"].to_numpy(), n_boot=n_boot)
        rows.append(
            {
                group_col: group,
                "n_votes": len(sub),
                "mean_ai": mean,
                "ci_low": lo,
                "ci_high": hi,
                "median_ai": sub["ai"].median(),
                # "split votes": the largest bloc had less than ~2/3 of the group
                "share_split_votes": (sub["ai"] < 0.5).mean(),
            }
        )
    return pd.DataFrame(rows).sort_values("mean_ai", ascending=False).reset_index(drop=True)


def mean_ai_by(ai_long: pd.DataFrame, vote_labels: pd.DataFrame, label_col: str, group_col: str = "group_code", min_votes: int = 30) -> pd.DataFrame:
    """Mean AI per group x label (e.g. committee or month) as a wide table.

    ``vote_labels`` maps vote_id -> label and may have several rows per vote (a vote can
    have several responsible committees); the vote then counts once for each label.
    Cells with fewer than ``min_votes`` votes are set to NaN (too few to compare).
    """
    merged = ai_long.merge(vote_labels[["vote_id", label_col]], on="vote_id")
    stats = merged.groupby([label_col, group_col], observed=True)["ai"].agg(["mean", "size"])
    stats.loc[stats["size"] < min_votes, "mean"] = np.nan
    return stats["mean"].unstack(group_col)