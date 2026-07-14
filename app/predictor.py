"""
Prediction engine for the College Predictor Portal (medical / NEET dataset).

Data schema (All_Medical_College_Last_Cutoff.xlsx):
    College Code | College Name | College Status | Degree |
    Quota-Gender | NEET Score | AIR | SML | Category

- Quota-Gender encodes closing category + gender, e.g. "OPEN-M", "OBC-F".
- NEET Score  : closing NEET marks for that seat (higher = better).
- AIR         : closing All India Rank (lower = better).
- SML         : closing State Merit List rank (lower = better).
- Category    : detailed closing category string (informational).

The engine is deliberately dependency-light (pandas only) so it deploys
anywhere. The dataframe is loaded once and cached in memory.
"""

from __future__ import annotations

import os
import threading
from functools import lru_cache
from typing import Optional

import pandas as pd

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
DEFAULT_FILE = os.environ.get("CUTOFF_FILE", "All_Medical_College_Last_Cutoff.xlsx")

_lock = threading.Lock()
_df_cache: Optional[pd.DataFrame] = None

# Valid ranges used to drop dirty rows (dataset contains junk like NEET Score = -34334)
MAX_NEET = 720
MIN_NEET = 1

# Categories present in the Quota-Gender column
CATEGORIES = ["OPEN", "OBC", "SEBC", "EWS", "VJA", "NTB", "NTC", "NTD", "SC", "ST", "D1", "D2", "D3"]
GENDERS = ["M", "F"]


def data_path() -> str:
    return os.path.abspath(os.path.join(DATA_DIR, DEFAULT_FILE))


def load_data(force: bool = False) -> pd.DataFrame:
    """Load and clean the cutoff workbook once, then cache it in memory."""
    global _df_cache
    with _lock:
        if _df_cache is not None and not force:
            return _df_cache

        df = pd.read_excel(data_path())
        df.columns = [str(c).strip() for c in df.columns]

        # Split Quota-Gender -> (cat, gender)
        qg = df["Quota-Gender"].astype(str).str.rsplit("-", n=1, expand=True)
        df["cat"] = qg[0].str.upper().str.strip()
        df["gender"] = qg[1].str.upper().str.strip()

        # Numeric coercion
        for col in ["NEET Score", "AIR", "SML", "College Code"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # Drop rows with no usable cutoff signal at all
        df = df[df["NEET Score"].notna() | df["AIR"].notna() | df["SML"].notna()].copy()

        # Clamp obviously-dirty NEET scores
        df.loc[(df["NEET Score"] < MIN_NEET) | (df["NEET Score"] > MAX_NEET), "NEET Score"] = pd.NA

        df["College Status"] = df["College Status"].astype(str).str.strip()
        df["Degree"] = df["Degree"].astype(str).str.strip()

        _df_cache = df.reset_index(drop=True)
        return _df_cache


@lru_cache(maxsize=1)
def facets() -> dict:
    """Return dropdown option lists derived from the real data."""
    df = load_data()
    return {
        "categories": CATEGORIES,
        "genders": GENDERS,
        "degrees": sorted([d for d in df["Degree"].dropna().unique() if d and d != "Unknown"]),
        "statuses": sorted([s for s in df["College Status"].dropna().unique() if s and s != "Unknown"]),
        "modes": ["score", "air", "sml"],
    }


def dataset_stats() -> dict:
    df = load_data()
    return {
        "rows": int(len(df)),
        "colleges": int(df["College Code"].nunique()),
        "degrees": int(df["Degree"].nunique()),
        "file": DEFAULT_FILE,
    }


def _classify(margin: float, safe_margin: float, dream_buffer: float, mode: str) -> Optional[str]:
    """
    margin is defined as (advantage in the user's favour):
      score mode: user_score - cutoff_score   (positive = above cutoff = better)
      rank  mode: cutoff_rank - user_rank      (positive = better rank than cutoff)
    Returns Safe / Target / Dream, or None if out of the shown window.
    """
    if margin >= safe_margin:
        return "Safe"
    if margin >= 0:
        return "Target"
    if margin >= -dream_buffer:
        return "Dream"
    return None


def predict(
    mode: str,
    value: float,
    category: str,
    gender: str,
    degrees: Optional[list[str]] = None,
    statuses: Optional[list[str]] = None,
    include_open: bool = True,
    safe_margin: float = 25.0,
    dream_buffer: float = 15.0,
    max_results: int = 500,
) -> list[dict]:
    """
    Core prediction. Returns a list of result rows sorted best-chance first.

    mode     : 'score' (NEET marks), 'air' (All India Rank), 'sml' (State Merit List)
    value    : the user's score or rank
    category : one of CATEGORIES
    gender   : 'M' or 'F'
    """
    df = load_data()
    mode = (mode or "score").lower()
    category = (category or "OPEN").upper().strip()
    gender = (gender or "M").upper().strip()

    cats = {category}
    if include_open:
        cats.add("OPEN")

    sub = df[(df["cat"].isin(cats)) & (df["gender"] == gender)].copy()

    if degrees:
        sub = sub[sub["Degree"].isin(degrees)]
    if statuses:
        sub = sub[sub["College Status"].isin(statuses)]

    col_map = {"score": "NEET Score", "air": "AIR", "sml": "SML"}
    cut_col = col_map.get(mode, "NEET Score")
    higher_is_better = mode == "score"

    sub = sub[sub[cut_col].notna()].copy()
    if sub.empty:
        return []

    if higher_is_better:
        sub["margin"] = value - sub[cut_col]
    else:
        sub["margin"] = sub[cut_col] - value

    sub["chance"] = sub["margin"].apply(lambda m: _classify(m, safe_margin, dream_buffer, mode))
    sub = sub[sub["chance"].notna()].copy()
    if sub.empty:
        return []

    # Best chance first: Safe > Target > Dream, then closest cutoff to the user
    order = {"Safe": 0, "Target": 1, "Dream": 2}
    sub["rank_key"] = sub["chance"].map(order)
    sub = sub.sort_values(["rank_key", "margin"], ascending=[True, False]).head(max_results)

    results = []
    for i, d in enumerate(sub.to_dict("records"), start=1):
        results.append({
            "sr": i,
            "college_code": None if pd.isna(d["College Code"]) else int(d["College Code"]),
            "college_name": d["College Name"],
            "status": d["College Status"],
            "degree": d["Degree"],
            "seat_category": d["Quota-Gender"],
            "closing_category": None if pd.isna(d["Category"]) else str(d["Category"]),
            "cutoff_score": None if pd.isna(d["NEET Score"]) else float(d["NEET Score"]),
            "cutoff_air": None if pd.isna(d["AIR"]) else int(d["AIR"]),
            "cutoff_sml": None if pd.isna(d["SML"]) else int(d["SML"]),
            "margin": round(float(d["margin"]), 1),
            "chance": d["chance"],
        })
    return results
