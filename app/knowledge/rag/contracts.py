from pydantic import BaseModel, Field


class PolicyDocument(BaseModel):
    policy_id: str
    title: str
    version: str
    owner: str
    source: str
    content: str


class PolicyChunk(BaseModel):
    chunk_id: str
    policy_id: str
    title: str
    version: str
    source: str
    section: str
    content: str


class RetrievedChunk(PolicyChunk):
    distance: float


class RetrievalResult(BaseModel):
    query: str
    model_name: str
    results: list[RetrievedChunk]
    duration_ms: float = Field(ge=0)


class RetrievalCase(BaseModel):
    case_id: str
    query: str
    relevant_policy_ids: list[str]
