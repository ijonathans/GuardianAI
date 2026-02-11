"""
GuardianRAG Streamlit UI - local MVP.
OpenAI API key is set in the sidebar; user brings their own key for embeddings/chat.
"""
import os
import streamlit as st
import httpx

# Backend URL (local)
API_BASE = os.environ.get("GUARDIAN_API_URL", "http://127.0.0.1:8000")


def get_headers():
    """Headers for API calls - include OpenAI key from session if set."""
    headers = {"Content-Type": "application/json"}
    key = st.session_state.get("openai_api_key")
    if key:
        headers["X-OpenAI-API-Key"] = key
    return headers


st.set_page_config(page_title="GuardianRAG", layout="wide", initial_sidebar_state="expanded")

# Sidebar: OpenAI API key + patient context
with st.sidebar:
    st.markdown("### Configuration")
    st.session_state.setdefault("openai_api_key", "")
    api_key = st.text_input(
        "OpenAI API key",
        value=st.session_state.openai_api_key,
        type="password",
        placeholder="sk-...",
        help="Your key is sent only to the backend and used for OpenAI embedding/chat. Not stored.",
    )
    if api_key != st.session_state.openai_api_key:
        st.session_state.openai_api_key = api_key
    st.session_state.setdefault("patient_id", "P001")
    patient_id = st.text_input("Patient ID", value=st.session_state.patient_id, key="patient_id_input")
    if patient_id:
        st.session_state.patient_id = patient_id
    st.markdown("---")
    if st.session_state.openai_api_key:
        st.caption("API key set. Ask questions to use the auditor.")
    else:
        st.warning("Set your OpenAI API key to use the Ask feature.")

# Main layout: tabs
tab_log, tab_ask, tab_database = st.tabs(["Add log", "Ask", "Database"])

with tab_log:
    st.markdown("#### Add caregiver log")
    log_date = st.date_input("Date")
    log_text = st.text_area("Caregiver note", height=120, placeholder="e.g. Dad seemed a bit off today. Ate maybe half his lunch...")
    if st.button("Submit log"):
        if not log_text.strip():
            st.error("Enter a caregiver note.")
        else:
            try:
                r = httpx.post(
                    f"{API_BASE}/add-log",
                    json={
                        "patient_id": st.session_state.patient_id,
                        "date": log_date.isoformat(),
                        "caregiver_note": log_text.strip(),
                    },
                    headers=get_headers(),
                    timeout=30.0,
                )
                r.raise_for_status()
                st.success("Log saved.")
            except httpx.HTTPStatusError as e:
                st.error(f"API error: {e.response.status_code} – {e.response.text}")
            except Exception as e:
                st.error(str(e))

with tab_ask:
    st.markdown("#### Ask (auditor)")
    question = st.text_input("Question", placeholder="e.g. Is his appetite trending down?")
    if st.button("Ask"):
        if not question.strip():
            st.error("Enter a question.")
        elif not st.session_state.get("openai_api_key"):
            st.error("Set your OpenAI API key in the sidebar first.")
        else:
            try:
                r = httpx.post(
                    f"{API_BASE}/ask",
                    json={
                        "patient_id": st.session_state.patient_id,
                        "question": question.strip(),
                        "days": 30,
                    },
                    headers=get_headers(),
                    timeout=60.0,
                )
                r.raise_for_status()
                data = r.json()
                answer = (data.get("answer", "") or "").replace("*", "")
                risk_level = data.get("risk_level", "Stable")
                evidence = data.get("evidence", [])
                st.session_state["last_ask_result"] = {
                    "risk_level": risk_level,
                    "answer": answer,
                    "evidence": evidence,
                }

                # Risk badge
                if risk_level == "Stable":
                    st.success(f"Risk: {risk_level}")
                elif risk_level == "Elevated concern":
                    st.warning(f"Risk: {risk_level}")
                elif risk_level in ("Clinical attention advised", "Emergency"):
                    st.error(f"Risk: {risk_level}")
                else:
                    st.warning(f"Risk: {risk_level}")
                st.markdown("---")
                st.markdown("**Answer**")
                st.markdown(answer)
                if evidence:
                    st.markdown("**Evidence**")
                    for ev in evidence:
                        d = (ev.get("date", "") or "").replace("*", "")
                        q = (ev.get("quote", "") or "").replace("*", "")
                        st.markdown(f"- {d}: \"{q}\"")
            except httpx.HTTPStatusError as e:
                body = e.response.text
                if e.response.status_code == 401:
                    st.error("OpenAI API key required or invalid. Check the sidebar.")
                else:
                    st.error(f"API error: {e.response.status_code} – {body}")
            except Exception as e:
                st.error(str(e))

with tab_database:
    st.markdown("#### Database")
    pid = st.session_state.get("patient_id", "P001")
    try:
        r = httpx.get(f"{API_BASE}/logs/{pid}", timeout=10.0)
        r.raise_for_status()
        payload = r.json()
        logs = payload.get("logs", [])
    except Exception:
        logs = []
    if not logs:
        st.info("No logs for this patient. Add a log in the **Add log** tab.")
    else:
        rows = [
            {
                "Date": log.get("date", ""),
                "Patient ID": log.get("patient_id", ""),
                "Caregiver note": log.get("caregiver_note", ""),
                "Created at": log.get("created_at", ""),
            }
            for log in logs
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)
    st.markdown("---")
    st.markdown("**Latest risk**")
    last = st.session_state.get("last_ask_result")
    if last:
        risk_level = last.get("risk_level", "Stable")
        if risk_level == "Stable":
            st.success(f"Risk: {risk_level}")
        elif risk_level == "Elevated concern":
            st.warning(f"Risk: {risk_level}")
        elif risk_level in ("Clinical attention advised", "Emergency"):
            st.error(f"Risk: {risk_level}")
        else:
            st.warning(f"Risk: {risk_level}")
        st.caption("Run Ask to refresh.")
    else:
        st.caption("No risk assessment yet. Use the **Ask** tab to run one.")
