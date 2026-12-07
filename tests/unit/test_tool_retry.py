from unittest.mock import Mock

import pytest

from app.tools.contracts import FailureCategory
from app.tools.errors import ToolExecutionError
from app.tools.retry import execute_with_retry


def test_successful_operation_runs_once() -> None:
    operation = Mock(return_value="success")

    result, attempts = execute_with_retry(operation)

    assert result == "success"
    assert attempts == 1
    assert operation.call_count == 1


def test_transient_failure_is_retried() -> None:
    operation = Mock(
        side_effect=[
            ToolExecutionError(
                FailureCategory.TIMEOUT,
                "Temporary timeout.",
                retryable=True,
            ),
            "success",
        ]
    )

    result, attempts = execute_with_retry(
        operation,
        base_delay=0,
    )

    assert result == "success"
    assert attempts == 2


def test_permanent_failure_is_not_retried() -> None:
    operation = Mock(
        side_effect=ToolExecutionError(
            FailureCategory.NOT_FOUND,
            "Record not found.",
        )
    )

    with pytest.raises(ToolExecutionError):
        execute_with_retry(
            operation,
            base_delay=0,
        )

    assert operation.call_count == 1


def test_retry_limit_is_enforced() -> None:
    operation = Mock(
        side_effect=ToolExecutionError(
            FailureCategory.CONNECTION,
            "Connection unavailable.",
            retryable=True,
        )
    )

    with pytest.raises(ToolExecutionError) as error:
        execute_with_retry(
            operation,
            max_attempts=3,
            base_delay=0,
        )

    assert operation.call_count == 3
    assert error.value.attempts == 3


def test_invalid_retry_limit_is_rejected() -> None:
    with pytest.raises(ValueError):
        execute_with_retry(
            lambda: None,
            max_attempts=0,
        )
