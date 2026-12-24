import os
import tempfile
import uuid
import streamlit as st
from dotenv import load_dotenv

from agent.ocr import extract_claim_fields
from agent.workflow import run_claim_agent

load_dotenv()

st.set_page_config(page_title="ClaimGuard Agent", layout="wide")
st.title("ClaimGuard Agent — Insurance Claims Triage")

uploaded_file = st.file_uploader(
    "Upload claim PDF or text bill",
    type=["pdf", "txt"],
)

col1, col2, col3 = st.columns(3)
with col1:
    policy_id = st.text_input("Policy ID", value="HDFC123")
with col2:
    claim_date = st.text_input("Claim Date", value="2026-12-18")
with col3:
    billed_amount = st.number_input(
        "Billed Amount (INR)",
        min_value=0.0,
        value=38500.0,
        step=500.0,
    )

if "extracted_data" not in st.session_state:
    st.session_state.extracted_data = None
if "claim_result" not in st.session_state:
    st.session_state.claim_result = None

if st.button("Extract from File"):
    if uploaded_file is None:
        st.warning("Please upload a claim PDF or text file first.")
    else:
        suffix = os.path.splitext(uploaded_file.name)[1] or ".pdf"
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(uploaded_file.getvalue())
                tmp.flush()
                tmp_path = tmp.name

            extracted = extract_claim_fields(tmp_path)
            st.session_state.extracted_data = extracted

            if extracted.get("policy_id"):
                policy_id = extracted["policy_id"]
            if extracted.get("claim_date"):
                claim_date = extracted["claim_date"]
            if extracted.get("billed_amount"):
                billed_amount = float(extracted["billed_amount"])
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

if st.session_state.extracted_data is not None:
    st.json(st.session_state.extracted_data)

if st.button("Run ClaimGuard Agent"):
    extracted_data = st.session_state.extracted_data or {}
    raw_text = extracted_data.get("raw_text", "")
    claim_id = f"CLM-{uuid.uuid4().hex[:6].upper()}"

    result = run_claim_agent(
        claim_id=claim_id,
        policy_id=policy_id.strip(),
        claim_date=claim_date.strip(),
        billed_amount=float(billed_amount),
        raw_text=raw_text,
    )
    st.session_state.claim_result = result

result = st.session_state.claim_result
if result is not None:
    st.json(result)

    if result.get("ai_summary"):
        st.subheader("Gemini Officer Summary")
        st.info(result["ai_summary"])

    st.subheader("Officer Decision (Human-in-the-Loop)")
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("Approve Claim"):
            st.success(f"Claim {result.get('claim_id')} marked as APPROVED.")
    with b2:
        if st.button("Hold for Review"):
            st.warning(f"Claim {result.get('claim_id')} kept on HOLD.")
    with b3:
        if st.button("Request More Info"):
            st.info(f"Additional documents requested for {result.get('claim_id')}.")
