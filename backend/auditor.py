"""
Auditor agent: uses OpenAI with user-provided API key.
No vector DB - uses full log text for context. Enforces date citations.
"""
from openai import OpenAI
from backend.auditor_models import AskResponse, EvidenceItem

RISK_OPTIONS = ("Stable", "Elevated concern", "Clinical attention advised", "Emergency")

SYSTEM_PROMPT = """You are a clinical auditing assistant for caregiver notes.
You must:
1. Compare the provided logs to identify trends (e.g. appetite, sleep, mood, cognition, mobility).
2. Cite specific dates and quote short snippets from the logs for every claim.
3. Assign a risk level: Stable | Elevated concern | Clinical attention advised | Emergency.
4. Do NOT speculate beyond what the logs state. If there is no evidence, say so.
5. Format evidence as brief date + quote pairs."""

USER_PROMPT_TEMPLATE = """Patient ID: {patient_id}
Question: {question}

Dated logs (oldest to newest):
{logs_text}

Answer the question. For each trend or finding, cite the date and a short quote. End with risk level and a list of evidence (date, quote)."""


def run_auditor(
    patient_id: str,
    question: str,
    logs: list[dict],
    openai_api_key: str,
) -> AskResponse:
    client = OpenAI(api_key=openai_api_key)
    logs_text = "\n\n".join(
        f"Date: {log['date']}\nNote: {log['caregiver_note']}"
        for log in sorted(logs, key=lambda x: x["date"])
    )
    user_content = USER_PROMPT_TEMPLATE.format(
        patient_id=patient_id,
        question=question,
        logs_text=logs_text or "(No logs)",
    )
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        temperature=0.2,
    )
    text = response.choices[0].message.content or ""
    risk_level = _get_risk_from_model(client, text)
    return _parse_response(text, risk_level=risk_level)


def _strip_asterisks(s: str) -> str:
    """Remove all asterisks (markdown bold) from text for clean display."""
    return (s or "").replace("*", "").strip()


def _parse_response(text: str, risk_level: str = "Stable") -> AskResponse:
    """Extract answer and evidence from model output. Risk level is set by caller."""
    evidence: list[EvidenceItem] = []
    lines = text.strip().split("\n")
    answer_parts = []
    in_evidence = False
    for line in lines:
        lower = line.lower()
        if "evidence:" in lower or ("evidence" in lower and ":" in lower):
            in_evidence = True
            continue
        if in_evidence and line.strip():
            if ":" in line or "–" in line or "—" in line:
                sep = ":" if ":" in line else ("–" if "–" in line else "—")
                parts = line.split(sep, 1)
                if len(parts) >= 2:
                    date_part = _strip_asterisks(parts[0].strip().strip("-• "))
                    quote_part = _strip_asterisks(parts[1].strip())
                    if date_part and quote_part:
                        evidence.append(EvidenceItem(date=date_part, quote=quote_part))
            continue
        answer_parts.append(line)
    answer = _strip_asterisks("\n".join(answer_parts).strip() or text)
    return AskResponse(answer=answer, risk_level=risk_level, evidence=evidence)


def _get_risk_from_model(client: OpenAI, assessment_text: str) -> str:
    """Use the chat model to classify risk from the assessment text. No hardcoded patterns."""
    if not assessment_text.strip():
        return "Stable"
    opts = ", ".join(RISK_OPTIONS)
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": f"""You are a classifier. Output exactly one of these risk levels, nothing else: {opts}.
Based only on the clinical assessment below, choose the single most appropriate level.""",
            },
            {"role": "user", "content": assessment_text},
        ],
        temperature=0,
    )
    raw = (resp.choices[0].message.content or "").strip()
    for level in RISK_OPTIONS:
        if level.lower() in raw.lower():
            return level
    return "Stable"


