import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from mapper import (
    generate_sql_script,
    suggest_mappings_ai_or_heuristic,
    transform_and_validate,
)
from schema import TARGET_CDP_SCHEMA

load_dotenv()

st.set_page_config(page_title="FanData CDP Schema Mapper", layout="wide")
st.title("FanData CDP Schema Mapper")
st.caption(
    "AI-assisted source-to-schema onboarding tool with human-in-the-loop review and SQL export."
)

with st.sidebar:
    st.header("1. Data Source & Engine")
    uploaded_file = st.file_uploader("Upload raw ticketing/CRM CSV", type=["csv"])
    api_key_input = st.text_input(
        "Anthropic API Key (Optional)",
        type="password",
        help="Leave blank to use the built-in semantic mapping engine.",
    )
    table_name = st.text_input("Target SQL Table Name", value="cdp_fan_transactions")

if uploaded_file is not None:
    raw_df = pd.read_csv(uploaded_file)
    st.info(f"Loaded uploaded file: **{uploaded_file.name}** ({len(raw_df)} rows)")
else:
    raw_df = pd.read_csv("sample_data/messy_ticketing_export.csv")
    st.info("Loaded built-in sample dataset: **messy_ticketing_export.csv** (12 rows)")

st.subheader("2. Raw Source Preview")
st.dataframe(raw_df.head(5), use_container_width=True)

st.subheader("3. Human-in-the-Loop Schema Mapping")
suggestions = suggest_mappings_ai_or_heuristic(raw_df, api_key=api_key_input or None)
target_options = ["UNMAPPED"] + list(TARGET_CDP_SCHEMA.keys())

confirmed_mapping = {}
cols = st.columns(2)
for i, src_col in enumerate(raw_df.columns):
    info = suggestions.get(src_col, {"target_field": "UNMAPPED", "confidence": 0.0, "reasoning": ""})
    default_idx = (
        target_options.index(info["target_field"])
        if info["target_field"] in target_options
        else 0
    )
    with cols[i % 2]:
        selected = st.selectbox(
            f"Source: `{src_col}` (Confidence: {int(info['confidence'] * 100)}%)",
            options=target_options,
            index=default_idx,
            key=f"map_{src_col}",
            help=info["reasoning"],
        )
        confirmed_mapping[src_col] = selected

cleaned_df, warnings = transform_and_validate(raw_df, confirmed_mapping)

st.subheader("4. Data Quality & Validation Warnings")
if warnings:
    st.warning(f"Detected {len(warnings)} data quality issue(s) requiring review before production load:")
    st.dataframe(pd.DataFrame(warnings), use_container_width=True)
else:
    st.success("All rows passed schema and data-quality validation!")

st.subheader("5. Normalized CDP Output & SQL Export")
st.dataframe(cleaned_df, use_container_width=True)

sql_output = generate_sql_script(cleaned_df, table_name=table_name)

dl_col1, dl_col2 = st.columns(2)
with dl_col1:
    st.download_button(
        label="Download Cleaned CSV",
        data=cleaned_df.to_csv(index=False).encode("utf-8"),
        file_name="cleaned_fan_cdp_data.csv",
        mime="text/csv",
    )
with dl_col2:
    st.download_button(
        label="Download SQL Script (.sql)",
        data=sql_output.encode("utf-8"),
        file_name=f"{table_name}.sql",
        mime="text/sql",
    )

with st.expander("Preview Generated SQL DDL & INSERT Statements"):
    st.code(sql_output, language="sql")
