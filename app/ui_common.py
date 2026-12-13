"""Shared Streamlit helpers."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import DEFAULT_DB  # noqa: E402
from dpr.db.store import Store  # noqa: E402

BANNER = "All findings are machine-generated and FOR OFFICER REVIEW."
COLORS = {"Critical": "#b3261e", "Major": "#c75a00", "Minor": "#8a6d00", "Advisory": "#4a5568"}


@st.cache_resource
def get_store() -> Store:
    """One store per Streamlit process."""
    return Store(DEFAULT_DB)


def banner() -> None:
    """Show the review banner."""
    st.warning(BANNER)


def badge(sev: str) -> str:
    """HTML severity badge."""
    return f"<span style='background:{COLORS[sev]};color:#fff;padding:1px 8px;border-radius:4px'>{sev}</span>"
