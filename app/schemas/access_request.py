from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import Permission, RequestStatus


class AccessRequestCreate(BaseModel):
    employee_id: int = Field(gt=0)
    resource_id: int = Field(gt=0)

    permission: Permission

    duration_days: int = Field(ge=1, le=90)

    justification: str = Field(
        min_length=10,
        max_length=2000,
    )


class AccessRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    resource_id: int
    permission: Permission
    duration_days: int
    justification: str
    status: RequestStatus
    created_at: datetime
    updated_at: datetime
