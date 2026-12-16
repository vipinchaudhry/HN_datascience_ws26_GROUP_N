# Data preparation

This document explains where the data comes from, how it is cleaned, which checks it passes, and why each decision was made. The code is in `src/data_loader.py` and `src/preprocessing.py`; the evidence (tables and figures) is in `notebooks/00_data_exploration.ipynb`.

---

## 1. Source

| | |
|---|---|
| Publisher | [HowTheyVote.eu](https://howtheyvote.eu/) |
| Release | Weekly export, **pinned to 2026-11-01** (`data/raw/last_updated.txt`: `2026-11-01T21:43:35+00:00`) |
| Licence | Open Database License (ODbL) 1.0; attribution required |
| Coverage | Roll-call votes in plenary since the start of the 9th term (July 2019) |
| Schema | `docs/Tables_Explanation.md` |

**Why pin a release?** The publisher labels the dataset as experimental: tables, columns and values can change between weekly exports. Every number in this project refers to the 2026-11-01 release. Using a newer release requires re-running all notebooks and reviewing the changes.

**What the data does not contain.** Only roll-call votes are recorded, where each MEP's position is published by name. Votes by show of hands, electronic votes without names, secret votes and committee votes are not included, and neither are vote corrections filed after a vote. Roll-call votes are often requested deliberately (for example by a group that wants to put others on record), so they are **not a random sample** of all parliamentary decisions. This is the main limitation of all results.

---

## 2. Pipeline

```
data/raw/*.csv
   │  src/data_loader.py      read with explicit data types (no changes)
   ▼
   │  src/preprocessing.py    filter, derive columns, check, save
   ▼
data/processed/
   ├── votes_t10.parquet            one row per vote (+ margin columns)   [.pkl if parquet is blocked]
   ├── member_votes_t10.parquet     one row per (vote, MEP)
   ├── members_t10.parquet          one row per MEP (labels, participation)
   ├── vote_committees_t10.parquet  vote → responsible committee(s)
   └── count_check_t10.csv          votes failing the count check (empty)
```

Run from the repository root: `python -m src.preprocessing` (about 15 seconds). Raw and processed data are not committed to Git; every team member regenerates the processed files locally.

**Why parquet?** It is much smaller and faster than CSV: the 10th-term member votes take about 6 MB instead of several hundred MB. It also preserves data types (categories, timestamps), so every notebook reads the data identically.

**Pickle fallback.** Parquet needs the `pyarrow` library, which ships compiled files (`.pyd`/DLL). On some Windows machines, Smart App Control or a company policy blocks these, and the error reads *"DLL load failed while importing _parquet: An Application Control policy has blocked this file."* `save_processed` then writes `.pkl` (pandas pickle) files instead. Pickle keeps all data types and needs no extra compiled library. `load_processed` reads whichever format exists and is usable, preferring the newest file. Processed files are never shared, so machines may differ in format without affecting results. Always load processed data with `load_processed("<name>")`, never `pd.read_parquet` directly.

---

## 3. Cleaning steps and decisions

### 3.1 Scope: 10th term only
Votes with `timestamp ≥ 2024-07-16` (the constituent sitting of the 10th Parliament).

| | Votes | First | Last |
|---|---|---|---|
| 9th term (excluded) | 19,277 | 2019-07-15 | 2024-04-25 |
| **10th term (used)** | **6,411** | 2024-07-17 | 2026-10-22 |

*Why:* the 2024 election changed the party system. Two groups (Patriots for Europe, Europe of Sovereign Nations) were founded and one (Identity and Democracy) dissolved. Comparing groups across terms would compare different systems. Within one term, group composition is stable enough for meaningful comparisons.

### 3.2 Voting positions

| Position | Member votes | Share | Treatment |
|---|---|---|---|
| AGAINST | 1,928,753 | 41.9% | position |
| FOR | 1,857,822 | 40.3% | position |
| DID_NOT_VOTE | 591,025 | 12.8% | **absence, removed before calculations** |
| ABSTENTION | 229,479 | 5.0% | **position, kept separate** |

- *Absence is not a position.* If absences counted, two MEPs who both missed a vote would "agree". The data also does not distinguish excused from unexcused absence, so we do not interpret absence at all.
- *Abstention is a position.* In the European Parliament, abstaining is a deliberate act and a common way to signal disagreement with one's group without voting against it. Merging it with FOR or AGAINST, or dropping it, would hide that signal.

### 3.3 Group and national party: on the day of the vote
`member_votes.group_code` and `national_party_id` record the MEP's group and party **at the time of each vote**. We use these directly and never assign an MEP's current group to past votes. 21 MEPs changed group during the term, many via Non-attached (e.g. Renew → Non-attached → ECR).

For analyses that need **one** label per MEP (pairwise comparisons in RQ2), `members_t10.main_group` is the group held on most of the MEP's votes. A sensitivity check excludes the 21 switchers.

### 3.4 Derived vote columns
Computed once, so every research question uses the same definitions:

| Column | Definition | Meaning |
|---|---|---|
| `abs_margin` | \|FOR − AGAINST\| | absolute closeness |
| `norm_margin` | \|FOR − AGAINST\| / (FOR + AGAINST) | 0 = dead heat, 1 = unanimous |
| `turnout` | (FOR + AGAINST + ABST) / all listed MEPs | share who participated |

A vote is **contested** when `norm_margin < 0.2`, i.e. about 60/40 or closer (907 votes, 14%). The median vote has `norm_margin` 0.43.

*Caveat:* 52 votes required an absolute majority (361 MEPs voting FOR) and 4 a two-thirds majority. For these, `norm_margin` does not measure how close the vote was to failing. RQ3 measures closeness against each vote's own majority rule.

### 3.5 Per-MEP table
`members_t10.parquet` has one row per MEP:
- `country_code`
- `main_group`, `n_groups` (group switchers have `n_groups > 1`)
- `main_national_party`
- `n_votes_listed`, `n_votes_present`, `participation_rate`

---

## 4. Quality checks

Run automatically by `python -m src.preprocessing`. Every value must be 0.

| Check | Result | What it would catch |
|---|---|---|
| Official counts vs counts recomputed from member votes | 0 mismatches out of 6,411 | missing or extra member-vote rows |
| Duplicate vote IDs | 0 | double-counted votes |
| Duplicate (vote, MEP) rows | 0 | an MEP counted twice on one vote |
| Missing group / country / position | 0 / 0 / 0 | unlabelled rows |
| Member votes without a matching vote | 0 | broken joins |

**One field is sometimes empty:** `national_party_id` is missing for 1,017 member votes from 2 MEPs. It is only used for labels, so we leave it empty rather than guess.

**Verdict:** the data is internally consistent. The individual votes add up exactly to the official results for every vote in the term.

---

## 5. Things that look like errors but aren't

| Observation | Explanation |
|---|---|
| 746 MEPs for 720 seats | Replacements during the term: 54 MEPs are listed on only part of the votes |
| 717–719 MEPs listed per vote | Seats temporarily vacant between an MEP leaving and the replacement arriving |
| Roberta Metsola: listed on all votes, cast none | She is President of Parliament, who by convention does not vote |
| MEPs listed on 120–484 votes only | Mostly MEPs who became European Commissioners in late 2024 (e.g. Virkkunen, Hansen, Kubilius, Mînzatu) or took national office |
| Some MEPs have no `main_group` | They cast no votes at all, so no group can be derived from their votes |
| No votes in August | Parliamentary recess |
| More votes REJECTED (3,615) than ADOPTED (2,795) | Most roll-call votes are on amendments, and most amendments fail |

---


## 6. Thresholds and robustness subsets

### 6.1 Thresholds (cut-offs that exclude data from a calculation)

| Threshold | Value | Reason | Sensitivity check |
|---|---|---|---|
| Minimum votes cast per MEP for per-MEP rates | 1,000 (16 MEPs fall below) | Rates from few votes are noise | 500 and 2,000 |
| Minimum participants for a group's per-vote cohesion | 5 | Cohesion of 1–4 people is meaningless | — |
| Time unit for trends | Quarter | Monthly vote counts range from 24 to 591 | — |

### 6.2 Robustness subsets (nothing is excluded from the main analysis)

**All 6,411 votes are always the primary dataset.** Key results are additionally re-run on the subsets below. A result that holds on all votes and on the subsets is robust. A result that changes is reported as a finding in its own right (e.g. The Left is much less cohesive on main votes).

| Subset | Definition | Votes | Why check it |
|---|---|---|---|
| Contested votes | `norm_margin < 0.2` (about 60/40 or closer) | 907 | Lopsided votes make every group look united; close votes are where unity is actually tested |
| Main votes | `is_main == True` | 715 | Final votes on whole texts rather than amendments. `is_main` is a publisher heuristic with false negatives, so it is never used as the primary filter |

---

## 7. Metadata coverage (10th term)

| Link table | Share of votes covered | Use |
|---|---|---|
| OEIL subject | 97.4% | Topic fallback (granular) |
| Amendment author | 88.0% | Not used yet |
| EuroVoc concept | 86.2% | Not used yet |
| Responsible committee | 75.8% | **Main topic label** (about 20 readable categories) |
| Groups required for majority | 36.1% | Validation for RQ3 only |
| Geographic area | 30.5% | Not used |

Votes without a legislative procedure (e.g. votes on the agenda) usually have no topic.