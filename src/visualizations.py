"""Shared plotting style and labels, so every figure in the project looks the same.

Why a separate file: if each notebook sets its own colours, fonts and group order,
the figures in the final story won't match. Changing a style here changes it everywhere.
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt

# Repo root on the import path, so this file also works when run directly.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data_loader import PROJECT_ROOT

FIGURES_DIR = PROJECT_ROOT / "outputs" / "figures"
TABLES_DIR = PROJECT_ROOT / "outputs" / "tables"

# --- Colours ---------------------------------------------------------------
# One main hue for single-series charts; a second hue only when a chart compares two
# series (e.g. "all votes" vs "contested votes"). Text never uses series colours.
MAIN = "#257de0"        # blue: the default mark colour
SECOND = "#f47230"      # orange: the comparison series
TEXT = "#191919"        # primary text
TEXT_MUTED = "#666666"  # axis labels, notes
GRID = "#e6e6e6"        # recessive gridlines

# --- Political groups --------------------------------------------------------
# Codes as used in the dataset -> readable short labels for charts.
GROUP_LABELS = {
    "GUE_NGL": "The Left",
    "GREEN_EFA": "Greens/EFA",
    "SD": "S&D",
    "RENEW": "Renew",
    "EPP": "EPP",
    "ECR": "ECR",
    "PFE": "PfE",
    "ESN": "ESN",
    "NI": "Non-attached",
}
# Rough left-to-right seating order in Parliament. Using a fixed order (instead of
# sorting by value) is useful when comparing several charts side by side.
GROUP_ORDER_LEFT_RIGHT = list(GROUP_LABELS)
# NI is not a political group (just MEPs without one), so group comparisons exclude it.
POLITICAL_GROUPS = [g for g in GROUP_ORDER_LEFT_RIGHT if g != "NI"]


def set_style() -> None:
    """Apply the project-wide matplotlib style. Call once at the top of each notebook."""
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "savefig.dpi": 200,
            "savefig.bbox": "tight",
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.labelcolor": TEXT_MUTED,
            "axes.edgecolor": GRID,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "xtick.color": TEXT_MUTED,
            "ytick.color": TEXT_MUTED,
            "text.color": TEXT,
            "legend.frameon": False,
        }
    )


def save_figure(fig, name: str) -> Path:
    """Save to outputs/figures/<name>.png and return the path."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / f"{name}.png"
    fig.savefig(path)
    return path


def label(group_code: str) -> str:
    """Readable label for a group code (falls back to the code itself)."""
    return GROUP_LABELS.get(group_code, group_code)