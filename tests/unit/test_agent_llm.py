import json
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import SecretStr, ValidationError

from app.agents import llm
from app.agents.contracts import (
    AgentRequest,
    RequestInterpretation,
)
from app.agents.llm import GroqRequestInterpreter
from app.core.config import Settings


def test_missing_api_key() -> None:
    settings = Settings(groq_api_key=SecretStr(""))

    with pytest.raises(
        ValueError,
        match="API key",
    ):
        GroqRequestInterpreter(settings)


def test_unsupported_provider() -> None:
    settings = Settings(
        agent_llm_provider="unsupported",
        groq_api_key=SecretStr("test-key"),
    )

    with pytest.raises(
        ValueError,
        match="Unsupported",
    ):
        GroqRequestInterpreter(settings)


def test_empty_interpretation_rejected() -> None:
    with pytest.raises(ValidationError):
        RequestInterpretation(
            business_purpose="",
            search_query="",
        )


@pytest.mark.asyncio
async def test_structured_llm_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    structured_model = Mock()

    structured_model.ainvoke = AsyncMock(
        return_value={
            "business_purpose": "Database maintenance",
            "search_query": "Production database access",
            "missing_information": [],
        }
    )

    model = Mock()

    model.with_structured_output.return_value = structured_model

    monkeypatch.setattr(
        llm,
        "ChatGroq",
        lambda **kwargs: model,
    )

    interpreter = GroqRequestInterpreter(
        Settings(
            agent_llm_provider="groq",
            groq_api_key=SecretStr("test-key"),
        )
    )

    result = await interpreter.interpret(
        AgentRequest(
            request_id=1,
            employee_code="EMP001",
            resource_code="RES001",
            permission="write",
            duration_days=5,
            justification="Investigate database failures.",
        )
    )

    assert isinstance(result, RequestInterpretation)
    assert result.business_purpose == "Database maintenance"
    assert result.search_query == "Production database access"
    assert result.missing_information == []

    structured_model.ainvoke.assert_awaited_once()

    messages = structured_model.ainvoke.call_args.args[0]

    content = messages[1].content

    assert isinstance(content, str)

    payload = json.loads(content)

    # Verify the exact structured input contract.
    assert payload == {
        "resource_code": "RES001",
        "permission": "write",
        "duration_days": 5,
        "justification": "Investigate database failures.",
    }

    # Employee identity and internal request identifiers
    # must not be included in the structured payload.
    assert "employee_code" not in payload
    assert "request_id" not in payload
    assert "EMP001" not in content

    # Resource identity is intentionally included to prevent
    # incorrect missing-resource interpretation.
    assert payload["resource_code"] == "RES001"

    # Credentials must never be included in the request payload.
    assert "test-key" not in content
    assert "groq_api_key" not in payload
