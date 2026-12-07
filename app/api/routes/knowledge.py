from functools import lru_cache

from fastapi import APIRouter, HTTPException

from app.knowledge.rag.contracts import RetrievalResult
from app.knowledge.rag.retriever import (
    KnowledgeIndexEmptyError,
    PolicyRetriever,
)
from app.schemas.knowledge import KnowledgeSearchRequest
from app.security.dependencies import CurrentEmployee

router = APIRouter(
    prefix="/knowledge",
    tags=["Knowledge"],
)


@lru_cache(maxsize=1)
def get_retriever() -> PolicyRetriever:
    return PolicyRetriever()


@router.post(
    "/search",
    response_model=RetrievalResult,
)
def search_policies(
    payload: KnowledgeSearchRequest,
    actor: CurrentEmployee,
) -> RetrievalResult:
    try:
        return get_retriever().search(
            query=payload.query,
            top_k=payload.top_k,
        )

    except KnowledgeIndexEmptyError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
