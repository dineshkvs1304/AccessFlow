from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.api.routes import knowledge
from app.knowledge.rag.contracts import RetrievalResult
from app.knowledge.rag.retriever import KnowledgeIndexEmptyError
from app.main import create_app
from app.security.dependencies import CurrentEmployee


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def authorize_client(
    client: TestClient,
) -> None:
    dependency = CurrentEmployee.__metadata__[0].dependency

    def fake_employee() -> Any:
        return SimpleNamespace(
            employee_code="EMP001",
            is_active=True,
            account_role="employee",
        )

    client.app.dependency_overrides[dependency] = fake_employee


def test_unauthenticated_search(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/knowledge/search",
        json={
            "query": "Production access",
            "top_k": 3,
        },
    )

    assert response.status_code == 401


def test_invalid_search_query(
    client: TestClient,
) -> None:
    authorize_client(client)

    response = client.post(
        "/api/v1/knowledge/search",
        json={
            "query": "   ",
            "top_k": 3,
        },
    )

    assert response.status_code == 422


def test_authenticated_search(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authorize_client(client)

    retriever = Mock()

    retriever.search.return_value = RetrievalResult(
        query="Production access",
        model_name="test-model",
        results=[],
        duration_ms=1.0,
    )

    monkeypatch.setattr(
        knowledge,
        "get_retriever",
        lambda: retriever,
    )

    response = client.post(
        "/api/v1/knowledge/search",
        json={
            "query": "Production access",
            "top_k": 3,
        },
    )

    assert response.status_code == 200
    assert response.json()["model_name"] == "test-model"


def test_empty_index_returns_service_unavailable(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authorize_client(client)

    retriever = Mock()

    retriever.search.side_effect = KnowledgeIndexEmptyError("Index is empty.")

    monkeypatch.setattr(
        knowledge,
        "get_retriever",
        lambda: retriever,
    )

    response = client.post(
        "/api/v1/knowledge/search",
        json={
            "query": "Production access",
            "top_k": 3,
        },
    )

    assert response.status_code == 503
