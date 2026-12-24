# ClaimGuard Agent

Local prototype for insurance claims triage built with Python, Streamlit, `pypdf`, `python-dotenv`, `google-genai`, and SQLite.

## What It Does
- Extracts claim fields (policy ID, date, billed amount) from PDF or text bills (`agent/ocr.py`).
- Retrieves relevant policy clauses from local PDFs under `data/policies/` (`agent/rag.py`).
- Verifies policies, checks duplicate claims, computes deterministic payout estimates, and stores records in `claims.db` (`agent/tools.py`).
- Orchestrates triage decisions and human-in-the-loop review states (`agent/workflow.py`).
- Provides a Streamlit UI (`app.py`) and batch sample evaluation (`eval/run_eval.py`).

## Quick Start (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m eval.run_eval
streamlit run app.py
