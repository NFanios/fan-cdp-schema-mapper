# FanData CDP Schema Mapper

An AI-assisted customer onboarding prototype designed for sports Customer Data Platforms (CDPs). It automates mapping messy club ticketing and CRM exports into a standardized fan schema, enforces data-quality validation with human-in-the-loop review, and generates production-ready SQL scripts.

## Key Features
- **AI & Semantic Column Mapping:** Maps inconsistent source headers (e.g., `Supporter_No`, `GameDay`, `AmountPaid`) to target CDP attributes with confidence scores and reasoning (supports Anthropic Claude API or built-in offline semantic engine).
- **Human-in-the-Loop Review:** Interactive Streamlit UI allowing Customer Engineers to inspect and override field mappings before ingestion.
- **Automated Normalization & QA:** Standardizes ISO dates (`YYYY-MM-DD`), strips currency labels (`SEK`, `kr`), normalizes boolean consent flags, and flags invalid emails or negative spend anomalies.
- **SQL & CSV Export:** Generates clean CSV files alongside `CREATE TABLE` and `INSERT` SQL scripts.

## Quickstart
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
streamlit run app.py
```
