import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Tuple

import pandas as pd
from schema import TARGET_CDP_SCHEMA

KEYWORD_SYNONYMS: Dict[str, List[str]] = {
    "fan_id": ["fan", "supporter", "member", "customer", "id", "user_id"],
    "email": ["email", "e-mail", "mail"],
    "full_name": ["name", "buyer", "customer_name", "supporter_name"],
    "ticket_tier": ["tier", "seat", "category", "stand", "section", "package"],
    "match_date": ["date", "gameday", "match", "event_date", "game_date"],
    "total_spend_sek": ["amount", "spend", "price", "paid", "total", "revenue"],
    "opt_in_marketing": ["consent", "opt_in", "optin", "newsletter", "marketing"],
}


def suggest_mappings_ai_or_heuristic(
    df: pd.DataFrame, api_key: str | None = None
) -> Dict[str, Dict[str, Any]]:
    """
    Maps source CSV columns to TARGET_CDP_SCHEMA.
    Uses Claude (Anthropic API) if an API key is provided; otherwise uses
    a deterministic semantic keyword engine so offline demos work seamlessly.
    """
    key = api_key or os.getenv("ANTHROPIC_API_KEY")
    if key:
        try:
            return _suggest_with_claude(df, key)
        except Exception:
            pass

    return _suggest_with_heuristics(df)


def _suggest_with_claude(df: pd.DataFrame, api_key: str) -> Dict[str, Dict[str, Any]]:
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    sample_rows = df.head(3).to_dict(orient="records")
    schema_desc = {
        k: f"{v.sql_type} - {v.description}" for k, v in TARGET_CDP_SCHEMA.items()
    }

    prompt = f"""You are a Customer Engineer mapping a sports organization's raw CSV export to a standard Fan CDP schema.
Target Schema:
{json.dumps(schema_desc, indent=2)}

Source Columns: {list(df.columns)}
Sample Rows: {json.dumps(sample_rows, default=str)}

Return ONLY valid JSON mapping each source column to an object with:
- "target_field": one of {list(TARGET_CDP_SCHEMA.keys())} or "UNMAPPED"
- "confidence": float between 0.0 and 1.0
- "reasoning": short 1-sentence explanation
"""
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    raw_text = response.content[0].text.strip()
    if raw_text.startswith("```"):
        raw_text = re.sub(r"^```(?:json)?|```$", "", raw_text, flags=re.MULTILINE).strip()
    return json.loads(raw_text)


