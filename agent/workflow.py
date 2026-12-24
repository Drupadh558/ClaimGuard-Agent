import inspect
import os
import sqlite3
from pathlib import Path
from google import genai

from agent.rag import retrieve_policy_clauses
import agent.tools as tools

DB_PATH = Path(__file__).resolve().parent.parent / "claims.db"


def _init_db_compat() -> None:
    if hasattr(tools, "init_db"):
        tools.init_db()
        return

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policies (
                policy_id TEXT PRIMARY KEY,
                holder_name TEXT,
                sum_insured REAL,
                deductible REAL,
                waiting_days INTEGER,
                active INTEGER
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS claims (
                claim_id TEXT PRIMARY KEY,
                policy_id TEXT,
                claim_date TEXT,
                billed_amount REAL,
                estimated_payout REAL,
                status TEXT,
                reason TEXT
            )
            """
        )
        conn.commit()


def _get_policy_compat(policy_id: str) -> dict | None:
    for fn_name in ("get_policy", "fetch_policy", "lookup_policy", "load_policy"):
        fn = getattr(tools, fn_name, None)
        if callable(fn):
            res = fn(policy_id)
            if isinstance(res, dict):
                return res

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM policies WHERE UPPER(policy_id) = UPPER(?)",
            (policy_id,),
        ).fetchone()
        return dict(row) if row else None


def _check_duplicate_compat(policy_id: str, claim_date: str, billed_amount: float) -> bool:
    for fn_name in ("check_duplicate_claim", "is_duplicate_claim", "check_duplicate"):
        fn = getattr(tools, fn_name, None)
        if callable(fn):
            return bool(fn(policy_id, claim_date, billed_amount))

    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT 1 FROM claims
            WHERE UPPER(policy_id) = UPPER(?)
              AND claim_date = ?
              AND ABS(billed_amount - ?) < 0.01
            LIMIT 1
            """,
            (policy_id, claim_date, billed_amount),
        ).fetchone()
        return row is not None


def _calculate_payout_compat(billed_amount: float, policy: dict) -> float:
    for fn_name in ("calculate_payout", "estimate_payout", "compute_payout"):
        fn = getattr(tools, fn_name, None)
        if callable(fn):
            return float(fn(billed_amount, policy))

    deductible = float(policy.get("deductible") or 0)
    sum_insured = float(policy.get("sum_insured") or billed_amount)
    eligible = max(0.0, min(float(billed_amount), sum_insured) - deductible)
    return round(eligible * 0.8, 2)


def _save_claim_compat(
    claim_id: str,
    policy_id: str,
    claim_date: str,
    billed_amount: float,
    estimated_payout: float,
    status: str,
    reason: str,
) -> None:
    fn = getattr(tools, "save_claim", None)
    if callable(fn):
        params = list(inspect.signature(fn).parameters.keys())
        if len(params) >= 7:
            fn(claim_id, policy_id, claim_date, billed_amount, estimated_payout, status, reason)
            return
        if len(params) == 6:
            fn(claim_id, policy_id, claim_date, billed_amount, status, reason)
            return
        if len(params) == 5:
            fn(claim_id, policy_id, claim_date, billed_amount, status)
            return

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO claims
            (claim_id, policy_id, claim_date, billed_amount, estimated_payout, status, reason)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (claim_id, policy_id, claim_date, billed_amount, estimated_payout, status, reason),
        )
        conn.commit()


def _generate_gemini_summary(
    policy: dict,
    claim_date: str,
    billed_amount: float,
    estimated_payout: float,
    duplicate_flag: bool,
    status: str,
    reason: str,
    citations: list[dict],
) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "GEMINI_API_KEY missing in .env; showing rule-based triage only."

    citation_lines = "\n".join(
        f"- {c.get('source')} (p.{c.get('page')}): {c.get('excerpt')}"
        for c in citations
    ) or "None"

    prompt = (
        "You are an insurance claims officer assistant. Write a clear, 3-sentence "
        "summary in simple English using ONLY these facts.\n"
        f"Policy: {policy.get('policy_id')} ({policy.get('holder_name')}), "
        f"Sum Insured: {policy.get('sum_insured')}, Deductible: {policy.get('deductible')}, "
        f"Waiting Days: {policy.get('waiting_days')}\n"
        f"Claim Date: {claim_date}, Billed: {billed_amount}, Estimated Payout: {estimated_payout}\n"
        f"Duplicate: {duplicate_flag}, Status: {status}, Reason: {reason}\n"
        f"Policy Citations:\n{citation_lines}"
    )

    preferred = os.getenv("GEMINI_MODEL", "").strip()
    candidates = [
        m
        for m in [
            preferred,
            "gemini-3.8-flash",
            "gemini-3.5-flash-lite",
            "gemini-2.5-flash-lite",
        ]
        if m
    ]

    client = genai.Client(api_key=api_key)
    last_error = None
    for model_name in candidates:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            text = (response.text or "").strip()
            if text:
                return text
        except Exception as exc:
            last_error = exc

    return f"Gemini summary failed: {last_error}"


def run_claim_agent(
    claim_id: str,
    policy_id: str,
    claim_date: str,
    billed_amount: float,
    raw_text: str = "",
) -> dict:
    _init_db_compat()
    policy = _get_policy_compat(policy_id)

    if not policy:
        return {
            "claim_id": claim_id,
            "error": f"Policy {policy_id} not found.",
            "status": "REJECTED",
            "citations": [],
            "ai_summary": f"Policy {policy_id} does not exist in claims.db.",
        }

    duplicate_flag = _check_duplicate_compat(policy_id, claim_date, billed_amount)
    estimated_payout = _calculate_payout_compat(billed_amount, policy)

    if not policy.get("active", True):
        status = "REJECTED"
        reason = "Policy is inactive."
    elif duplicate_flag:
        status = "PENDING_OFFICER_REVIEW"
        reason = "Duplicate claim detected; requires human officer check."
    elif billed_amount > float(policy["sum_insured"]):
        status = "PENDING_OFFICER_REVIEW"
        reason = "Billed amount exceeds sum insured."
    else:
        status = "AUTO_APPROVED_CANDIDATE"
        reason = "Eligible under policy rules; verify before final payout."

    _save_claim_compat(
        claim_id=claim_id,
        policy_id=policy_id,
        claim_date=claim_date,
        billed_amount=billed_amount,
        estimated_payout=estimated_payout,
        status=status,
        reason=reason,
    )

    query = f"{policy_id} deductible waiting period co-payment {raw_text[:200]}"
    citations = retrieve_policy_clauses(query=query, top_k=2)

    ai_summary = _generate_gemini_summary(
        policy=policy,
        claim_date=claim_date,
        billed_amount=billed_amount,
        estimated_payout=estimated_payout,
        duplicate_flag=duplicate_flag,
        status=status,
        reason=reason,
        citations=citations,
    )

    return {
        "claim_id": claim_id,
        "policy": policy,
        "duplicate_flag": duplicate_flag,
        "estimated_payout": estimated_payout,
        "status": status,
        "reason": reason,
        "citations": citations,
        "ai_summary": ai_summary,
    }
