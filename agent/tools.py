from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent.parent / "claims.db"


def init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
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
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            claim_id TEXT UNIQUE,
            policy_id TEXT,
            claim_date TEXT,
            billed_amount REAL,
            estimated_payout REAL,
            status TEXT,
            reason TEXT
        )
        """
    )
    cur.execute(
        """
        INSERT OR IGNORE INTO policies VALUES
        ('HDFC123', 'Rahul Sharma', 100000, 5000, 30, 1)
        """
    )
    conn.commit()
    conn.close()


def lookup_policy(policy_id: str) -> dict | None:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    row = cur.execute(
        """
        SELECT policy_id, holder_name, sum_insured, deductible, waiting_days, active
        FROM policies
        WHERE policy_id = ?
        """,
        (policy_id,),
    ).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "policy_id": row[0],
        "holder_name": row[1],
        "sum_insured": row[2],
        "deductible": row[3],
        "waiting_days": row[4],
        "active": bool(row[5]),
    }


def check_duplicate_claim(policy_id: str, claim_date: str, billed_amount: float) -> bool:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    row = cur.execute(
        """
        SELECT id FROM claims
        WHERE policy_id = ? AND claim_date = ? AND billed_amount = ?
        """,
        (policy_id, claim_date, billed_amount),
    ).fetchone()
    conn.close()
    return row is not None


def compute_payout_estimate(
    billed_amount: float,
    deductible: float,
    sum_insured: float,
    coverage_ratio: float = 0.8,
) -> float:
    eligible = max(0.0, billed_amount - deductible)
    payout = min(eligible * coverage_ratio, sum_insured)
    return round(payout, 2)


def save_claim(
    claim_id: str,
    policy_id: str,
    claim_date: str,
    billed_amount: float,
    estimated_payout: float,
    status: str,
    reason: str,
) -> None:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO claims
        (claim_id, policy_id, claim_date, billed_amount, estimated_payout, status, reason)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (claim_id, policy_id, claim_date, billed_amount, estimated_payout, status, reason),
    )
    conn.commit()
    conn.close()