def _suggest_with_heuristics(df: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
    suggestions: Dict[str, Dict[str, Any]] = {}
    used_targets = set()

    for col in df.columns:
        normalized = re.sub(r"[^a-z0-9]+", "_", col.lower()).strip("_")
        best_target = "UNMAPPED"
        best_score = 0.0
        reason = "No matching CDP attribute found."

        for target, keywords in KEYWORD_SYNONYMS.items():
            if target in used_targets:
                continue
            for kw in keywords:
                if kw == normalized:
                    score = 0.98
                elif kw in normalized:
                    score = 0.88
                else:
                    continue

                if score > best_score:
                    best_score = score
                    best_target = target
                    reason = f"Matched header token '{kw}' to CDP field '{target}'."

        if best_target != "UNMAPPED":
            used_targets.add(best_target)

        suggestions[col] = {
            "target_field": best_target,
            "confidence": round(best_score, 2),
            "reasoning": reason,
        }

    return suggestions


def normalize_date(val: Any) -> Tuple[str | None, str | None]:
    if pd.isna(val) or str(val).strip() == "":
        return None, "Missing match date"
    text = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d"), None
        except ValueError:
            continue
    return None, f"Unrecognized date format: '{text}'"


def normalize_currency(val: Any) -> Tuple[float | None, str | None]:
    if pd.isna(val) or str(val).strip() == "":
        return None, "Missing spend amount"
    cleaned = re.sub(r"(?i)\b(sek|kr|eur|usd)\b", "", str(val))
    cleaned = cleaned.replace(",", ".").replace(" ", "").strip()
    try:
        amount = round(float(cleaned), 2)
        if amount < 0:
            return amount, f"Negative spend detected ({amount} SEK)"
        return amount, None
    except ValueError:
        return None, f"Invalid numeric amount: '{val}'"


def normalize_bool(val: Any) -> Tuple[bool, str | None]:
    if pd.isna(val):
        return False, "Missing consent value (defaulted to False)"
    text = str(val).strip().lower()
    if text in {"1", "true", "yes", "y", "ja"}:
        return True, None
    if text in {"0", "false", "no", "n", "nej"}:
        return False, None
    return False, f"Ambiguous consent flag '{val}' (defaulted to False)"


def validate_email(val: Any) -> Tuple[str, str | None]:
    email = str(val).strip().lower() if not pd.isna(val) else ""
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return email, f"Invalid email format: '{email}'"
    return email, None


def transform_and_validate(
    df: pd.DataFrame, column_mapping: Dict[str, str]
) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """
    Applies confirmed column mappings, normalizes types, and collects row-level
    validation warnings for human-in-the-loop review.
    """
    reverse_map = {
        target: source
        for source, target in column_mapping.items()
        if target in TARGET_CDP_SCHEMA
    }

    cleaned_rows = []
    warnings = []

    for idx, row in df.iterrows():
        row_num = idx + 1
        record: Dict[str, Any] = {}

        # fan_id
        fan_src = reverse_map.get("fan_id")
        fan_id = str(row[fan_src]).strip() if fan_src and not pd.isna(row[fan_src]) else ""
        if not fan_id:
            warnings.append({"row": row_num, "field": "fan_id", "issue": "Missing fan_id"})
        record["fan_id"] = fan_id

        # email
        email_src = reverse_map.get("email")
        email_val, email_err = validate_email(row[email_src] if email_src else "")
        if email_err:
            warnings.append({"row": row_num, "field": "email", "issue": email_err})
        record["email"] = email_val

        # full_name
        name_src = reverse_map.get("full_name")
        record["full_name"] = (
            str(row[name_src]).strip() if name_src and not pd.isna(row[name_src]) else ""
        )

        # ticket_tier
        tier_src = reverse_map.get("ticket_tier")
        record["ticket_tier"] = (
            str(row[tier_src]).strip() if tier_src and not pd.isna(row[tier_src]) else "General"
        )

        # match_date
        date_src = reverse_map.get("match_date")
        norm_date, date_err = normalize_date(row[date_src] if date_src else None)
        if date_err:
            warnings.append({"row": row_num, "field": "match_date", "issue": date_err})
        record["match_date"] = norm_date

        # total_spend_sek
        spend_src = reverse_map.get("total_spend_sek")
        norm_spend, spend_err = normalize_currency(row[spend_src] if spend_src else None)
        if spend_err:
            warnings.append({"row": row_num, "field": "total_spend_sek", "issue": spend_err})
        record["total_spend_sek"] = norm_spend

        # opt_in_marketing
        opt_src = reverse_map.get("opt_in_marketing")
        norm_opt, opt_err = normalize_bool(row[opt_src] if opt_src else None)
        if opt_err:
            warnings.append({"row": row_num, "field": "opt_in_marketing", "issue": opt_err})
        record["opt_in_marketing"] = norm_opt

        cleaned_rows.append(record)

    return pd.DataFrame(cleaned_rows), warnings


def generate_sql_script(cleaned_df: pd.DataFrame, table_name: str = "cdp_fan_transactions") -> str:
    cols_ddl = [f"    {name} {field.sql_type}" for name, field in TARGET_CDP_SCHEMA.items()]
    ddl = f"CREATE TABLE IF NOT EXISTS {table_name} (\n" + ",\n".join(cols_ddl) + "\n);\n\n"

    inserts = []
    for _, r in cleaned_df.iterrows():
        fan_id = str(r["fan_id"]).replace("'", "''")
        email = str(r["email"]).replace("'", "''")
        full_name = str(r["full_name"]).replace("'", "''")
        tier = str(r["ticket_tier"]).replace("'", "''")
        m_date = f"'{r['match_date']}'" if r["match_date"] else "NULL"
        spend = f"{r['total_spend_sek']:.2f}" if pd.notna(r["total_spend_sek"]) else "NULL"
        opt_in = 1 if r["opt_in_marketing"] else 0

        inserts.append(
            f"INSERT INTO {table_name} (fan_id, email, full_name, ticket_tier, match_date, total_spend_sek, opt_in_marketing) "
            f"VALUES ('{fan_id}', '{email}', '{full_name}', '{tier}', {m_date}, {spend}, {opt_in});"
        )

    return ddl + "\n".join(inserts) + "\n"
