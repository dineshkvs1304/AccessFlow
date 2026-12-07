import asyncio
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import chromadb

from app.agents.llm import (
    GroqRequestInterpreter,
    RequestInterpreter,
)
from app.core.config import get_settings
from app.knowledge.ontology.graph import get_ontology
from app.knowledge.ontology.validator import PolicyValidator
from app.knowledge.rag.contracts import RetrievedChunk
from app.knowledge.rag.embeddings import EmbeddingService
from app.knowledge.rag.vector_store import PolicyVectorStore
from app.tools.contracts import ToolResult
from app.tools.mcp_client import AccessFlowMCPClient


class EnterpriseTools(Protocol):
    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
    ) -> ToolResult: ...


class PolicyRetriever(Protocol):
    async def search(
        self,
        query: str,
        top_k: int,
    ) -> list[RetrievedChunk]: ...


@runtime_checkable
class FilteredPolicyRetriever(Protocol):
    async def search_policy(
        self, query: str, policy_id: str, top_k: int
    ) -> list[RetrievedChunk]: ...


class IndexedPolicyRetriever:
    def __init__(self) -> None:
        settings = get_settings()

        directory = Path(settings.agent_rag_directory)

        if not (directory / "chroma.sqlite3").is_file():
            raise FileNotFoundError("Existing RAG index was not found.")

        if not settings.agent_rag_collection:
            raise ValueError("Agent RAG collection is not configured.")

        client = chromadb.PersistentClient(path=str(directory))

        collection = client.get_collection(
            name=settings.agent_rag_collection,
            embedding_function=None,
        )

        if collection.count() == 0:
            raise ValueError("Configured policy collection is empty.")

        self.store = PolicyVectorStore(
            directory=directory,
            name=settings.agent_rag_collection,
        )

        self.embeddings = EmbeddingService(
            model_name=settings.agent_embedding_model,
        )

    def _search(
        self,
        query: str,
        top_k: int,
        policy_id: str | None = None,
    ) -> list[RetrievedChunk]:
        vector = self.embeddings.embed_query(query)

        return self.store.search(
            query_embedding=vector,
            top_k=top_k,
            policy_id=policy_id,
        )

    async def search(
        self,
        query: str,
        top_k: int,
    ) -> list[RetrievedChunk]:
        return await asyncio.to_thread(
            self._search,
            query,
            top_k,
        )

    async def search_policy(self, query: str, policy_id: str, top_k: int) -> list[RetrievedChunk]:
        return await asyncio.to_thread(self._search, query, top_k, policy_id)


@dataclass(frozen=True)
class AgentDependencies:
    interpreter: RequestInterpreter

    tools: EnterpriseTools

    retriever: PolicyRetriever

    validator: PolicyValidator

    model_name: str

    top_k: int = 5


@lru_cache(maxsize=1)
def get_agent_dependencies() -> AgentDependencies:
    settings = get_settings()

    return AgentDependencies(
        interpreter=GroqRequestInterpreter(settings),
        tools=AccessFlowMCPClient(),
        retriever=IndexedPolicyRetriever(),
        validator=PolicyValidator(get_ontology()),
        model_name=settings.agent_llm_model,
        top_k=settings.agent_retrieval_top_k,
    )
