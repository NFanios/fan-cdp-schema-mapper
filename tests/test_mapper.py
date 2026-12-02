import pandas as pd
from mapper import (
    generate_sql_script,
    normalize_bool,
    normalize_currency,
    normalize_date,
    suggest_mappings_ai_or_heuristic,
    transform_and_validate,
)


def test_heuristic_schema_mapping():
    df = pd.read_csv("sample_data/messy_ticketing_export.csv")
    suggestions = suggest_mappings_ai_or_heuristic(df, api_key=None)
    assert suggestions["Supporter_No"]["target_field"] == "fan_id"
    assert suggestions["E-Mail Address"]["target_field"] == "email"
    assert suggestions["GameDay"]["target_field"] == "match_date"
    assert suggestions["AmountPaid"]["target_field"] == "total_spend_sek"


def test_normalizers():
    assert normalize_date("12/09/2026") == ("2026-09-12", None)
    assert normalize_currency("2450.00 SEK") == (2450.0, None)
    assert normalize_currency("-150.00 SEK")[1] is not None
    assert normalize_bool("Yes") == (True, None)
    assert normalize_bool("0") == (False, None)


def test_transform_flags_bad_records():
    df = pd.read_csv("sample_data/messy_ticketing_export.csv")
    suggestions = suggest_mappings_ai_or_heuristic(df, api_key=None)
    mapping = {k: v["target_field"] for k, v in suggestions.items()}
    cleaned_df, warnings = transform_and_validate(df, mapping)

    assert len(cleaned_df) == 12
    issues = [w["issue"] for w in warnings]
    assert any("Invalid email format" in issue for issue in issues)
    assert any("Negative spend detected" in issue for issue in issues)


def test_sql_generation():
    df = pd.read_csv("sample_data/messy_ticketing_export.csv").head(2)
    suggestions = suggest_mappings_ai_or_heuristic(df, api_key=None)
    mapping = {k: v["target_field"] for k, v in suggestions.items()}
    cleaned_df, _ = transform_and_validate(df, mapping)
    sql = generate_sql_script(cleaned_df, table_name="test_fans")

    assert "CREATE TABLE IF NOT EXISTS test_fans" in sql
    assert "INSERT INTO test_fans" in sql
