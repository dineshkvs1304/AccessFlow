import pytest
from pydantic import ValidationError

from app.schemas.access_request import AccessRequestCreate


@pytest.mark.parametrize(
    "duration",
    [0, -1, 91, 120],
)
def test_invalid_duration_is_rejected(duration: int) -> None:
    with pytest.raises(ValidationError):
        AccessRequestCreate(
            employee_id=1,
            resource_id=1,
            permission="read",
            duration_days=duration,
            justification="Production incident investigation.",
        )


def test_invalid_permission_is_rejected() -> None:
    with pytest.raises(ValidationError):
        AccessRequestCreate(
            employee_id=1,
            resource_id=1,
            permission="unknown",
            duration_days=7,
            justification="Production incident investigation.",
        )


def test_valid_request_schema() -> None:
    request = AccessRequestCreate(
        employee_id=1,
        resource_id=1,
        permission="read",
        duration_days=7,
        justification="Production incident investigation.",
    )

    assert request.duration_days == 7
    assert request.permission.value == "read"
