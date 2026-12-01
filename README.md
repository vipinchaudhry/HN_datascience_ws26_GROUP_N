# Beyond Party Lines: Uncovering the Patterns Behind European Parliament Voting Behaviour

## Project overview

This project investigates patterns in European Parliament roll-call voting using data from [HowTheyVote.eu](https://howtheyvote.eu/).

We examine how voting behaviour relates to political group affiliation and nationality, how cohesive political groups are internally, and which parliamentary decisions produce the greatest divisions.

The analysis focuses initially on the European Parliament's 10th parliamentary term. We use a pinned dataset release to make the analysis reproducible.

## Research questions

**RQ1 — Internal group disagreement**

Which political groups show the greatest differences in voting behaviour among their own members?

We investigate group cohesion and dissent by measuring how frequently members agree with their group's majority position and how often they vote against it.

**RQ2 — Political group versus nationality**

Do politicians vote more similarly to members of their political group or to politicians from their own country?

We compare voting similarity between Members of the European Parliament (MEPs) based on political group membership and nationality. We also investigate whether voting patterns form clusters that correspond to these affiliations.

**RQ3 — Divisive parliamentary decisions**

Which parliamentary decisions were most divisive, and how did political groups split on them?

We identify closely contested votes and examine how members of different political groups voted on those decisions.

## Dataset

The project uses the HowTheyVote.eu roll-call voting dataset.

- **Pinned release:** 2026-11-01
- **Snapshot timestamp:** 2026-11-01 21:47:31 UTC
- **Initial analysis scope:** 10th parliamentary term
- **Main voting data:** `member_votes.csv`
- **Dataset documentation:** [`docs/Tables_Explanation.md`](docs/Tables_Explanation.md)

The dataset is experimental. We therefore use the pinned release rather than automatically retrieving the latest data during analysis.

The raw CSV files are stored locally in `data/raw/` and are not committed to Git because of their size.

## Methodology

The project combines descriptive statistics, pairwise voting similarity, network analysis, graph clustering, and visual exploration.

### RQ1 — Group cohesion and dissent

We compare each member's voting position with the majority position of their political group for each vote.

Planned measures include:

- Group majority agreement or cohesion.
- Member dissent or defection rates.
- Proportions that allow comparisons between groups of different sizes.
- Entropy, where useful, to describe how distributed voting positions are within a group.

`DID_NOT_VOTE` is treated as absence rather than a voting position and is excluded from voting-position agreement calculations. `ABSTENTION` is treated as a valid voting position.

Cases where a group has no unique majority position will be flagged rather than assigned an arbitrary majority.

### RQ2 — Political group and nationality

We calculate pairwise voting similarity between MEPs using votes in which both members participated.

Similarity is the proportion of shared participating votes on which two members selected the same position (`FOR`, `AGAINST`, or `ABSTENTION`).

We then:

- Construct a weighted, undirected MEP similarity network.
- Compare average similarity within and between political groups and countries.
- Use block-level comparisons to examine the relationship between affiliations and voting similarity.
- Explore graph clustering and compare detected clusters with official political group and country labels.

We will define a minimum number of shared votes for pairwise comparisons and examine how sensitive the results are to that threshold.

### RQ3 — Divisive decisions

We identify contested votes using the difference between the numbers of `FOR` and `AGAINST` votes.

The analysis will consider:

- Absolute voting margin.
- Normalised voting margin.
- Participation thresholds.
- The distribution of `FOR`, `AGAINST`, and `ABSTENTION` positions.
- Political group voting distributions on the most contested decisions.

Abstentions will be displayed separately rather than treated as either support or opposition.

The dataset's `is_main` field is a publisher-provided heuristic and may contain false negatives. We will use all relevant votes as the primary dataset and compare results with a main-votes-only analysis as a sensitivity check.

Further methodological details and analytical decisions are documented in [`docs/methodology.md`](docs/methodology.md).

## Repository structure

```text
HN_datascience_ws26_GROUP_N/
│
├── data/
│   ├── raw/                  # Original HowTheyVote dataset
│   └── processed/            # Cleaned and transformed data
│
├── docs/
│   ├── methodology_RQ1.md
│   ├── methodology_RQ2.md  # to be added
│   ├── methodology_RQ2.md  # to be added
│   └── Tables_Explanation.md
│
├── notebooks/
│   ├── data_exploration.ipynb
│   ├── research_question_1.ipynb
│   ├── research_question_2.ipynb
│   └── research_question_3.ipynb
│
├── outputs/
│   ├── figures/
│   └── tables/
│
│
├── src/
│   ├── tests/
│   ├── __init__.py
│   ├── data_loader.py
│   ├── preprocessing.py
│   ├── cohesion.py
│   ├── similarity.py
│   ├── divisiveness.py
│   └── visualizations.py
│
│
├── story/                    # Final visual data story
│
│
├── .gitignore
├── LICENSE
├── README.md
└── requirements.txt
```

Some folders and files will be created as the implementation progresses.

## Setup

The project uses Python 3.11.

### 1. Clone the repository

```bash
git clone https://github.com/vipinchaudhry/HN_datascience_ws26_GROUP_N.git
cd HN_datascience_ws26_GROUP_N
```

### 2. Create and activate a virtual environment

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add the dataset

Place the extracted HowTheyVote.eu CSV files in:

```text
data/raw/
```

Use the pinned `2026-11-01` release. Do not substitute a newer release without documenting and reviewing the change.

### 5. Start JupyterLab

```bash
jupyter lab
```

Run the notebooks in numerical order, beginning with data exploration.

## Reproducibility and data handling

- Use the pinned dataset release for the primary analysis.
- Keep original dataset files in `data/raw/`.
- Store generated or transformed data in `data/processed/`.
- Do not manually edit the original CSV files.
- Keep analysis code and reusable functions in the repository.
- Document changes to data filters, thresholds, or analytical assumptions.

## Limitations

Voting similarity does not necessarily imply political alliance, cooperation, or shared motivation. Likewise, observed associations between nationality, political group membership, and voting behaviour do not establish causality.

Results may also be affected by missing participation, changes in political group membership, the number of votes shared by two MEPs, and limitations in the dataset's metadata.

These limitations will be considered when interpreting the findings.

## Data source and licensing

The voting data is provided by [HowTheyVote.eu](https://howtheyvote.eu/) and is distributed under the Open Database License (ODbL) 1.0. Appropriate attribution and compliance with the dataset licence are required.

The project's source code is licensed under the MIT License. See [`LICENSE`](LICENSE) for details.

## Team

- Vipin Chaudhry
- Kabir Ahmed
- Anusha Reddy Mareddy

TUM Campus Heilbronn — Data Science project, Winter Semester 2026