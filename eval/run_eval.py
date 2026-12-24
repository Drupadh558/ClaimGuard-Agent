from agent.workflow import run_claim_agent

samples = [
    {"policy_id": "HDFC123", "claim_date": "2026-12-15", "billed_amount": 25000},
    {"policy_id": "HDFC123", "claim_date": "2026-12-16", "billed_amount": 75000},
    {"policy_id": "INVALID999", "claim_date": "2026-12-17", "billed_amount": 15000},
]

for sample in samples:
    result = run_claim_agent(sample)
    print(
        sample["policy_id"],
        "->",
        result["status"],
        "| payout:",
        result["estimated_payout"],
        "| reason:",
        result["reason"],
    )
