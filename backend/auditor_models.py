from pydantic import BaseModel


class EvidenceItem(BaseModel):
    date: str
    quote: str


class AskResponse(BaseModel):
    answer: str
    risk_level: str
    evidence: list[EvidenceItem]
