"""
FastAPI backend - local MVP. No vector DB.
OpenAI API key is passed from frontend via header X-OpenAI-API-Key.
"""
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

from backend.storage import add_log as storage_add_log, get_logs_in_range
from backend.auditor_models import AskResponse, EvidenceItem

app = FastAPI(title="GuardianRAG API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/response models
class AddLogRequest(BaseModel):
    patient_id: str
    date: str
    caregiver_note: str


class AddLogResponse(BaseModel):
    ok: bool
    message: str
    log: dict


class AskRequest(BaseModel):
    patient_id: str
    question: str
    days: Optional[int] = 30


def _get_openai_key(x_openai_api_key: Optional[str] = Header(None, alias="X-OpenAI-API-Key")) -> str:
    if not x_openai_api_key or not x_openai_api_key.strip():
        raise HTTPException(
            status_code=401,
            detail="OpenAI API key required. Set it in the frontend (sidebar) and try again.",
        )
    return x_openai_api_key.strip()


@app.post("/add-log", response_model=AddLogResponse)
def add_log(body: AddLogRequest):
    """Store a caregiver log locally. No embedding in MVP."""
    try:
        log = storage_add_log(
            patient_id=body.patient_id,
            date=body.date,
            caregiver_note=body.caregiver_note,
        )
        return AddLogResponse(ok=True, message="Log saved.", log=log)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/logs/{patient_id}")
def get_logs(patient_id: str, days: Optional[int] = None):
    """Get logs for a patient, optionally limited to last N days."""
    logs = get_logs_in_range(patient_id, days=days)
    return {"patient_id": patient_id, "logs": logs, "count": len(logs)}


@app.post("/ask", response_model=AskResponse)
def ask(
    body: AskRequest,
    x_openai_api_key: Optional[str] = Header(None, alias="X-OpenAI-API-Key"),
):
    """
    Answer a question using local logs + OpenAI. Requires API key in header.
    """
    api_key = _get_openai_key(x_openai_api_key)
    # Import here so backend can start without openai if only /add-log is used
    from backend.auditor import run_auditor
    logs = get_logs_in_range(body.patient_id, days=body.days or 30)
    if not logs:
        return AskResponse(
            answer="No logs found for this patient in the selected period.",
            risk_level="Stable",
            evidence=[],
        )
    return run_auditor(
        patient_id=body.patient_id,
        question=body.question,
        logs=logs,
        openai_api_key=api_key,
    )


@app.get("/health")
def health():
    return {"status": "ok", "mode": "local"}
