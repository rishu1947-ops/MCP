"""Redirect notice — main chat lives on the app entrypoint."""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="Synapse — Intelligence", page_icon="🧠")
st.title("🧠 Intelligence")
st.info("The main chat interface is on the **Synapse** home page — use the sidebar to navigate there.")
